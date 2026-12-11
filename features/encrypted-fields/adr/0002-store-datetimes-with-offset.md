# ADR 0002: Store Datetimes with Their Offset

## Status

Accepted

## Date

2026-12-10

## Context

`EncryptedDateTimeField` encrypts whatever the database backend's datetime adaptation
produces. On SQLite and MySQL, Django converts aware datetimes to naive values in
`connection.timezone` (UTC by default) before saving. On load, the field makes naive
values aware in `TIME_ZONE`, so whenever `TIME_ZONE` is not UTC the value shifts by the
UTC offset. A scratch test on 2026-12-10 stored `12:00+00:00` and read back
`12:00-04:00` under `America/New_York`. PostgreSQL keeps the offset in the stored string
(inferred from Django's backend), so it is not affected.

## Decision

- On save, store the aware datetime as an ISO 8601 string that includes its offset,
  on every backend.
- On load with `USE_TZ = True`, interpret a stored value without an offset in
  `connection.timezone`, the rule Django itself uses for these backends. This reads
  rows written by 0.6.x correctly.
- With `USE_TZ = False`, keep values naive, as Django does.

## Consequences

- Datetimes round-trip exactly on every backend and in every `TIME_ZONE`.
- Existing rows are read correctly without a data migration; they are rewritten in
  the new format the next time each record is saved.
- Stored formats differ between old and new rows until records are re-saved; both are
  handled on read.

## Alternatives Considered

- Store the offset for new saves only, keeping today's read rule: existing rows would
  stay wrong.
- Document the limitation and require `TIME_ZONE = "UTC"`: leaves a silent
  data-correctness bug in place.
