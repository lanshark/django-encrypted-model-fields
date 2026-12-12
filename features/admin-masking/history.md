# Feature History: Admin Masking

This append-only record preserves prompts, implementation summaries, and verification
results. Current normative behavior remains in `feature.md`.

## Prompt and Implementation History

### 2026-12-12 - Admin masking

Prompt:

> Are there other ideas from the other repo that are worth adopting
>
> let's add the admin masking next
>
> Approve, run all steps

Intent:

- Add opt-in masking of chosen fields in the Django admin, adapted from
  django-hashed-encrypted-fields (which patches `display_for_field` site-wide): a
  `MaskedFieldsAdminMixin` with `masked_fields`, a public `mask()` helper, read-only
  masked fields in the change form, a `can_view_unmasked()` hook, and check `E004`.
  For 1.1.0. Steps: docs and ADR 0001; code and tests; README and CHANGELOG.

Affected documents:

- `features/admin-masking/feature.md`, `SKILL.md`,
  `adr/0001-opt-in-admin-masking.md`
- `docs/vision.md`, `docs/architecture.md`, `README.md`, `CHANGELOG.md`

## Consolidated Implementation Notes

- See the entries above.

## Consolidated Verification Notes

- See the entries above.
