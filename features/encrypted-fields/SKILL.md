---
name: encrypted-fields
description: Use when changing encrypted model field behavior, key handling (FIELD_ENCRYPTION_KEY, FIELD_ENCRYPTION_SEARCH_KEY), decryption, lookups, search indexes, system checks, or their tests in django-encrypted-model-fields.
---

# Encrypted Fields Skill

Use this skill when changing `features/encrypted-fields/` requirements or implementation
code for Encrypted Fields: `encrypted_model_fields/fields.py`, the
`generate_encryption_key`, `rotate_encryption_keys`, and `rebuild_search_indexes`
management commands,
`testapp/`, and the README sections on usage and keys.

## Before Editing Code

1. Read `AGENTS.md`, `docs/ai/workflow.md`, `docs/vision.md`, `docs/architecture.md`,
   and this feature's `feature.md`.
2. Record the user's modifying prompt in this feature's `history.md`.
3. Update requirements and acceptance criteria in `feature.md` before implementation.
4. Add or update ADRs in `adr/` for durable architectural choices.

## Implementation Guidance

- Keep changes scoped to this feature unless an ADR justifies a broader change.
- Follow established project conventions from `docs/architecture.md` and `AGENTS.md`.
- Prefer explicit behavior and testable acceptance criteria.
- Preserve existing user work.
- Never return ciphertext to application code as if it were the value. Values that
  are Fernet tokens are never passed through on read, so re-saving a record cannot
  encrypt it twice.
- Do not read `FIELD_ENCRYPTION_KEY` at import time.
- Every field type in `testapp.models.TestModel` must round-trip in the tests; add a
  model field and a migration when a new field type is added.
- Test timezone-sensitive behavior with a non-UTC `TIME_ZONE`.
- `rotate_encryption_keys` works on stored tokens (ADR 0006): never load and `save()`
  models in it, and keep writes conditional on the token that was read.
- Expressions saved to encrypted fields must yield encrypted values (ADR 0005); when
  adding support for a new expression, add it to `_yields_encrypted` with a test.
- Search indexes (ADR 0007): the digest is always of `_search_text()`, the same text
  that is encrypted, for saved values, lookup values, and `rebuild_search_indexes`;
  a change to a field's stored text must change all three together (and invalidates
  existing digests, so it needs a rebuild note). Never add an unkeyed hash or reuse
  `FIELD_ENCRYPTION_KEY` for digests. Keep `_SearchIndexDescriptor` a data
  descriptor and keep `EncryptedSearchIndex.pre_save` overridden (it makes
  `update_or_create()` save the index).
- Behavior that users can observe (errors, settings, lookups) must also be documented
  in the README.

## Validation

- Run the smallest useful validation for the change (see `docs/ai/workflow.md`).
- Before pushing, also run the oldest supported versions, which CI tests:
  `uv run --isolated --python 3.10 --with "django>=5.2,<5.3" pytest` and
  `uv run --isolated --python 3.10 --resolution lowest-direct pytest`. Avoid
  `datetime.UTC` and other Python 3.11+ names, and check Django behavior that
  changed after 5.2.
- Record validation results in `history.md`.
- If validation cannot be run, document the reason.

## When to Ask the User

Ask before implementation when product behavior, data contracts, or architectural
choices are ambiguous enough that different reasonable answers would produce different
outcomes.
