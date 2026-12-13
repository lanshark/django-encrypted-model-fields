# Feature: Packaging and Tooling

## Purpose

Build, version, lint, and release django-encrypted-model-fields with current Python
tooling, so that contributors get the same checks locally that releases rely on, and
users get correct metadata on PyPI.

## Status

Packaging and Tooling (0.7.0): implemented and released on GitHub as `0.7.0` on
2026-12-10 (not published to PyPI). Testing and CI (0.8.0): implemented and passing
on GitHub. Publishing (0.8.0): implemented; 0.8.0 was published to PyPI on
2026-12-11. Repository and release tooling (1.0.0): issues #4,
#5, and #6 implemented. 1.0.0 was published to GitHub and PyPI on 2026-12-11 with
attestations. All criteria marked "(1.0.0)" are met, and GitHub's community profile
is at 100% since the maintainer set the repository description (2026-12-11). The
profile API's `issue_template` check stays empty, because it ignores YAML issue
forms, but it does not affect the score; the Community standards page counts the
forms. Type hints (1.1.0): implemented 2026-12-12; criteria marked "(1.1.0)" are
met. 1.1.0 was published to GitHub and PyPI on 2026-12-12 with attestations. Python
support (1.2.0): Python 3.10 dropped and Python 3.15 added, implemented 2026-12-12.
1.2.0 was published to GitHub and PyPI on 2026-12-12 with attestations. See
`docs/vision.md`, Release Path.

State before 0.7.0: Poetry (`poetry-core`) build with `[tool.poetry]` metadata,
`poetry.lock`, the version duplicated in `pyproject.toml` and
`encrypted_model_fields/__init__.py`, flake8/pycodestyle configuration without
pre-commit, and a Travis configuration that no longer runs.

## Requirements

Packaging (0.7.0):

- `pyproject.toml` uses the standard `[project]` table and the `uv_build` build
  backend. No `[tool.poetry]` sections remain.
- `requires-python = ">=3.11"` (3.10 dropped after its October 2026 end of life);
  runtime dependencies `Django>=5.2,<7` and `cryptography>=42`.
- Classifiers list Django 5.2, 6.0, and 6.1 and Python 3.11 through 3.15, and drop all
  end-of-life versions.
- Only Python releases that upstream still supports are supported. A new release is
  added once a supported Django release lists it (Python 3.15 with Django 6.1). A
  version is dropped (in `requires-python`, classifiers, CI, and docs) once it reaches
  end of life, and the drop is listed in `CHANGELOG.md`.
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
  - SQLite tests: Django 5.2 on Python 3.11–3.14, Django 6.0 on Python 3.12–3.14,
    and Django 6.1 on Python 3.12–3.15 (each Django release's own Python list);
  - lowest versions: Python 3.11 with `uv` lowest-direct resolution;
  - PostgreSQL and MySQL tests on Python 3.11 / Django 5.2 (PostgreSQL 14, MySQL
    8.0) and Python 3.15 / Django 6.1 (PostgreSQL 18, MySQL 8.4), using service
    containers.
- Every third-party action is pinned to a full commit SHA. `.github/dependabot.yml`
  proposes updates for GitHub Actions and for `uv` dependencies.
- `tox.ini` is removed.

Publishing (0.8.0; see ADR 0003):

- `.github/workflows/publish.yml` runs when a GitHub release is published. It checks
  that the release tag equals the package version (`uv version --short`; tags have no
  `v` prefix), builds with `uv build`, installs the built wheel into a clean
  environment outside the checkout and runs the tests against it, then, in a
  separate job in the protected `pypi` environment, uploads with trusted publishing
  (`id-token: write`, no stored token). The upload used `uv publish` for 0.8.0 and
  uses `pypa/gh-action-pypi-publish` from 1.0.0 (see below).
- The upload job waits for the maintainer's approval (environment protection rule).
- A manual run (`workflow_dispatch`) builds and tests only; it never uploads.

Repository and release tooling (1.0.0; issues #4–#6):

- The publish workflow's upload step uses `pypa/gh-action-pypi-publish` (v1.14.3,
  pinned to a commit SHA), in the `pypi` environment with `id-token: write`; it
  checks the distribution metadata and uploads PEP 740 attestations (on by default)
  with each release (ADR 0004). Building, the tag check, and the wheel test stay on
  uv.
- `.github/workflows/pre-commit-autoupdate.yml`, modeled on `lanshark/django-copier`:
  weekly (Mondays 06:00 UTC) and on demand, runs `pre-commit autoupdate` and, if
  `.pre-commit-config.yaml` changed, opens or updates a pull request on a fixed branch
  with `peter-evans/create-pull-request`, using the `AUTOUPDATE_PAT` secret
  (repository-scoped token with Contents and Pull requests read/write, created by the
  maintainer). It runs only in `lanshark`'s repository, not in forks. Actions are pinned
  to commit SHAs; GitHub Actions versions are left to Dependabot. It runs the project's
  locked pre-commit (`uv sync --locked`), and only `.pre-commit-config.yaml` is
  committed. The branch is deleted when there is nothing to update.
- `CONTRIBUTING.md`, `SECURITY.md`, and `.github/ISSUE_TEMPLATE/` (bug report,
  feature request, documentation, question, and `config.yml`), and a pull request
  template, adapted from `lanshark/django-copier` to this package (uv, pytest, the
  `DB_BACKEND` test databases, pre-commit, the document-first workflow).
  `SECURITY.md` asks for private reports through GitHub's private vulnerability
  reporting (no email address) and states that only the latest release gets fixes.
  Issue templates apply only labels that exist in the repository; `config.yml` links
  to the private report form, GitHub Discussions (Q&A and Ideas), the README, and
  the CHANGELOG. `CONTRIBUTING.md` sends questions and early ideas to Discussions.
- `LICENSE` keeps the MIT text and both copyright notices (2015 FounderTherapy;
  LANshark Consulting Group, LLC, years extended to 2017-2026).
- `CODE_OF_CONDUCT.md` is the Contributor Covenant 2.1, with the maintainer's email
  address as the enforcement contact.

Type hints (1.1.0; see `docs/adr/0006-ship-type-hints.md`):

- The package ships `encrypted_model_fields/py.typed` (PEP 561) and the
  `Typing :: Typed` classifier; the wheel contains `py.typed`.
- Every function and method in `encrypted_model_fields` is annotated, and
  `mypy` with the `django-stubs` plugin passes in strict mode on the package. Tests
  are not type checked, except `testapp/typing_checks.py`.
- `mypy` and `django-stubs` are in the `dev` dependency group only, and
  mypy is configured in `pyproject.toml`. A local pre-commit hook runs
  `uv run mypy`, so the CI lint job runs it too.
- `testapp/typing_checks.py` is checked by mypy and uses `assert_type()` to
  pin what users see: field attributes load as their Python types (`str`, `bytes` for
  `EncryptedBinaryField`, and so on), and the public functions' signatures.
- Mixins that are used only with Django classes (`EncryptedMixin`,
  `MaskedFieldsAdminMixin`) get those classes as bases for type checkers only
  (`if TYPE_CHECKING:`), and the field classes are generic over django-stubs'
  `_ST`/`_GT` for type checkers only (their Django bases are aliases that are the
  plain classes at runtime); the runtime class bases are unchanged. The field classes
  and `EncryptedSearchIndex` can be subscripted at runtime (`X[...]` is `X`).
- The package's modules use `from __future__ import annotations`, so annotations
  are not evaluated at runtime (Django's `Lookup` is not subscriptable before
  Python 3.14 evaluates annotations lazily).
- mypy checks for Python 3.11, the oldest supported version (django-stubs 6.1 also
  needs 3.11+).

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
  (PostgreSQL 14 and 17; MySQL 8.0 and 8.4) and in CI.
- `actionlint` reports no problems in `.github/workflows/`, and every `uses:`
  reference is pinned to a 40-character commit SHA.
- All CI jobs pass on the pull request that introduces them.
- The publish workflow's build-and-test job passes when run locally step by step
  (tests import the package from the installed wheel), and a mismatched tag fails the
  version check. The upload job published 0.8.0 to PyPI on 2026-12-11, after the
  maintainer approved the `pypi` environment.
- (1.0.0) The first release after the switch shows attestations for its wheel and
  sdist on PyPI (the PyPI JSON API reports provenance for both files). Met by 1.0.0
  on 2026-12-11: PyPI's integrity API returns one attestation for each file, from
  `publish.yml` in the `pypi` environment.
- (1.0.0) A manual run of the pre-commit autoupdate workflow either reports no
  changes or opens a pull request whose CI runs without a manual trigger.
- (1.0.0) GitHub's community profile for the repository lists the license,
  contributing guide, code of conduct, security policy, and pull request template,
  and the "New issue" page shows the four issue forms (the forms were confirmed by
  the maintainer on 2026-12-11; the profile is checked after the code of conduct is
  merged). Met: on 2026-12-11 the Community standards page ticks README, code of
  conduct, contributing guide, license, security policy, issue templates, and pull
  request template.

- (1.1.0) `uv run mypy` passes in strict mode, including the `assert_type()` checks;
  the pre-commit hook and the CI lint job run it; the built wheel contains
  `py.typed` and its metadata has `Typing :: Typed`.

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
