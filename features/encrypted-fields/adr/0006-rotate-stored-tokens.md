# ADR 0006: Rotate Stored Tokens in Place

## Status

Accepted

## Date

2026-12-11

## Context

`FIELD_ENCRYPTION_KEY` can list several keys: the first encrypts, all decrypt. To retire an
old key, every stored value encrypted with it must be re-encrypted with the new key. Until
now the README told users to load and save every record, which:

- calls `save()`, so signals fire and `auto_now` fields change;
- converts each value to its Python type and back, which can change its stored form;
- overwrites any change the application made to the row while the script ran.

`MultiFernet.rotate()` re-encrypts a token with the first key without the caller handling
the plaintext.

## Decision

The `rotate_encryption_keys` command works on stored tokens:

- It reads raw column values with the ORM (an `ExpressionWrapper` with a `TextField`
  output, so the field's decryption is not applied), in batches ordered by primary key.
- It rotates each token with `MultiFernet.rotate()`, skipping tokens the first key already
  decrypts.
- It writes each new token with `UPDATE ... SET column = new WHERE pk = %s AND column =
  old`, in one transaction per batch. A row whose value changed since it was read is left
  alone and counted.
- Undecryptable tokens are reported by primary key and left unchanged; the command exits
  with an error after processing everything else.
- With `FIELD_ENCRYPTION_ALLOW_PLAINTEXT = True`, values that are not Fernet tokens are
  encrypted, applying the same rule as loading.

## Consequences

- Rotation can run while the application is writing, without losing writes.
- Stored values keep their exact plaintext; only the key changes. `MultiFernet.rotate()`
  keeps each token's original timestamp, which this package does not use.
- Rows are not validated or saved through models, so model `save()` overrides and signals
  are not run.
- The command must be re-run, or the old key kept, if the application still writes with
  the old key as the first key while the command runs.

## Alternatives Considered

- Load and `save()` each record: has the problems listed above.
- `QuerySet.update()` for writes: it passes values through the field's encryption, and
  conditions on encrypted columns are rejected (ADR 0003).
- Lock rows with `select_for_update()`: not supported on SQLite, and it blocks the
  application while a batch runs; the conditional update is portable and lock-free.
