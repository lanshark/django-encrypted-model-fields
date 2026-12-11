# Feature: Packaging and Tooling

## Purpose

Build, version, lint, and release django-encrypted-model-fields with current Python
tooling, so that contributors get the same checks locally that releases rely on, and
users get correct metadata on PyPI.

## Status

Packaging and Tooling (0.7.0): implemented and released on GitHub as `0.7.0` on
2026-12-10 (not published to PyPI). Release (0.8.x): proposed. See `docs/vision.md`,
Release Path.

State before 0.7.0: Poetry (`poetry-core`) build with `[tool.poetry]` metadata,
`poetry.lock`, the version duplicated in `pyproject.toml` and
`encrypted_model_fields/__init__.py`, flake8/pycodestyle configuration without
pre-commit, and a Travis configuration that no longer runs.

## Requirements

Packaging (0.7.0):

- `pyproject.toml` uses the standard `[project]` table and the `uv_build` build
  backend. No `[tool.poetry]` sections remain.
- `requires-python = ">=3.10"`; runtime dependencies `Django>=5.2,<7` and
  `cryptography>=42`.
- Classifiers list Django 5.2, 6.0, and 6.1 and Python 3.10 through 3.14, and drop all
  end-of-life versions.
- Development tools are declared in `[dependency-groups].dev`. `mock` and
  `django-coverage` are removed; `django_coverage` is removed from the test settings.
- `uv.lock` is committed; `poetry.lock` is removed.
- The version is declared only in `pyproject.toml`.
  `encrypted_model_fields.__version__` is read from installed metadata with
  `importlib.metadata`.
- The built wheel and sdist contain the `encrypted_model_fields` package, `LICENSE`,
  and `README.md`. Test modules are not shipped in the wheel:
  `encrypted_model_fields/tests.py` moves into the test app.

Tooling (0.7.0):

- `.pre-commit-config.yaml` runs: standard file checks (trailing whitespace, end of
  file, YAML and TOML syntax, merge conflict markers, large files);
  `ruff check --fix`; `ruff format`; `uv-lock`; and a local hook that runs
  `python manage.py makemigrations --check --dry-run`.
- ruff is configured in `pyproject.toml`: line length 120, double quotes, rule sets
  for pyflakes, pycodestyle, isort, pyupgrade, flake8-django, and flake8-bugbear.
- `.flake8` and the `[pycodestyle]` section of `tox.ini` are removed.
- The whole repository is formatted in one mechanical commit, which is listed in
  `.git-blame-ignore-revs`.
- The workflow's validation commands (`docs/ai/workflow.md`) are updated through
  `copier update` to `uv run python manage.py test` and
  `uv run pre-commit run --all-files`.

Release (0.8.x, not part of the current work):

- A GitHub Actions workflow runs when a GitHub release is published: it builds with
  `uv build`, tests the built package, and publishes with `uv publish` using PyPI
  trusted publishing, in a protected `pypi` environment.
- CI on GitHub Actions (tracked in `docs/architecture.md`). The defunct `.travis.yml`
  was removed in 0.7.0.

## Acceptance Criteria

- `uv build` succeeds and produces a wheel and sdist versioned from `pyproject.toml`.
- `python -c "import encrypted_model_fields; print(encrypted_model_fields.__version__)"`
  prints the `pyproject.toml` version in an environment where the package is
  installed.
- `uv sync` followed by `uv run python manage.py test` passes on Python 3.12 with
  Django 6.x.
- `uv run pre-commit run --all-files` passes on a clean checkout.
- No build or configuration file references Poetry (history in the CHANGELOG and
  ADRs may).

## Constraints

- Only maintainer-approved steps are implemented, one reviewable commit each
  (`docs/ai/workflow.md`).
- `copier update` requires a clean working tree, so earlier steps must be committed
  before the validation commands are updated.
- `tox.ini` is left as is (apart from removing `[pycodestyle]`) until the 0.8.x CI
  work.
- Manual PyPI and GitHub settings (trusted publisher, `pypi` environment) are done by
  the maintainer.

## Open Questions

- None at present.
