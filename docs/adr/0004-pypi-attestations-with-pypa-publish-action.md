# ADR 0004: PyPI Attestations with the PyPA Publish Action

## Status

Accepted

## Date

2026-12-11

## Context

ADR 0003 publishes releases to PyPI from GitHub Actions with trusted publishing, and
uploads with `uv publish`. The 0.8.0 release worked that way, but its files on PyPI
have no attestations (PEP 740 digital attestations, shown on PyPI as verified
provenance). `uv publish` does not create attestations. The PyPA publish action,
`pypa/gh-action-pypi-publish`, creates and uploads them automatically when it runs
with trusted publishing. The maintainer asked for attestations (issue #4).

## Decision

- Upload with `pypa/gh-action-pypi-publish` instead of `uv publish`, pinned to a full
  commit SHA like the other actions. It runs in the existing `publish` job ("Upload
  to PyPI"), in the protected `pypi` environment with `id-token: write`, so
  attestations are created with the same trusted-publishing identity.
- Building (`uv build`), the tag check, and testing the built wheel stay on uv.
- This supersedes only ADR 0003's choice of `uv publish` for the upload. The rest of
  ADR 0003 stands.

## Consequences

- Each release's wheel and sdist carry attestations that link them to this
  repository, the `publish.yml` workflow, and the release run.
- The PyPI trusted publisher settings do not change (same workflow and environment).
- The upload step runs a Docker-based action rather than uv; Dependabot keeps it
  updated with the other actions.

## Alternatives Considered

- Keep `uv publish` and skip attestations: no provenance on PyPI.
- Keep `uv publish` and generate attestations separately (for example with
  `actions/attest-build-provenance`): those are GitHub attestations, not the PEP 740
  attestations PyPI displays, and would need extra tooling to upload.
