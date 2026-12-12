# ADR 0005: Expressions on Encrypted Fields

## Status

Accepted

## Date

2026-12-11

## Context

Django lets a field be saved from an expression instead of a value: `update(field=F(...))`,
`update(field=Value(...))`, `create(field=Value(...))`, and `bulk_update()`, which builds
`Case(When(pk=..., then=Value(value, output_field=field)), ...)`. Django's
`Field.get_db_prep_save` returns expressions unchanged so the database evaluates them.

`EncryptedMixin.get_db_prep_save` (0.8.0 and earlier) instead converts every value with
`str()` and encrypts the text. For an expression this stores its representation, such as
`"Value('x')"`, `"Col(...)"`, or `"CASE WHEN ... END"`, without any error. `bulk_update()`
on an encrypted field therefore corrupts the data it writes.

On inserts Django does not call `get_db_prep_save` for expressions, so
`create(field=Value("x"))` stores `"x"` unencrypted.

The database cannot encrypt, so an expression can only be saved to an encrypted field if
the values it produces are already encrypted.

## Decision

`EncryptedMixin` checks expressions when a field is saved, in both `pre_save` (inserts and
`save()`) and `get_db_prep_save` (updates):

- A top-level `Value(x)` whose `output_field` is not an encrypted field is replaced by
  `x`, which is then encrypted as usual.
- These expressions are passed to the database unchanged:
  - `Value` with an encrypted `output_field` (it encrypts itself when compiled for
    saving);
  - a column reference to an encrypted field (`F()` resolves to `Col`), which copies the
    stored token;
  - `Case` whose `When` results and default are all allowed (as built by
    `bulk_update()`), and `Cast` of an allowed expression (PostgreSQL's `bulk_update()`).
- Any other expression raises `FieldError`, naming the field.

## Consequences

- `bulk_update()`, `update()` with `Value`, and copies between encrypted fields work on
  encrypted fields.
- Expressions that compute a value in the database (functions, arithmetic, subqueries,
  `F()` to an unencrypted field) fail loudly instead of storing garbage or plaintext.
- A column copied with `F()` keeps its token, so it can be read with any key that could
  read the source.

## Alternatives Considered

- Return all expressions unchanged, as Django does: `Value("x")` would store plaintext and
  `Lower(F("field"))` would store a lowercased token that cannot be decrypted.
- Reject every expression: `bulk_update()` would stop working, and it is used by Django
  itself and by common libraries.
- Decide by the expression's `output_field` alone: functions such as `Lower()` take their
  `output_field` from their source column, so they would pass.


## Correction (2026-12-11)

The Context above says `create(field=Value("x"))` stored `"x"` unencrypted. That was
inferred from Django's source and is wrong: testing the 0.8.0 release shows `create()`
and `save()` with `Value("x")` stored the encrypted text `"Value('x')"`, like
`update()`. It also showed that 0.8.0's `bulk_update()` of integer and date fields
raised `TypeError` rather than storing text. The Decision is unchanged.
