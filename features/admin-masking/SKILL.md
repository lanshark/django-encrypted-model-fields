---
name: admin-masking
description: Use when changing admin masking (encrypted_model_fields.admin, mask(), MaskedFieldsAdminMixin, masked_fields, check E004) or its tests in django-encrypted-model-fields.
---

# Admin Masking Skill

Use this skill when changing `features/admin-masking/` requirements or the code in
`encrypted_model_fields/admin.py` and its tests.

## Before Editing Code

1. Read `AGENTS.md`, `docs/ai/workflow.md`, `docs/vision.md`, `docs/architecture.md`,
   and this feature's `feature.md`.
2. Record the user's modifying prompt in this feature's `history.md`.
3. Update requirements and acceptance criteria in `feature.md` before implementation.
4. Add or update ADRs in `adr/` for durable architectural choices.

## Implementation Guidance

- Masking stays opt-in for each `ModelAdmin`; never patch Django's admin utilities
  (`display_for_field`) for the whole site (ADR 0001).
- A masked value must never reach the rendered page for a user without
  `can_view_unmasked`: test that the full value is absent from the response, not
  only that the masked text is present.
- The mask format is public API; changing it needs a new ADR and a major version.
- `encrypted_model_fields/__init__.py` must not import `admin.py`.

## Validation

- Run the smallest useful validation for the change (see `docs/ai/workflow.md`),
  including Python 3.10 with Django 5.2 before pushing.
- Record validation results in `history.md`.
- If validation cannot be run, document the reason.

## When to Ask the User

Ask before implementation when product behavior, data contracts, or architectural
choices are ambiguous enough that different reasonable answers would produce different
outcomes.
