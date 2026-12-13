# Feature: Encrypted Fields

## Purpose

Provide Django model fields that encrypt values with Fernet before they are written to
the database and decrypt them when they are loaded, so that selected columns are
protected at rest while models are used like ordinary Django models.

## Status

Implemented, including the Tier 1 changes for 0.7.0 (steps 5–8, 2026-12-10), for
0.8.0 the PostgreSQL integer save fix and fixed integer ranges, and for 1.0.0 the seven
new field types, the expression fixes, the `rotate_encryption_keys` command, and the
public API (released in 1.0.0 on 2026-12-11; see `docs/vision.md`, Release Path), and for
1.1.0 exact-match search through `EncryptedSearchIndex` and `EncryptedBinaryField`
(2026-12-12; version set to 1.1.0, published when the maintainer tags it).
Requirements marked "(Planned)" describe behavior the code does not have yet.

## Requirements

Field types:

- Provide `EncryptedCharField`, `EncryptedTextField`, `EncryptedEmailField`,
  `EncryptedDateField`, `EncryptedDateTimeField`, `EncryptedBooleanField`,
  `EncryptedIntegerField`, `EncryptedPositiveIntegerField`,
  `EncryptedSmallIntegerField`, `EncryptedPositiveSmallIntegerField`, and
  `EncryptedBigIntegerField`. Each behaves like the Django field it wraps for
  validation, forms, and Python types.
- Every encrypted column is a text column (`get_internal_type()` returns
  `"TextField"`). `max_length` applies to validation only and is not written to
  migrations.
- Saving prepares the plain value with the wrapped field's `get_prep_value` and
  encrypts its string form. Database-specific adaptation for the wrapped field's
  column type (for example `adapt_integerfield_value`) is not applied, because the
  column is text. This works on SQLite, PostgreSQL (psycopg 3), and MySQL.
- Integer fields validate against the integer range for their type. The range comes
  from Django's fixed table, `BaseDatabaseOperations.integer_field_ranges`, keyed by
  the wrapped field's internal type (for example `SmallIntegerField`: -32768 to
  32767), instead of a database connection. It is the same on every backend and
  correct in multi-database projects. Validators given to the field are kept.

New field types (1.0.0; see `adr/0004-store-decimal-and-json-values.md`):

- `EncryptedDecimalField`, `EncryptedFloatField`, `EncryptedUUIDField`,
  `EncryptedURLField`, `EncryptedTimeField`, and `EncryptedPositiveBigIntegerField`
  wrap the matching Django fields and store the string form of the prepared value:
  decimal text, `repr`-exact float text (including `inf`, `-inf`, and `nan`),
  hyphenated UUID text, the URL, ISO 8601 time text with microseconds, and integer
  digits.
- `EncryptedDecimalField` formats the value with Django's
  `format_number(value, max_digits, decimal_places)` on save, so a loaded value
  equals what a plain `DecimalField` returns (for example `Decimal("1.5")` with
  `decimal_places=2` loads as `Decimal("1.50")`). A value that needs more than
  `max_digits` digits after rounding raises `decimal.InvalidOperation` on save; model
  validation reports it first.
- `EncryptedPositiveBigIntegerField` validates against the fixed range for
  `PositiveBigIntegerField` (0 to 9223372036854775807), like the other integer
  fields.
- `EncryptedJSONField` stores `json.dumps(value, cls=encoder)` and loads
  with `json.loads(text, cls=decoder)`, using the field's `encoder` and `decoder`
  arguments. Python `None` is stored as SQL NULL; JSON `null` inside a document is
  kept. Key and path lookups (`data__key`, `data__has_key`, `data__contains`) raise
  `FieldError` like every other lookup on an encrypted field. The field does not
  require database JSON support, because its column is text.

Binary field (1.1.0; see `adr/0008-store-binary-values-as-encrypted-bytes.md`):

- `EncryptedBinaryField` wraps `BinaryField`. The value's bytes are
  encrypted directly (no base64 step before encryption) into a Fernet token stored in
  the text column, like every other field.
- Values load as `bytes` on every backend. `bytes`, `bytearray`, and
  `memoryview` can be saved; `None` is stored as NULL and `b""` as an encrypted empty
  value. `editable=False` by default, `max_length` validates the byte length, and
  `b""` is an empty value, as in `BinaryField`. `dumpdata` writes base64 and
  `loaddata` reads it.
- A stored value that is not a Fernet token always raises
  `DecryptionError`, even with `FIELD_ENCRYPTION_ALLOW_PLAINTEXT = True`, and
  `rotate_encryption_keys` and `rebuild_search_indexes` report it as undecryptable:
  converting a binary column to text gives the database's text form, not the bytes.
  An existing `BinaryField` is converted with a data migration.
- Only `isnull` lookups; an `EncryptedSearchIndex` on it is error `E002`.

Keys:

- `FIELD_ENCRYPTION_KEY` is a urlsafe-base64 Fernet key, or a list or tuple of keys.
  The first key encrypts; every key can decrypt (`MultiFernet`).
- A missing, empty, or malformed setting raises `ImproperlyConfigured` when the key is
  first needed.
- The key is not read at import time. The crypter is built on first use,
  cached, and rebuilt when Django's `setting_changed` signal fires for
  `FIELD_ENCRYPTION_KEY`. `get_crypter()`, `encrypt_str()`, and `decrypt_str()` keep
  their signatures; `encrypted_model_fields.fields.CRYPTER` remains readable.
- `manage.py generate_encryption_key` prints a new Fernet key. It works in projects
  that already import the fields.

Key rotation command (1.0.0; see `adr/0006-rotate-stored-tokens.md`):

- `manage.py rotate_encryption_keys [app_label[.ModelName] ...]` re-encrypts
  every stored value of every encrypted field with the first key in
  `FIELD_ENCRYPTION_KEY`, using `MultiFernet.rotate()`. With no arguments it covers
  every installed concrete model; inherited fields are processed once, on the model
  that defines them. Proxy and unmanaged models are skipped.
- It reads and writes stored tokens directly: values are not converted to
  Python types, `save()` is not called, no signals are sent, and `auto_now` fields do
  not change.
- Each value is written with a conditional update that matches the token
  that was read. If the row changed in the meantime, it is left alone and counted as
  changed during the run, so the command can run while the application is writing.
- Values that the first key already decrypts are skipped. NULL values are
  skipped.
- A value that no configured key can decrypt is left unchanged and reported
  by model, field, and primary key (never the value). The command processes the
  remaining values and then exits with an error.
- With `FIELD_ENCRYPTION_ALLOW_PLAINTEXT = True`, a stored value that is not
  a Fernet token is encrypted with the first key, which finishes a plaintext
  migration. Without the setting, such values are reported as undecryptable.
- Options: `--batch-size N` (rows per batch and transaction, default 1000),
  `--database ALIAS` (default `default`), and `--dry-run` (count only; nothing is
  written).
- For each model and field it prints the number of values rotated, already
  current, changed during the run, and undecryptable (and encrypted from plaintext,
  when allowed), with totals. Undecryptable values are listed by primary key on
  stderr (at most 20 per field). Models whose primary key is encrypted are skipped
  with a message.

Public API (1.0.0; see `docs/adr/0005-public-api-and-versioning.md`):

- The public API is: the field classes in `encrypted_model_fields.fields`,
  `DecryptionError`, `encrypt_str()`, `decrypt_str()`,
  `encrypted_model_fields.__version__`, the settings `FIELD_ENCRYPTION_KEY`,
  `FIELD_ENCRYPTION_ALLOW_PLAINTEXT`, and `FIELD_ENCRYPTION_SEARCH_KEY` (1.1.0), the
  check IDs `W001`–`W003` and `E001`–`E004` (1.1.0; `E004` and
  `encrypted_model_fields.admin` belong to `features/admin-masking/`), the management commands
  (arguments, options, and exit status), the query, search, and expression rules, and
  the stored format (values written by any 1.x release are readable by every later
  1.x release, and search index values keep matching with the same key and context).
- `get_crypter()`, `parse_key()`, and `CRYPTER` keep working throughout 1.x
  and are documented as kept for compatibility.
- `EncryptedMixin`, `EncryptedNumberMixin`, names starting with an
  underscore, and the command classes are not public.
- `encrypted_model_fields.fields.__all__` lists the public names and
  `get_crypter`/`parse_key`; `CRYPTER` is left out so that `import *` does not read
  the key. The README has a "Public API and Stability" section with the versioning
  policy.

Saving and loading:

- Saving converts the value with the wrapped field's preparation, then `str()`, then
  encrypts it. `None` is stored as `NULL`.
- Expressions saved to an encrypted field, through `save()`, `create()`,
  `update()`, or `bulk_update()`, are handled as follows (see
  `adr/0005-expressions-on-encrypted-fields.md`):
  - A top-level `Value(x)` is saved as `x` would be (encrypted).
  - These expressions are passed to the database unchanged, because the values they
    produce are already encrypted: a `Value` whose `output_field` is an encrypted
    field, a column reference (`F()`) to an encrypted field, `Case`/`When` whose
    results are all of these (what `bulk_update()` builds), and `Cast` of one of
    these.
  - Any other expression (for example `F()` to a plain field, `Lower()`, `Concat()`,
    or a subquery) raises `FieldError`, because the database cannot encrypt.
  - `get_db_prep_value` returns the encrypted token, like `get_db_prep_save`, because
    Django 5.2.0 prepares the `Value`s inside `bulk_update()`'s `CASE` with it.
- Values are decrypted only when loaded from the database
  (`from_db_value`). `to_python` performs type conversion only and never decrypts.
- A stored value that cannot be decrypted raises
  `encrypted_model_fields.fields.DecryptionError`. See ADR 0001.
- With `FIELD_ENCRYPTION_ALLOW_PLAINTEXT = True` (default `False`), a stored
  value that is not a Fernet token is returned as plaintext, so existing unencrypted
  columns can be migrated by loading and re-saving records. A value that is a Fernet
  token but cannot be decrypted still raises.
- `EncryptedDateTimeField` stores an ISO 8601 string that includes the UTC
  offset. When loading with `USE_TZ = True`, a stored value without an offset is
  interpreted in `connection.timezone` (UTC unless the database sets `TIME_ZONE`).
  See ADR 0002.

Queries:

- Lookups and transforms other than `isnull` on an encrypted field raise
  `django.core.exceptions.FieldError` with a message explaining that encrypted values
  cannot be queried. See ADR 0003. This includes `filter(field=None)`, because Django
  looks up `exact` before converting it to `isnull`; use `field__isnull=True`. A field
  with an `EncryptedSearchIndex` also supports `exact` (including `field=None`) and
  `in` (see Exact-match search, below).
- System checks warn when an encrypted field sets `unique=True`
  (`encrypted_model_fields.W001`), `db_index=True` (`W002`), or `primary_key=True`
  (`W003`; reported instead of W001 for primary keys).
- Ordering by an encrypted field is not supported and is documented as such; it cannot
  be blocked through the lookup API.

Exact-match search (1.1.0; see `adr/0007-exact-match-search-index.md`):

- `EncryptedSearchIndex(source="<field>", context=None)` is an optional
  field declared next to an encrypted field. It stores a 64-character hex
  HMAC-SHA256 digest of the source field's prepared plaintext. Defaults:
  `max_length=64`, `db_index=True`, `editable=False`, `null` from the source.
  `unique=True` gives a database constraint and uniqueness validation.
- The index value is computed from the source field whenever it is read,
  with the first search key, so validation, `save()`, `bulk_create()`, and
  `loaddata` use the current value. A NULL source gives a NULL digest.
- The digest is of the text that is encrypted (`to_python()`,
  `get_prep_value()`, `_to_db_plaintext()`); `EncryptedDateTimeField` values are
  converted to UTC first. Lookup values are prepared the same way.
- Supported sources: Char, Text, Email, URL, UUID, the integer fields,
  Decimal, Date, DateTime, and Time. Boolean, Float, and JSON sources are a system
  check error.
- `FIELD_ENCRYPTION_SEARCH_KEY` is a urlsafe-base64 secret of at least 32
  bytes, or a list of them, separate from `FIELD_ENCRYPTION_KEY`. Each index uses the
  subkey `HMAC-SHA256(key, "encrypted_model_fields.search:" + context)`, where
  `context` defaults to `"<app_label>.<model_name>.<source>"`. New digests use the
  first key; lookups match any key. An index with no search key configured is a
  system check error. `generate_encryption_key --search` prints a search key.
- On a source field with an index, `exact` and `in` compare digests on the
  index column; `filter(field=None)` is `IS NULL` on the source column. Other lookups
  and transforms, including `iexact`, still raise `FieldError`. Admin search uses
  `search_fields = ["field__exact"]`; the `"="` prefix (`iexact`) is not supported.
  For non-text sources (integer, Decimal, date, datetime, time, UUID) admin exact
  search needs Django 6.1+: Django 5.2 and 6.0 compare `CAST(field AS text)`, the
  encrypted value, which finds nothing and cannot be intercepted by the field. This
  is documented in the README.
- `manage.py rebuild_search_indexes [app_label[.Model[.field]] ...]` fills
  in or recomputes digests from stored tokens with conditional updates in batches,
  without `save()`. Options: `--batch-size`, `--database`, `--dry-run` (reports stale
  rows only).
- System check errors for an unsupported, missing, or non-encrypted source
  and a missing or invalid search key. The W001 hint points to an index with
  `unique=True`.
- `get_or_create()` and `update_or_create()` work; `update_or_create()`
  includes the index in the fields it saves, because the index field overrides
  `pre_save()`.
- Writes that bypass `save()` leave the index stale and are documented:
  `QuerySet.update()` of the source, `bulk_update()` and `save(update_fields=...)`
  without the index field, and raw SQL.

## Acceptance Criteria

- Every field type in `testapp.models.TestModel` round-trips its value, including
  `None`, Unicode text, and integer range limits.
- Every field type in `testapp.models.TestModel` saves and round-trips on PostgreSQL
  with psycopg 3 and on MySQL, as well as SQLite.
- Each encrypted integer field rejects a value one past its type's minimum and
  maximum in model validation, and accepts the limits themselves, without calling
  `connection.ops.integer_field_range`, on SQLite, PostgreSQL, and MySQL.
- The stored database value of every encrypted field starts with the Fernet token
  prefix `gAAAAA`.
- Keys can be rotated: data written with key A is readable with `[B, A]`, is
  re-encrypted with B on save, and is then readable with `[B]` alone.
- `override_settings(FIELD_ENCRYPTION_KEY=...)` takes effect without manual
  resets, and `import encrypted_model_fields.fields` succeeds with no key configured.
- Loading a value encrypted with a key that is no longer configured raises
  `DecryptionError`; with `FIELD_ENCRYPTION_ALLOW_PLAINTEXT = True` it still raises.
- With `FIELD_ENCRYPTION_ALLOW_PLAINTEXT = True`, a plaintext stored value is
  returned unchanged and is encrypted when the record is saved.
- Under `TIME_ZONE = "America/New_York"` on SQLite, an aware datetime saved and
  reloaded is equal to the original; a row written by 0.6.x code reads back
  correctly.
- `filter(enc_char_field="x")` raises `FieldError`;
  `filter(enc_char_field__isnull=True)` works.
- A model with `EncryptedCharField(unique=True)` produces warning
  `encrypted_model_fields.W001` from `manage.py check`.
- (1.0.0) Each new field type round-trips its edge values on SQLite, PostgreSQL, and
  MySQL: Decimal at `max_digits`, Float `0.1 + 0.2`, `inf`, `-inf`, and `nan`, a UUID,
  a URL with a query string, a time with microseconds, `PositiveBigIntegerField` at
  its maximum, and JSON documents (objects, arrays, strings, numbers, booleans,
  nested `null`, Unicode). Their stored values start with `gAAAAA`.
- (1.0.0) `EncryptedDecimalField(max_digits=5, decimal_places=2)` loads `1.5` as
  `Decimal("1.50")`, and model validation rejects `1234.5`.
- (1.0.0) `EncryptedJSONField(encoder=DjangoJSONEncoder)` saves a `Decimal` and a
  `datetime`; a custom decoder is used when loading.
- (1.0.0) `filter(enc_json_field__key="x")` and `filter(enc_json_field__has_key="x")`
  raise `FieldError`; `filter(enc_json_field__isnull=True)` works.
- (1.0.0) `update(enc_char_field=Value("x"))`, `create(enc_char_field=Value("x"))`,
  `bulk_update()` of encrypted fields, and `update(enc_text_field=F("enc_char_field"))`
  store values that load back correctly and start with `gAAAAA`;
  `update(enc_char_field=F("id"))` and `update(enc_char_field=Lower("enc_char_field"))`
  raise `FieldError`.
- (1.0.0) After data is written with key A, `rotate_encryption_keys` run with
  `[B, A]` makes every value readable with `[B]` alone; a second run rotates nothing;
  `auto_now` fields keep their values; `--dry-run` writes nothing; a row changed
  between read and write is not overwritten; an undecryptable value is reported by
  primary key, left unchanged, and makes the command exit with an error. This holds
  on SQLite, PostgreSQL, and MySQL.
- (1.0.0) With `FIELD_ENCRYPTION_ALLOW_PLAINTEXT = True`, `rotate_encryption_keys`
  encrypts plaintext stored values, which then load without the setting.
- (1.0.0) A test checks that every name in `encrypted_model_fields.fields.__all__`
  exists, that `__all__` contains every field class, that it does not contain
  `EncryptedMixin`, `EncryptedNumberMixin`, `CRYPTER`, or underscore names, and that
  `from encrypted_model_fields.fields import *` works with no key configured.

- (1.1.0) With an index on `enc_char_field`, `filter(enc_char_field="x")`,
  `filter(enc_char_field__in=[...])`, and `get_or_create(enc_char_field="x")` find the
  right rows on SQLite, PostgreSQL, and MySQL, using the index column; `iexact`
  and `contains` still raise `FieldError`; fields without an index are unchanged.
- (1.1.0) Lookup values prepared differently from saved values still match:
  `filter(age="30")`, `Decimal("1.5")` with `decimal_places=2`, and a datetime saved
  aware and searched in another time zone. `filter(field=None)` returns rows with NULL.
- (1.1.0) With search keys `[B, A]`, rows indexed with `A` are found;
  `rebuild_search_indexes` re-indexes them with `B`, after which `[B]` alone finds
  them. `--dry-run` reports stale rows and writes nothing.
- (1.1.0) `unique=True` on an index rejects a duplicate value in
  `full_clean()` and in the database.
- (1.1.0) A Boolean source, a missing source, and a missing search key each
  give a system check error.

- (1.1.0) `EncryptedBinaryField` round-trips all 256 byte values, `b""`,
  `None`, `bytearray` and `memoryview` input, and a 1 MB value on SQLite, PostgreSQL,
  and MySQL, loading as `bytes` with a stored value starting with `gAAAAA`;
  `rotate_encryption_keys` rotates it; a stored value that is not a token raises
  `DecryptionError` with `FIELD_ENCRYPTION_ALLOW_PLAINTEXT = True`; a fixture round
  trip keeps the bytes.

## Constraints

- Encryption is Fernet from `cryptography`; no other cipher is supported.
- Fernet tokens are randomized, so equal plaintexts never produce equal ciphertexts.
  Exact-match search uses a separate HMAC index column (ADR 0007, 1.1.0); the
  encrypted columns stay Fernet tokens.
- Behavior changes are released together in 0.7.0 and listed in the CHANGELOG.
- Fixtures that contain ciphertext stop loading in 0.7.0 (`dumpdata` writes
  plaintext, so normal fixture round-trips are unaffected).

## Open Questions

- Exact-match search (ADR 0007): whether to add a `searchable=True` shortcut over
  the explicit index field, a queryset mixin that keeps the index in step for
  `update()` and `bulk_update()`, and case-insensitive matching (`iexact`) through a
  normalization option. None of these is part of the first version.
