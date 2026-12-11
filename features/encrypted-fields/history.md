# Feature History: Encrypted Fields

This append-only record preserves prompts, implementation summaries, and verification
results. Current normative behavior remains in `feature.md`.

## Prompt and Implementation History

### 2026-12-10 - Plan: Tier 1 correctness fixes

Prompt:

> Start work on the Tier 1 fixes now. (Plan approved step by step on 2026-12-10,
> together with the uv and pre-commit changes in `features/packaging-tooling/`.)

Intent:

- Make the test suite run on current Django.
- Load the key on first use and honor `override_settings`.
- Decrypt only in `from_db_value`; raise `DecryptionError` on failure, with opt-in
  plaintext pass-through that never passes Fernet tokens.
- Store datetimes with their offset and read naive values in `connection.timezone`.
- Raise `FieldError` on lookups other than `isnull`; add system checks W001–W003.
- Remove dead code and correct the README.

Affected documents:

- `features/encrypted-fields/feature.md`
- `features/encrypted-fields/SKILL.md`
- `features/encrypted-fields/adr/0001-raise-on-decryption-failure.md`
- `features/encrypted-fields/adr/0002-store-datetimes-with-offset.md`
- `features/encrypted-fields/adr/0003-reject-lookups-on-encrypted-fields.md`

Current behavior relied on (documented before the change):

- `CRYPTER` is built at import; `to_python` and `from_db_value` both decrypt and pass
  values through on `InvalidToken`; datetimes on SQLite and MySQL are stored naive in
  UTC and read back in `TIME_ZONE`; lookups compare plaintext with ciphertext and
  match nothing. The datetime shift and the double encryption after a failed decrypt
  were confirmed with scratch tests on 2026-12-10.

Implementation summary:

- Step 0 (documentation only): created this feature folder, documented current and
  intended behavior, and recorded ADRs 0001–0003. Code steps 1 and 5–9 follow, each
  as its own commit after maintainer review.

Verification:

- Documentation only; no code changed.

## Consolidated Implementation Notes

- Note important implementation details here after code is generated.

## Consolidated Verification Notes

- Record commands, checks, or manual verification here.
