# ADR 0001: Use uv and the uv_build Backend

## Status

Accepted

## Date

2026-12-10

## Context

The package is built with Poetry (`poetry-core`) using `[tool.poetry]` metadata, and
the version is kept by hand in both `pyproject.toml` and
`encrypted_model_fields/__init__.py`, and the two copies have already drifted from the
CHANGELOG once. The project is moving toward a 1.0.0 release with CI and automated
PyPI publishing, which benefit from fast, reproducible environments and standard
metadata. The maintainer decided on 2026-12-10 to convert from Poetry to uv.

## Decision

Use uv for environments, locking, building, and publishing:

- Standard `[project]` metadata in `pyproject.toml`, built with the `uv_build`
  backend.
- Development tools in `[dependency-groups].dev`; `uv.lock` committed.
- The version is declared only in `pyproject.toml`; the package reads it with
  `importlib.metadata`.
- Releases are published with `uv publish` (by hand until the 0.8.x release
  workflow, then from GitHub Actions with PyPI trusted publishing).

## Consequences

- Metadata follows the Python packaging standards, so any standards-based tool can
  read it.
- One tool for environments, locking, building, and publishing, locally and in CI.
- `uv_build` supports pure-Python packages only, which fits this project; a compiled
  extension would require a different backend.
- Contributors need uv installed (pip can still install the built package).

## Alternatives Considered

- Keep Poetry: works, but the current setup duplicates the version and uses
  Poetry-specific metadata.
- uv with the hatchling backend: also standard, but adds a dependency where
  `uv_build` is sufficient.
