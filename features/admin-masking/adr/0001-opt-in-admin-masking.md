# ADR 0001: Opt-In Admin Masking

## Status

Accepted (2026-12-12)

## Date

2026-12-12

## Context

Encrypted fields decrypt transparently, so the Django admin shows their full values
to every staff user who can view the model. Projects storing values such as social
security or card numbers often want staff to see only enough to recognize a record.
django-hashed-encrypted-fields does this by replacing
`django.contrib.admin.utils.display_for_field` for the whole site, which changes every
admin in the project, depends on a private Django utility, and masks only the change
list. The mask format is visible to users and becomes part of this package's public
API (`docs/adr/0005-public-api-and-versioning.md`).

## Decision

- Masking is opt-in for each `ModelAdmin`, through `MaskedFieldsAdminMixin` and its
  `masked_fields` dict (field name to visible characters), in a new module
  `encrypted_model_fields.admin` that the package does not import by itself.
- Masked fields are masked in the change list and are read-only and masked in the
  change form, so the full value is never rendered for a user who may not see it.
  The add form is not masked: it has no stored value to hide, and staff must be able
  to enter one. `can_view_unmasked(request, field_name)` (False by default) restores the
  normal display and editing for chosen users.
- The mask is four `*` characters followed by the last N characters of the value's
  text; it never shows the value's length. `mask()` is public.
- The mixin works with any concrete, non-relation model field. Invalid
  `masked_fields` entries, and masked fields in `list_editable` or `list_filter`
  (which would show the values), are admin check error `encrypted_model_fields.E004`.

## Consequences

- No admin outside the ones that opt in changes, and no private Django API is
  patched.
- Staff without `can_view_unmasked` cannot edit masked fields in the admin.
- Masking is display only: admin search, exports, APIs, and custom callables are not
  masked, and the README says so.
- Changing the mask format later is a breaking change.

## Alternatives Considered

- Patch `display_for_field` site-wide (the other project's approach): affects every
  admin and relies on private API.
- A masked form widget that keeps the field editable: the widget would have to render
  something other than the value and tell an unchanged mask from a new value, which
  is error-prone; read-only plus `can_view_unmasked` is simpler and safe.
- A mask the length of the hidden part (`*******6789`): shows the value's length.
- A field option (`EncryptedCharField(mask=4)`): ties display to the model and to
  encrypted fields only; masking belongs to the admin.
