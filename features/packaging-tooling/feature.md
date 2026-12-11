# Feature: Packaging and Tooling

## Purpose

Build, version, lint, and release django-encrypted-model-fields with current Python
tooling, so that contributors get the same checks locally that releases rely on, and
users get correct metadata on PyPI.

## Status

Packaging and Tooling (0.7.0): implemented and released on GitHub as `0.7.0` on
2026-12-10 (not published to PyPI). Testing and CI (0.8.0): implemented and passing
on GitHub. Publishing (0.8.0): implemented, not yet run. Version 0.8.0 prepared on
2026-12-11. Criteria marked "(0.8.0)"
are not met yet. See `docs/vision.md`, Release Path.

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

Testing (0.8.0):

- Tests run with pytest, pytest-django, and pytest-cov, configured in
  `pyproject.toml` (`DJANGO_SETTINGS_MODULE = "testapp.settings"`). Existing
  `TestCase` tests run unchanged, and `python manage.py test` keeps working.
- Coverage is measured for the `encrypted_model_fields` package and configured in
  `pyproject.toml`; the broken `.coveragerc` is removed.
- The workflow's test command (`docs/ai/workflow.md`) becomes `uv run pytest`, set
  through `copier update`.
- `testapp/settings.py` selects the database from environment variables (SQLite by
  default; `DB_BACKEND=postgres` or `mysql` with `DB_HOST`, `DB_PORT`, `DB_NAME`,
  `DB_USER`, and `DB_PASSWORD`). Database drivers are in separate dependency groups:
  `postgres` (`psycopg[binary]>=3.1.8`) and `mysql` (`mysqlclient>=2.2.1`), the
  minimums Django 5.2 and 6.x support.

CI (0.8.0; see `docs/adr/0003-github-actions-ci-and-trusted-publishing.md`):

- `.github/workflows/ci.yml` runs on every push and pull request:
  - lint: `pre-commit run --all-files`;
  - SQLite tests: Django 5.2 on Python 3.10–3.14, Django 6.0 and 6.1 on Python
    3.12–3.14;
  - lowest versions: Python 3.10 with `uv` lowest-direct resolution;
  - PostgreSQL and MySQL tests on Python 3.10 / Django 5.2 (PostgreSQL 14, MySQL
    8.0) and Python 3.14 / Django 6.1 (PostgreSQL 18, MySQL 8.4), using service
    containers.
- Every third-party action is pinned to a full commit SHA. `.github/dependabot.yml`
  proposes updates for GitHub Actions and for `uv` dependencies.
- `tox.ini` is removed.

Publishing (0.8.0; see ADR 0003):

- `.github/workflows/publish.yml` runs when a GitHub release is published. It checks
  that the release tag equals the package version (`uv version --short`; tags have no
  `v` prefix), builds with `uv build`, installs the built wheel into a clean
  environment outside the checkout and runs the tests against it, then, in a
  separate job in the protected `pypi` environment, uploads with
  `uv publish --trusted-publishing always` (`id-token: write`, no stored token).
- The upload job waits for the maintainer's approval (environment protection rule).
- A manual run (`workflow_dispatch`) builds and tests only; it never uploads.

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
- `uv run pytest` passes and reports coverage for `encrypted_model_fields`;
  `uv run python manage.py test` also passes.
- The full test suite passes against PostgreSQL and MySQL locally in containers
  (PostgreSQL 14 and 17; MySQL 8.0 and 8.4). (0.8.0) It also passes in CI.
- `actionlint` reports no problems in `.github/workflows/`, and every `uses:`
  reference is pinned to a 40-character commit SHA.
- (0.8.0) All CI jobs pass on the pull request that introduces them.
- The publish workflow's build-and-test job passes when run locally step by step
  (tests import the package from the installed wheel), and a mismatched tag fails the
  version check. (0.8.0) The upload job is verified on the first real release.

## Constraints

- Only maintainer-approved steps are implemented, one reviewable commit each
  (`docs/ai/workflow.md`).
- `copier update` requires a clean working tree, so earlier steps must be committed
  before the validation commands are updated.
- `tox.ini` is removed in 0.8.0 (decided 2026-12-10); CI selects versions with uv.
- Manual PyPI and GitHub settings are done by the maintainer, once, before the first
  release (see README, Releasing): a PyPI trusted publisher for owner `lanshark`,
  repository `django-encrypted-model-fields`, workflow `publish.yml`, environment
  `pypi`; and a GitHub environment `pypi` with the maintainer as required reviewer.

## Open Questions

- None at present.
