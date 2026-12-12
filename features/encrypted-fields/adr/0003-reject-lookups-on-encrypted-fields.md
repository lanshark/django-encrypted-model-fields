# ADR 0003: Reject Lookups on Encrypted Fields

## Status

Accepted. Amended by ADR 0007 (2026-12-11): on a field that has an
`EncryptedSearchIndex`, `exact` and `in` compare digests on the index column.

## Date

2026-12-10

## Context

Fernet tokens are randomized: encrypting the same value twice gives different
ciphertext. A filter such as `filter(enc_char_field="abc")` compares a plaintext value
with ciphertext and silently matches nothing (confirmed on 2026-12-10). The same
applies to admin search, `get_or_create`, and uniqueness validation. Database indexes
and unique constraints on encrypted columns are meaningless for the same reason.

## Decision

- `get_lookup()` and `get_transform()` on encrypted fields raise
  `django.core.exceptions.FieldError` for every lookup except `isnull`, with a message
  explaining that encrypted values cannot be queried.
- System checks warn when an encrypted field sets `unique=True`
  (`encrypted_model_fields.W001`), `db_index=True` (`W002`), or `primary_key=True`
  (`W003`).
- Ordering cannot be intercepted through the lookup API; it is documented as
  unsupported.

## Consequences

- Queries that could never work fail loudly at the call site.
- Projects that filter or search on encrypted fields (for example in admin
  `search_fields`) get errors after upgrading; this is a breaking change for 0.7.0.
- Searchable encryption, if added later, will need its own field type and ADR.

## Alternatives Considered

- Raise without system checks: misconfigured `unique` or `db_index` would go
  unnoticed until a query or save fails.
- Document only: keeps silent empty results.
