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

Implementation summary:

- Step 1 (`bb6f5ea`): feature folder (`scripts/new-feature.sh`), `feature.md`,
  `SKILL.md`, ADR 0001 (Accepted with the plan's approval), `docs/vision.md`.
- Step 2, `encrypted_model_fields/admin.py` (new):
  - `mask(value, visible=4)` and `MASK = "****"`.
  - `MaskedFieldsAdminMixin`: `masked_fields`, `can_view_unmasked()`. Each masked
    field gets one display callable per admin instance, named after the field (so
    CSS classes and help text match) with the field's `verbose_name` as its
    description. `get_list_display()` and `get_list_display_links()` swap names for
    callables. For an existing object, `get_exclude()` adds the masked names
    (keeping the form's `Meta.exclude`, which `get_form()` reads only when
    `get_exclude()` returns None), `get_readonly_fields()` swaps or adds the
    callables, `get_fields()` swaps declared names or moves the callables back to
    model field order, and `get_fieldsets()` swaps names in declared fieldsets.
  - `check()` adds `E004`.
- Changes from the plan, made while implementing (`feature.md` and ADR 0001 updated
  in this branch before merge):
  - The add form is not masked: read-only there would stop staff entering the value,
    and there is no stored value to hide.
  - `E004` also covers a masked field in `list_editable` (its input would show the
    value) or `list_filter` (the sidebar lists values), and relation fields.
- `testapp/admin.py`: a separate `masking_site` with `MaskedSearchModelAdmin` on
  `SearchModel` (`email` masked to 4, `code` to 0); `testapp/urls.py` serves it.
- `testapp/test_admin_masking.py` (new, 19 tests): `mask()`; change list, change
  form, save, add form, and `can_view_unmasked` through the test client, asserting
  the full values are absent from the response; declared fields and fieldsets,
  existing read-only fields and exclude, a custom form's `Meta.exclude`, empty
  values, list display links; `E004` cases; the package does not import the module.
- Found by the Python 3.10 run: zero-argument `super()` inside a comprehension fails
  before Python 3.12 (comprehensions were separate scopes); the call moved out.

Verification (step 2):

- `uv run pytest`: 235 passed, 1 skipped on SQLite with Python 3.10/Django 5.2,
  Python 3.11/Django 5.2, Python 3.12/Django 6.0, the lowest versions, and Python
  3.15/Django 6.1; PostgreSQL 14 (Python 3.10/Django 5.2) and 18 (Django 6.1); MySQL
  8.0 (Python 3.10/Django 5.2) and 8.4 (Python 3.14/Django 6.1). The first run failed
  3 tests on Python 3.10 (the `super()` issue above); after the fix, Python 3.10,
  PostgreSQL 14 and MySQL 8.0 were rerun. Podman containers stopped afterwards.
- `uv run pre-commit run --all-files`: all hooks pass.

Step 3:

- README: "Masking Values in the Admin" (example, change list and form behavior,
  `can_view_unmasked()`, `E004`, `mask()`, what is not masked), and the public API
  list (the admin names and `E004`). CHANGELOG entry under "Unreleased (1.1.0)",
  whose heading and upgrade note now cover all three features.
  `docs/architecture.md`: the module and a decision entry.
- Documentation only; `uv run pytest` (235 passed, 1 skipped) and
  `uv run pre-commit run --all-files` pass.

### 2026-12-12 - Type hints

Prompt:

> start on the type modiications (recorded in `features/packaging-tooling/history.md`)

Intent:

- Annotate this feature's code for strict mypy with django-stubs, with no runtime
  behavior change. Requirements, the ADR, and verification are in the
  packaging-tooling feature (`docs/adr/0006-ship-type-hints.md`).

## Consolidated Implementation Notes

- See the entries above.

## Consolidated Verification Notes

- See the entries above.
