# ADR 0003: GitHub Actions CI and PyPI Trusted Publishing

## Status

Accepted. The upload step (`uv publish`) is superseded by
`docs/adr/0004-pypi-attestations-with-pypa-publish-action.md`.

## Date

2026-12-10

## Context

The project has no running CI: the Travis configuration was removed in 0.7.0, and the
tox matrix lists only end-of-life Python and Django versions. Some behavior depends on
the database backend (for example, how SQLite, MySQL, and PostgreSQL store
datetimes), but tests have only run on SQLite. Releases have been uploaded to PyPI by
hand; 0.7.0 was released on GitHub only. The maintainer wants releases to reach PyPI
from GitHub without storing a long-lived API token, and with a human approval before
each upload.

## Decision

- Run CI on GitHub Actions for every push and pull request:
  - a lint job running pre-commit;
  - SQLite tests on every supported combination (Django 5.2 on Python 3.10–3.14;
    Django 6.0 and 6.1 on Python 3.12–3.14);
  - one job on the lowest allowed versions (`uv` lowest-direct resolution);
  - PostgreSQL and MySQL tests on the oldest (Python 3.10, Django 5.2) and newest
    (Python 3.14, Django 6.1) combinations.
- Remove tox. CI and local one-off checks select versions with uv.
- Pin every third-party action to a full commit SHA, and let Dependabot propose
  updates for actions and Python dependencies.
- Publish from a separate workflow triggered when a GitHub release is published: build
  with `uv build`, test the built wheel in a clean environment, then upload with
  `uv publish` using PyPI trusted publishing (OIDC). The upload job runs in a
  protected `pypi` GitHub environment that requires the maintainer's approval.
- This replaces the "published by hand until the 0.8.x release workflow" note in
  ADR 0001; the rest of ADR 0001 stands.

## Consequences

- Backend-specific behavior is tested on the databases it affects.
- No PyPI token is stored in GitHub; a compromised repository secret cannot publish.
- Every PyPI upload needs an explicit approval, so publishing a GitHub release alone
  does not reach PyPI.
- The maintainer must configure the trusted publisher on PyPI and the `pypi`
  environment on GitHub once.
- About 17 CI jobs per push; PostgreSQL and MySQL are not tested on middle
  combinations.

## Alternatives Considered

- Keep tox (with tox-uv) and call it from CI: one more tool and configuration file to
  keep in step with the CI matrix.
- Full matrix on all three databases: about 36 jobs for little extra coverage.
- Upload with a stored PyPI API token: a long-lived secret in the repository.
- Upload automatically without approval: a mistaken release would reach PyPI
  immediately, and PyPI versions cannot be reused.
