# Feature: Admin Masking

## Purpose

Let a project show chosen field values masked in the Django admin (for example
`****6789` for a social security number), so staff can recognize a record without
seeing the full value. Masking is opt-in for each `ModelAdmin` and changes only what
the admin displays; stored values and queries are unchanged.

## Status

Planned for 1.1.0 (unreleased). See `adr/0001-opt-in-admin-masking.md`.

## Requirements

- (Planned) `encrypted_model_fields.admin.mask(value, visible=4)` returns `"****"`
  followed by the last `visible` characters of `str(value)`. The mask is always four
  `*` characters, so it does not show the value's length. A value of `visible`
  characters or fewer, and any value when `visible` is 0, gives `"****"` alone.
  `None` and `""` are returned unchanged. `visible` must be a non-negative integer
  (`ValueError` otherwise).
- (Planned) `encrypted_model_fields.admin.MaskedFieldsAdminMixin`, used before
  `ModelAdmin` in the bases, reads `masked_fields`: a dict of model field name to
  the number of characters left visible (default empty).
  - Change list: a masked field named in `list_display` shows `mask(value)`; the
    column header is the field's `verbose_name`, and an empty value shows the
    admin's `empty_value_display`.
  - Change and add forms: a masked field is read-only and shows `mask(value)`; the
    full value is not rendered in the page, and saving the form does not change it.
  - `can_view_unmasked(request, field_name)` returns False by default. Where it
    returns True, the field is displayed and editable as without the mixin.
- (Planned) The mixin works with any model field, encrypted or not.
- (Planned) `ModelAdmin` checks report a `masked_fields` name that is not a concrete
  field of the model, or a visible count that is not a non-negative integer, as error
  `encrypted_model_fields.E004`.
- (Planned) `encrypted_model_fields` does not import the admin module, so projects
  without `django.contrib.admin` are unaffected.

## Acceptance Criteria

- (Planned) `mask()` handles short, empty, `None`, `visible=0`, and non-text values
  (integers, dates).
- (Planned) With the test client and a staff user, the change list shows `****6789`
  and the full value appears nowhere in the response; the change form shows the field
  masked and read-only; posting the form leaves the stored value unchanged.
- (Planned) With `can_view_unmasked` returning True, the change list and form show
  and accept the full value.
- (Planned) An unknown field name, and a negative visible count, give `E004`.

## Constraints

- Masking is display only. Admin search can still find a record by the full value,
  and exports, APIs, the shell, logs, and custom display callables are not masked
  (callables can call `mask()`).
- The mask format (`"****"` plus the last N characters) is public API
  (`docs/adr/0005-public-api-and-versioning.md`).

## Open Questions

- None.
