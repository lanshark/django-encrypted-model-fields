# ADR 0007: Exact-Match Search with a Blind Index

## Status

Accepted (2026-12-11)

## Date

2026-12-11

## Context

Fernet tokens are randomized, so the database cannot compare encrypted values. ADR 0003
makes every lookup except `isnull` raise `FieldError` and says searchable encryption
needs its own field type and ADR. Users want to find rows by an exact value, such as an
email address or account number, without decrypting every row, and to enforce
uniqueness on such values.

A blind index stores, next to the encrypted value, a keyed hash (HMAC) of the
plaintext. Equal plaintexts give equal digests, so the database can compare, index,
and constrain them, while the value stays encrypted with Fernet. The digest reveals
which rows share a value, so it suits values with many possible values and not ones
with few.

django-hashed-encrypted-fields 0.1.0 (reviewed 2026-12-11) uses the same approach
with a `searchable=True` option that adds a hidden `{name}_hash` column. Its unkeyed
SHA-256 fallback, single hash for every field, and `save()`-based re-hashing are
avoided here.

## Decision

Index field:

- A new field, `EncryptedSearchIndex(source="<field name>", context=None, **kwargs)`,
  is declared by the user next to an encrypted field. It is a text column holding a
  64-character hex HMAC-SHA256 digest. Defaults: `max_length=64`, `db_index=True`,
  `editable=False`, `null` copied from the source field. `unique=True` is allowed
  and gives a real database constraint and uniqueness validation.
- Its value is computed from the source field whenever it is read (a descriptor), with
  the first search key, so `full_clean()`, uniqueness validation, `save()`,
  `bulk_create()`, and `loaddata` always use the current value. A NULL source gives a
  NULL digest. Values loaded from the database are not used for the instance value.
- The index field is optional: fields without one behave exactly as today.

What is hashed:

- The text that is encrypted: the source field's `to_python()`, then
  `get_prep_value()`, then `_to_db_plaintext()`. `EncryptedDateTimeField` converts the
  value to UTC first, so the same moment gives the same digest whatever its offset.
- Lookup values go through the same steps as saved values, so `filter(age="30")`,
  `Decimal("1.5")` against `decimal_places=2`, and naive or aware datetimes match what
  was saved.

Supported source fields:

- Char, Text, Email, URL, UUID, the integer fields, Decimal, Date, DateTime, and Time.
- Boolean (two values: the digest reveals the value), Float (equality is unreliable),
  and JSON (no single canonical text) are rejected by a system check error.

Keys:

- A new setting, `FIELD_ENCRYPTION_SEARCH_KEY`: a urlsafe-base64 secret of at least
  32 bytes, or a list of them. It is separate from `FIELD_ENCRYPTION_KEY`, so rotating
  the Fernet key does not affect the index. `generate_encryption_key` gains an option
  to print one.
- Each index uses a subkey, `HMAC-SHA256(key, "encrypted_model_fields.search:" +
  context)`. `context` defaults to `"<app_label>.<model_name>.<source>"` for the model
  that defines the index field; setting it keeps digests valid when the model or field
  is renamed. Equal values in different fields give different digests.
- New digests use the first key. Lookups match a digest from any configured key, so
  keys can be rotated gradually; a `unique=True` index can see the same value twice
  while two keys are in use.
- A model with an index field and no search key configured fails a system check
  error. There is no unkeyed fallback.

Queries:

- `get_lookup("exact")` and `get_lookup("in")` on a source field that has an index
  return lookups that compare digests on the index column (`index = %s`, or `index IN
  (...)` with one digest per value and key). `filter(field=None)` becomes `IS NULL` on
  the source column, as Django does for `exact`; `None` in an `in` list is ignored, as
  Django does.
- Every other lookup and transform still raises `FieldError` (ADR 0003). This covers
  `iexact`, so Django admin's `"=field"` search prefix is not supported;
  `search_fields = ["field__exact"]` is.
- `get_or_create()` and `update_or_create()` work through `exact`.

Rebuilding:

- A new command, `manage.py rebuild_search_indexes [app_label[.Model[.field]] ...]`,
  computes digests for existing rows, after an index is added, a search key changes,
  or a context changes. Like `rotate_encryption_keys` (ADR 0006), it reads stored
  tokens, decrypts them, and writes each digest with a conditional update in batches,
  without `save()`. Options: `--batch-size`, `--database`, and `--dry-run`, which
  reports stale rows without writing.

Checks:

- New errors: an unsupported source field type, a missing or non-encrypted source
  field, and a missing or invalid search key. The W001 hint (unique on an encrypted
  field) points to an index with `unique=True`.

Release:

- The index field, setting, command, and check IDs are additions to the public API
  (`docs/adr/0005-public-api-and-versioning.md`), released in 1.1.0. The stored format
  of encrypted columns does not change.

## Consequences

- Exact-match search, `in`, `get_or_create()`, and uniqueness work on encrypted values,
  using normal database indexes on every supported backend.
- Anyone with database access can see which rows share a value. The README must say to
  use an index only for values with many possible values.
- If the search key is stolen with the database, low-entropy values (for example SSNs)
  can be found by hashing every candidate. The key should be stored apart from the
  database.
- Writes that bypass `save()` leave the index stale: `QuerySet.update()` of the source
  field, `bulk_update()` and `save(update_fields=...)` that list the source field but
  not the index, and raw SQL. `rebuild_search_indexes --dry-run` finds stale rows and
  the command repairs them. A queryset mixin that keeps the index in step could be
  added later.
- Renaming a model or field without a fixed `context` makes every digest stale until
  the command runs.
- Each index adds a column and a migration, written by the user's `makemigrations`.
- When accepted, ADR 0003's rule (every lookup except `isnull` raises) gains this
  exception for fields with an index; ADR 0003's Status should then note it.

## Alternatives Considered

- `searchable=True` on the encrypted field, adding a hidden column (as
  django-hashed-encrypted-fields and django-money's currency field do): one line
  shorter, but the column is created behind the user's back, relies on
  `creation_counter` workarounds, and is harder to reason about in migrations and
  model inheritance. It could be added later as a shortcut over the explicit field.
- Digest in the same column (`<digest>:<token>`): every write path would keep it in
  step, but it changes the stored format, cannot use ordinary indexes or unique
  constraints, and complicates rotation and loading.
- Deterministic encryption (for example AES-SIV) instead of Fernet: allows equality on
  the encrypted column itself, but adds a second cipher, which this package does not
  support, and leaks equality in the encrypted column for every use.
- Deriving the search key from `FIELD_ENCRYPTION_KEY`: rotating the Fernet key would
  invalidate every index.
- Unkeyed SHA-256: easily reversed for low-entropy values.
- Truncated digests (deliberate collisions, to limit what equality reveals): lookups
  would need to decrypt candidate rows to remove false matches. Not needed for exact
  match.
- Case-insensitive matching (`iexact`): needs a normalization option; left for later.
