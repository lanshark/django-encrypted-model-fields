# ADR 0004: Store Decimal and JSON Values

## Status

Accepted

## Date

2026-12-11

## Context

1.0.0 adds seven encrypted field types. Encrypted fields store the encrypted string
form of the prepared Python value (`str(get_prep_value(value))`) in a text column, and
load it with `to_python`. A prototype showed that Decimal, Float, UUID, URL, Time, and
PositiveBigInteger values round-trip this way, but two types need decisions:

- **Decimal.** A plain `DecimalField` loads values rounded to `decimal_places`: the
  database's `numeric` column rounds them (PostgreSQL, MySQL), or Django's SQLite
  converter does on reading. Since Django 5, the field itself does not round before
  saving. An encrypted column is text, so nothing rounds: `Decimal("1.5")` would load
  as `Decimal("1.5")` instead of `Decimal("1.50")`, and a value with more digits than
  the field allows would be stored as given.
- **JSON.** `str()` of a dict is its Python repr (`{'a': None, 'b': True}`), not
  JSON, and `JSONField.to_python` returns the loaded text unchanged, so documents do
  not round-trip. Django's `JSONField` serializes in `get_db_prep_value` and parses in
  `from_db_value`, both of which the encrypted field replaces.

## Decision

- `EncryptedDecimalField` formats the value with Django's
  `django.db.backends.utils.format_number(value, max_digits, decimal_places)` before
  encrypting. Loaded values equal what a plain `DecimalField` returns. A value that
  needs more than `max_digits` digits after rounding raises
  `decimal.InvalidOperation` on save, as a `numeric` column raises an error; model
  validation (`full_clean()`, forms) reports it earlier.
- `EncryptedJSONField` encrypts `json.dumps(value, cls=self.encoder)` and loads with
  `json.loads(text, cls=self.decoder)`. Python `None` is stored as SQL NULL, as
  Django's `JSONField` does by default. A top-level JSON `null` (Django's
  `Value(None, JSONField())`) is not supported; JSON `null` inside a document is kept.
- `EncryptedJSONField` skips `JSONField`'s check that the database supports JSON,
  because its column is text.

## Consequences

- Decimal values behave the same as with an unencrypted `DecimalField`, including
  their precision after loading.
- JSON documents round-trip through standard JSON text, so custom types need an
  `encoder` (for example `DjangoJSONEncoder`) and, if wanted, a `decoder`, exactly as
  with `JSONField`.
- JSON key and path lookups are unavailable, like all lookups on encrypted fields
  (ADR 0003).

## Alternatives Considered

- Store Decimal values as given: loaded precision would differ from `DecimalField`
  and depend on the input.
- Store JSON with Django's `adapt_json_value`: it returns database-adapter objects on
  some backends (psycopg's `Jsonb`), not text that can be encrypted.
- Represent a top-level JSON `null` with a marker: it would add a stored format only
  this package understands, for a rare case.
