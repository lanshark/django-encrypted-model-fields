# ADR 0008: Store Binary Values as Encrypted Bytes

## Status

Accepted (2026-12-12)

## Date

2026-12-12

## Context

Every encrypted field stores a Fernet token in a text column, made from the text form
of the value (`_to_db_plaintext()`), encoded as UTF-8. Binary data is not text: it is
not valid UTF-8 in general, so the text path cannot carry it. The stored format is
part of the public API (`docs/adr/0005-public-api-and-versioning.md`), so the format
for binary values must be chosen once.

`FIELD_ENCRYPTION_ALLOW_PLAINTEXT` lets existing unencrypted columns be read while
they are migrated. When Django changes a `BinaryField` column to a text column, the
database converts the bytes to its own text form (for example `\x68656c6c6f` on
PostgreSQL), so the stored text is not the original data.

## Decision

- `EncryptedBinaryField` encrypts the value's bytes directly: the stored value is
  `Fernet.encrypt(bytes(value))`, a token in the text column, like every other field.
  Decryption gives the bytes back.
- Values load as `bytes`; `bytes`, `bytearray`, and `memoryview` can be saved.
- A stored value that is not a valid token always raises `DecryptionError`, whatever
  `FIELD_ENCRYPTION_ALLOW_PLAINTEXT` says, and the commands report it as
  undecryptable. Encrypted fields declare whether plaintext pass-through applies to
  them; only the binary field opts out.
- The field cannot have an `EncryptedSearchIndex` (check `E002`).

## Consequences

- Tokens are as small as Fernet allows; `rotate_encryption_keys` works on them
  unchanged.
- An existing `BinaryField` cannot be converted by changing the field class; it needs
  a data migration (add the encrypted field, copy the values, remove the old field).
  The README describes it.
- The whole value is held in memory to encrypt or decrypt, as Django's `BinaryField`
  holds it anyway.

## Alternatives Considered

- Base64-encode the bytes, then encrypt the text: reuses the text path, but adds a
  third to the size inside a token that is already base64.
- Allow plaintext pass-through for binary fields: the database's text form of the
  bytes would be returned as data, silently wrong.
- A binary column (`bytea`, `BLOB`) holding the raw Fernet token: differs from every
  other encrypted column and from what the commands expect, for a small saving.
