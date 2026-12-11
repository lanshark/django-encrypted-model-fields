# ADR 0001: Raise on Decryption Failure, with Opt-In Plaintext Pass-Through

## Status

Accepted

## Date

2026-12-10

## Context

When a stored value cannot be decrypted (`InvalidToken`), the fields return the stored
string unchanged. With a missing or wrong key, application code receives ciphertext as
if it were the value, and saving that record encrypts the ciphertext again. A scratch
test on 2026-12-10 confirmed that after such a save the value is unreadable even with
every key configured. The pass-through also lets columns that still hold plaintext
keep working, which some users may rely on while migrating to encrypted fields.
Decryption also happens in `to_python`, which runs on form input as well as on
database values.

## Decision

- Decrypt only in `from_db_value`. `to_python` performs type conversion only.
- When decryption fails, raise `encrypted_model_fields.fields.DecryptionError`.
- Add the setting `FIELD_ENCRYPTION_ALLOW_PLAINTEXT` (default `False`). When it is
  `True`, a stored value that is not a Fernet token is returned as plaintext. A value
  that is a Fernet token but cannot be decrypted always raises, so a re-save can
  never encrypt ciphertext.

## Consequences

- Key mistakes surface immediately instead of corrupting data.
- Plaintext migration remains possible, but only when explicitly enabled.
- Code that relied on silently receiving ciphertext will now get an error; this is a
  breaking change, released in 0.7.0 and listed in the CHANGELOG.
- Fixtures that contain ciphertext no longer load through `to_python`.

## Alternatives Considered

- Always raise, with no pass-through: safest, but leaves no supported path for
  migrating existing plaintext columns.
- Log a warning and pass through: still exposes ciphertext to application code;
  preventing double encryption would need extra logic on save.
