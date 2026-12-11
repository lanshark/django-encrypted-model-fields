# Feature: Encrypted Fields

## Purpose

Provide Django model fields that encrypt values with Fernet before they are written to
the database and decrypt them when they are loaded, so that selected columns are
protected at rest while models are used like ordinary Django models.

## Status

Implemented; Tier 1 changes proposed for 0.7.0 (see `docs/vision.md`, Release Path).
Requirements marked "(0.7.0)" describe intended behavior that the code does not have
yet. Until each lands, `docs/architecture.md` (System Overview) describes the current
code.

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
- Integer fields validate against the integer range for their type. (Planned, after
  Tier 1) The range is fixed per field type instead of being read from the default
  database connection, so it is correct in multi-database projects.

Keys:

- `FIELD_ENCRYPTION_KEY` is a urlsafe-base64 Fernet key, or a list or tuple of keys.
  The first key encrypts; every key can decrypt (`MultiFernet`).
- A missing, empty, or malformed setting raises `ImproperlyConfigured` when the key is
  first needed.
- (0.7.0) The key is not read at import time. The crypter is built on first use,
  cached, and rebuilt when Django's `setting_changed` signal fires for
  `FIELD_ENCRYPTION_KEY`. `get_crypter()`, `encrypt_str()`, and `decrypt_str()` keep
  their signatures; `encrypted_model_fields.fields.CRYPTER` remains readable.
- `manage.py generate_encryption_key` prints a new Fernet key. (0.7.0) It works in
  projects that already import the fields.

Saving and loading:

- Saving converts the value with the wrapped field's preparation, then `str()`, then
  encrypts it. `None` is stored as `NULL`.
- (0.7.0) Values are decrypted only when loaded from the database
  (`from_db_value`). `to_python` performs type conversion only and never decrypts.
- (0.7.0) A stored value that cannot be decrypted raises
  `encrypted_model_fields.fields.DecryptionError`. See ADR 0001.
- (0.7.0) With `FIELD_ENCRYPTION_ALLOW_PLAINTEXT = True` (default `False`), a stored
  value that is not a Fernet token is returned as plaintext, so existing unencrypted
  columns can be migrated by loading and re-saving records. A value that is a Fernet
  token but cannot be decrypted still raises.
- (0.7.0) `EncryptedDateTimeField` stores an ISO 8601 string that includes the UTC
  offset. When loading with `USE_TZ = True`, a stored value without an offset is
  interpreted in `connection.timezone` (UTC unless the database sets `TIME_ZONE`).
  See ADR 0002.

Queries:

- (0.7.0) Lookups and transforms other than `isnull` on an encrypted field raise
  `django.core.exceptions.FieldError` with a message explaining that encrypted values
  cannot be queried. See ADR 0003.
- (0.7.0) System checks warn when an encrypted field sets `unique=True`
  (`encrypted_model_fields.W001`), `db_index=True` (`W002`), or `primary_key=True`
  (`W003`).
- Ordering by an encrypted field is not supported and is documented as such; it cannot
  be blocked through the lookup API.

## Acceptance Criteria

- Every field type in `testapp.models.TestModel` round-trips its value, including
  `None`, Unicode text, and integer range limits.
- The stored database value of every encrypted field starts with the Fernet token
  prefix `gAAAAA`.
- Keys can be rotated: data written with key A is readable with `[B, A]`, is
  re-encrypted with B on save, and is then readable with `[B]` alone.
- (0.7.0) `override_settings(FIELD_ENCRYPTION_KEY=...)` takes effect without manual
  resets, and `import encrypted_model_fields.fields` succeeds with no key configured.
- (0.7.0) Loading a value encrypted with a key that is no longer configured raises
  `DecryptionError`; with `FIELD_ENCRYPTION_ALLOW_PLAINTEXT = True` it still raises.
- (0.7.0) With `FIELD_ENCRYPTION_ALLOW_PLAINTEXT = True`, a plaintext stored value is
  returned unchanged and is encrypted when the record is saved.
- (0.7.0) Under `TIME_ZONE = "America/New_York"` on SQLite, an aware datetime saved and
  reloaded is equal to the original; a row written by 0.6.x code reads back
  correctly.
- (0.7.0) `filter(enc_char_field="x")` raises `FieldError`;
  `filter(enc_char_field__isnull=True)` works.
- (0.7.0) A model with `EncryptedCharField(unique=True)` produces warning
  `encrypted_model_fields.W001` from `manage.py check`.

## Constraints

- Encryption is Fernet from `cryptography`; no other cipher is supported.
- Fernet tokens are randomized, so equal plaintexts never produce equal ciphertexts.
  Searchable encryption is a roadmap item and needs its own design and ADR.
- Behavior changes are released together in 0.7.0 and listed in the CHANGELOG.
- Fixtures that contain ciphertext stop loading in 0.7.0 (`dumpdata` writes
  plaintext, so normal fixture round-trips are unaffected).

## Open Questions

- None at present.
