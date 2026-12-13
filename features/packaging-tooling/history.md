# Feature History: Packaging and Tooling

This append-only record preserves prompts, implementation summaries, and verification
results. Current normative behavior remains in `feature.md`.

## Prompt and Implementation History

### 2026-12-10 - Plan: uv, pre-commit, and release publishing

Prompt:

> Start work on the Tier 1 fixes now. Add pre-commit checks to this task list, and
> also convert from Poetry to uv. The target is a 1.0.0 version eventually.
> Eventually, also add a publish-to-PyPI workflow for new releases.
> (Plan approved step by step on 2026-12-10.)

Intent:

- Replace Poetry with uv and `uv_build`, single-source the version, and update
  supported Python and Django versions (0.7.0).
- Add pre-commit with ruff and apply formatting in one mechanical commit (0.7.0).
- Add a publish-to-PyPI workflow with trusted publishing (0.8.x).

Affected documents:

- `features/packaging-tooling/feature.md`
- `features/packaging-tooling/SKILL.md`
- `docs/adr/0001-use-uv-and-uv-build.md`
- `docs/adr/0002-use-ruff-and-pre-commit.md`
- `docs/vision.md` (Release Path), `docs/architecture.md` (Decided Changes)

Implementation summary:

- Step 0 (documentation only): created this feature folder, wrote requirements and
  acceptance criteria, and recorded the project-wide ADRs. Code steps 2–4 follow,
  each as its own commit after maintainer review.

Verification:

- Documentation only; no code changed.

### 2026-12-10 - Step 2: convert from Poetry to uv

Prompt:

> Commit, start step 2.

Intent:

- Rewrite `pyproject.toml` with `[project]` metadata and the `uv_build` backend;
  update dependency bounds and classifiers; move development tools to
  `[dependency-groups]`.
- Replace `poetry.lock` with `uv.lock`; read `__version__` from installed metadata.
- Remove `mock` and `django-coverage`; keep the package's own tests out of the
  wheel by moving them into the test app.
- Narrow the acceptance criterion "No file in the repository references Poetry" to
  build and configuration files: the CHANGELOG and ADRs legitimately mention Poetry
  as history.

Affected documents:

- `features/packaging-tooling/feature.md`
- `features/packaging-tooling/history.md`
- `docs/architecture.md` (Repository Layout, Conventions, Decided Changes)

Implementation summary:

- `pyproject.toml`: `[project]` metadata with PEP 639 `license = "MIT"` and
  `license-files`; `requires-python = ">=3.10"`; `Django>=5.2,<7`,
  `cryptography>=42`; classifiers for Python 3.10–3.14 and Django 5.2, 6.0, 6.1.
  Dropped the License classifier (replaced by the license expression) and the
  redundant POSIX/Unix classifiers. `[project.urls]` adds a Changelog link.
  `[dependency-groups].dev` holds `flake8` until ruff replaces it in step 3.
  Build backend `uv_build>=0.13.6,<0.14` with a flat layout (`module-root = ""`) and
  `CHANGELOG.md` included in the sdist.
- `poetry.lock` removed; `uv.lock` added. `.venv` added to `.gitignore`.
- `encrypted_model_fields/__init__.py` reads `__version__` with
  `importlib.metadata`, falling back to `"0.0.0"` when the package is not installed.
- `testapp/tests.py` uses `unittest.mock`; `django_coverage` removed from
  `testapp/settings.py`.
- `encrypted_model_fields/tests.py` moved to `testapp/test_key_settings.py`
  (absolute import), so it is no longer shipped.

Verification:

- `uv sync` + `uv run python manage.py test`: 13 tests pass on CPython 3.15.1 (the
  interpreter uv selected) with Django 6.1.4.
- `uv run --isolated --python 3.10 --resolution lowest-direct python manage.py test`:
  13 tests pass on Python 3.10.22 with Django 5.2 and cryptography 42.0.0, the lowest
  versions the bounds allow.
- `__version__` prints `0.6.5` from installed metadata.
- `uv build`: wheel contains only the `encrypted_model_fields` package and
  `LICENSE`; sdist adds `README.md`, `CHANGELOG.md`, and `pyproject.toml.orig`
  (uv_build keeps the original next to its normalized `pyproject.toml`). Metadata
  shows `License-Expression: MIT`, the dependency bounds, and the project URLs.
- `makemigrations --check`: no changes. flake8: only the existing F401 in
  `testapp/admin.py`.
- No build or configuration file references Poetry.

### 2026-12-10 - Step 3: add pre-commit and ruff configuration

Prompt:

> Commit, start step 3.

Intent:

- Add ruff configuration and the `.pre-commit-config.yaml` described in
  `feature.md`, without reformatting any existing file (that is step 4).
- Replace `flake8` with `ruff` and `pre-commit` in the dev dependency group.
- Remove `.flake8` and the `[pycodestyle]` section of `tox.ini`.

Affected documents:

- `features/packaging-tooling/history.md`

Implementation summary:

- `pyproject.toml`: dev group is now `pre-commit>=4` and `ruff>=0.17` (flake8
  removed). Added `[tool.ruff]` (line length 120, target py310, migrations excluded
  as flake8 did), `[tool.ruff.lint]` selecting E, W, F, I, UP, DJ, B, isort
  first-party packages, and double-quote formatting. `uv.lock` updated.
- `.pre-commit-config.yaml`: pre-commit-hooks v6.0.0 (trailing-whitespace,
  end-of-file-fixer, check-yaml, check-toml, check-merge-conflict,
  check-added-large-files), ruff-pre-commit v0.17.7 (`ruff-check --fix`,
  `ruff-format`), uv-pre-commit 0.13.14 (`uv-lock`), and a local
  `makemigrations --check --dry-run` hook that runs when models or migrations
  change. Revisions pinned with `pre-commit autoupdate`.
- Removed `.flake8` and the `[pycodestyle]` section of `tox.ini`.
- The git hook is not installed yet (`pre-commit install`), so commits before the
  step 4 formatting pass are not blocked.

Verification:

- Non-modifying hooks pass on all files: check-yaml, check-toml,
  check-merge-conflict, check-added-large-files, uv-lock, makemigrations-check.
- Preview for step 4: `ruff format` would reformat 7 Python files; `ruff check`
  reports 19 findings, 14 auto-fixable (UP008, UP025, I001, F401, UP004) and 5 that
  need hand fixes: B904 in `fields.py` (`raise ... from`), DJ008 on
  `testapp.models.TestModel` (no `__str__`), and B018 ×2 and B017 in
  `testapp/tests.py` (`test_integer_field_validators`). No trailing whitespace or
  missing final newlines in tracked files.
- ruff 0.17 also formats Python code blocks in Markdown files; none currently need
  changes.

### 2026-12-10 - Step 4: apply formatting and lint fixes

Prompt:

> Commit, start step 4.

Intent:

- Apply `pre-commit run --all-files` (ruff format, ruff autofixes, file checks) as
  one mechanical commit, listed in `.git-blame-ignore-revs`.
- Fix the five findings ruff cannot fix automatically in a separate, reviewable
  commit.
- Then update the workflow's validation commands with `copier update`.

Affected documents:

- `features/packaging-tooling/history.md`
- `docs/ai/workflow.md` (Validation, via `copier update`)

Implementation summary:

- Mechanical commit (`pre-commit run --all-files`): ruff formatted 8 Python files
  (double quotes, wrapping, blank lines) and applied 14 autofixes (import sorting,
  `super()` without arguments, `u""` prefixes and `object` base removed, unused
  `django.contrib.admin` import removed from `testapp/admin.py`);
  end-of-file-fixer removed a trailing blank line from `LICENSE`.
- Hand-fix commit:
  - `fields.py`: `get_crypter` chains the original error
    (`raise ImproperlyConfigured(...) from e`, B904).
  - `testapp/models.py`: `TestModel.__str__` (DJ008).
  - `testapp/tests.py` (`test_integer_field_validators`): the "safe to call"
    access now asserts the result is a list, and the failing access expects
    `KeyError` (the error the mocked range lookup raises) instead of any
    `Exception` (B018 ×2, B017).
- Mechanical commit `d01f76e` is listed in `.git-blame-ignore-revs`.
- `copier update --vcs-ref=:current:` (template kept at 2026.12.10.1) changed only
  `test_cmd` and `lint_cmd` in `.copier-answers.agents.yml` and the Validation
  section of `docs/ai/workflow.md`. `docs/architecture.md` Lint convention and
  layout updated to match.

Verification:

- After the mechanical changes alone: 13 tests pass.
- After the hand fixes: 13 tests pass on Python 3.15 / Django 6.1.4 and on
  Python 3.10 / Django 5.2 / cryptography 42.0.0 (lowest-direct); every
  pre-commit hook passes on all files.

### 2026-12-10 - Step 9: remove dead code, correct the README

Prompt:

> Commit, start step 9.

Intent:

- Remove `calc_encrypted_length`, `EncryptedNumberMixin.max_length`, the empty
  `encrypted_model_fields/settings.py`, the root `wsgi.py` (and the
  `WSGI_APPLICATION` setting that pointed at a module that does not exist), and
  `.travis.yml`.
- README: correct the `max_length` claim, remove the dead Travis badge, fix the
  install snippet, and replace the Development section (pyenv, a missing
  `requirements/dev.txt`, end-of-life Pythons) with the uv and pre-commit workflow.

Affected documents:

- `README.md`
- `docs/architecture.md` (Repository Layout, Conventions, Decided Changes)
- `features/packaging-tooling/feature.md` (CI: `.travis.yml` removed ahead of 0.8.x)

Implementation summary:

- `.travis.yml` removed (travis-ci.org no longer runs builds); CI comes with the
  0.8.x GitHub Actions work. Full details of this step are in
  `features/encrypted-fields/history.md`.

Verification:

- See `features/encrypted-fields/history.md` (step 9).

### 2026-12-10 - Prepare the 0.7.0 release

Prompt:

> Commit, prep 0.7.0.

Intent:

- Set the version to 0.7.0 in `pyproject.toml` (the only place it is declared) and
  refresh `uv.lock`.
- Write the 0.7.0 CHANGELOG entry from the behavior notes recorded in steps 1–9,
  with breaking changes first.
- Do not tag, release, or publish; those need separate approval.

Affected documents:

- `CHANGELOG.md`
- `features/packaging-tooling/history.md`

Implementation summary:

- `pyproject.toml`: `version = "0.7.0"`; `uv.lock` updated (project v0.6.5 -> v0.7.0).
- `CHANGELOG.md`: 0.7.0 entry grouped as breaking changes, fixes, new, and packaging
  and development, compiled from the behavior notes in steps 1–9 of both features.

Verification:

- `encrypted_model_fields.__version__` reports `0.7.0`.
- `uv build` produces `django_encrypted_model_fields-0.7.0` wheel and sdist with
  `Version: 0.7.0`.
- `uv run pre-commit run --all-files` and the 44 tests pass.
- Not done (needs separate approval): merging, tagging, GitHub release, PyPI
  upload.

### 2026-12-10 - Record that 0.7.0 is not published to PyPI

Prompt:

> I do not intend to release 0.7.0 to PyPI. Yes, update docs.

Intent:

- 0.7.0 was released as GitHub tag and release `0.7.0` (merge commit `0056d5d`) and
  will not be uploaded to PyPI. Update the documents that said it would be published
  by hand with `uv publish`, and mark the 0.7.0 packaging requirements as done.
- The 0.8.x publish workflow is unchanged.

Affected documents:

- `docs/vision.md` (Release Path)
- `docs/architecture.md` (Decided Changes)
- `features/packaging-tooling/feature.md` (Status)

Implementation summary:

- `docs/vision.md`: the 0.7.0 Release Path item now says it was released on GitHub
  only, not PyPI.
- `docs/architecture.md`: the Release publishing item no longer says releases are
  published by hand until 0.8.x.
- `features/packaging-tooling/feature.md`: Status marks the 0.7.0 packaging and
  tooling requirements implemented and released (GitHub only); 0.8.x release
  requirements remain proposed.
- `docs/adr/0001-use-uv-and-uv-build.md` is accepted and is not rewritten; its
  "published by hand until 0.8.x" wording is superseded by this decision.

Verification:

- Documentation only; `uv run pre-commit run --all-files` passes.

### 2026-12-10 - Plan 0.8.x: pytest, CI, and PyPI publishing

Prompt:

> Continue with the next step. (0.8.x choices: drop tox; PostgreSQL and MySQL on the
> oldest and newest Python × Django combinations; include fixed integer ranges;
> publish to PyPI from a GitHub release behind an approval gate. Plan approved step
> by step on 2026-12-10.)

Intent:

- Move the test runner to pytest with pytest-django and pytest-cov; fix coverage
  configuration.
- Let the test app run against PostgreSQL and MySQL; add CI on GitHub Actions with a
  SQLite matrix, a lowest-versions job, and PostgreSQL/MySQL on the oldest and newest
  combinations; remove tox.
- Add a publish workflow: build, test the built wheel, wait for approval in the `pypi`
  environment, upload with trusted publishing.
- Prepare release 0.8.0.

Affected documents:

- `features/packaging-tooling/feature.md`
- `docs/adr/0003-github-actions-ci-and-trusted-publishing.md`
- `docs/vision.md` (Release Path), `docs/architecture.md` (Decided Changes)

Implementation summary:

- Step 0 (documentation only): 0.8.x requirements and acceptance criteria, ADR 0003,
  and Release Path / Decided Changes updates. Code steps 1–6 follow, each as its own
  commit after maintainer review.
- Rewrapped overlong bullets in `docs/architecture.md` (wording unchanged).

Verification:

- Documentation only; no code changed.

### 2026-12-10 - 0.8.x step 1: pytest

Prompt:

> Commit, start step 1.

Intent:

- Add pytest, pytest-django, and pytest-cov to the dev group and configure them in
  `pyproject.toml`; existing tests run unchanged and `manage.py test` keeps working.
- Move coverage configuration into `pyproject.toml` and remove the broken
  `.coveragerc`.
- After the step is committed, set the workflow's test command to `uv run pytest`
  with `copier update` (needs a clean tree).

Affected documents:

- `features/packaging-tooling/feature.md`
- `docs/architecture.md` (Conventions)
- `docs/ai/workflow.md` (Validation, via `copier update`)

Implementation summary:

- `pyproject.toml`: dev group adds `pytest>=8`, `pytest-cov>=6`, `pytest-django>=4.9`.
  `[tool.pytest.ini_options]` sets `DJANGO_SETTINGS_MODULE = "testapp.settings"`,
  collects `tests.py` and `test_*.py`, and runs with
  `--cov --cov-report=term-missing`. `[tool.coverage.run]` measures
  `encrypted_model_fields` with branch coverage; empty files are skipped in reports.
- Removed `.coveragerc` (it pointed at `encrypted_fields/*` and a plugin that is no
  longer installed). `uv.lock` updated.
- `docs/architecture.md` Tests convention and the pytest acceptance criterion in
  `feature.md` updated.
- Committed as `0357cb0`; `copier update` set `test_cmd = "uv run pytest"` in
  `869d1e6`.

Verification:

- `uv run pytest`: 44 passed (plus 7 subtests) on Python 3.15 / Django 6.1.4; coverage
  93% overall, `fields.py` 96%. `generate_encryption_key.py` shows 0% because its
  test runs it in a subprocess, which coverage does not follow.
- `uv run python manage.py test`: 44 tests pass.
- Lowest-direct on Python 3.10 (pytest 8.0.0, pytest-django 4.9.0, pytest-cov 6.0.0,
  Django 5.2): 44 passed.
- `uv run pre-commit run --all-files` (after `git add -A`): all hooks pass.

### 2026-12-10 - 0.8.x step 2: PostgreSQL and MySQL in the test app

Prompt:

> Commit, start step 2.

Intent:

- `testapp/settings.py` selects the database from environment variables, SQLite by
  default.
- Add `postgres` (psycopg 3) and `mysql` (mysqlclient) dependency groups.
- Run the full suite against real PostgreSQL and MySQL in local containers.

Affected documents:

- `features/packaging-tooling/feature.md`
- `docs/architecture.md` (Conventions), `README.md` (Development)

Implementation summary:

- `testapp/settings.py`: `DB_BACKEND` (`sqlite` default, `postgres`, `mysql`) and
  `DB_HOST`/`DB_PORT`/`DB_NAME`/`DB_USER`/`DB_PASSWORD` select the database; MySQL
  uses `utf8mb4` for the connection and test database. An unknown backend raises.
- `pyproject.toml`: `postgres = ["psycopg[binary]>=3.1.8"]` and
  `mysql = ["mysqlclient>=2.2.1"]` dependency groups; `uv.lock` updated.
- README Development section and `docs/architecture.md` Tests convention describe
  `uv run pytest` and running on PostgreSQL/MySQL.

Verification:

- SQLite: `uv run pytest` 44 passed.
- MySQL 8.4 (container), Python 3.14 / Django 6.1 in a `python:3.14` container
  (mysqlclient 2.3.2 built there; this machine has no MySQL client headers):
  44 passed.
- PostgreSQL 17 (container), psycopg 3: **3 failed, 41 passed** on both Python 3.15 /
  Django 6.1.4 and the lowest-direct Python 3.10 / Django 5.2 set
  (`test_value`, `test_raw_value`, `test_rotating_keys`). Saving any encrypted
  integer field raises `KeyError: 'TextField'`: `IntegerField.get_db_prep_value`
  calls `connection.ops.adapt_integerfield_value(value, self.get_internal_type())`,
  and the PostgreSQL backend's psycopg 3 adapter map has no `"TextField"` entry.
  Other backends return the value unchanged, so SQLite and MySQL pass. This is a
  pre-existing bug in `encrypted_model_fields/fields.py`, not caused by this step.
- A prototype fix (`get_db_prep_save` calls `self.get_prep_value(value)` instead of
  `super().get_db_prep_save(...)`) passed 44/44 on PostgreSQL at both version sets
  and on SQLite; it was reverted and is proposed as its own step (encrypted-fields).
- The "full suite passes against PostgreSQL" acceptance criterion is not met until
  that fix lands.
- `uv run pre-commit run --all-files` (after `git add -A`): all hooks pass.

### 2026-12-10 - 0.8.x step 3: CI workflow

Prompt:

> Commit, start step 3.

Intent:

- Add `.github/workflows/ci.yml`: pre-commit lint; SQLite tests on every supported
  Python × Django combination; a lowest-versions job; PostgreSQL and MySQL on the
  oldest and newest combinations. Pin actions to commit SHAs.
- Add `.github/dependabot.yml` for GitHub Actions and uv dependencies.
- Remove `tox.ini`.

Affected documents:

- `features/packaging-tooling/feature.md`
- `docs/architecture.md`, `README.md`

Implementation summary:

- `.github/workflows/ci.yml` (push to `main`, pull requests, manual runs;
  `contents: read`; stale runs cancelled):
  - `lint`: `uv sync --locked`, then `pre-commit run --all-files`.
  - `sqlite`: Python 3.10–3.14 × Django 5.2/6.0/6.1, excluding Django 6.x on 3.10 and
    3.11 (11 jobs). Each job runs `uv sync --locked`, installs the matrix Django with
    `uv pip install "Django==X.Y.*"`, then `uv run --no-sync pytest`.
  - `lowest`: Python 3.10, `uv run --isolated --resolution lowest-direct pytest`.
  - `postgres`: PostgreSQL 14 (Python 3.10 / Django 5.2) and 18 (Python 3.14 /
    Django 6.1) as service containers.
  - `mysql`: MySQL 8.0 (Python 3.10 / Django 5.2) and 8.4 (Python 3.14 / Django 6.1);
    installs `libmysqlclient-dev` and `pkg-config` to build mysqlclient (changed in
    the follow-up below).
  - `actions/checkout` v7.0.1 and `astral-sh/setup-uv` v10.4.2 pinned to commit SHAs;
    checkout does not persist credentials.
- `.github/dependabot.yml`: weekly, grouped updates for `github-actions` and `uv`.
- Removed `tox.ini`.
- Docs: `docs/architecture.md` layout and Tests convention, `SKILL.md` file list,
  `feature.md` status, CI database versions, and acceptance criteria.

Verification:

- `actionlint`: no problems. Every `uses:` is pinned to a 40-character SHA.
- Simulated jobs locally with the workflow's commands: SQLite on Python 3.12 /
  Django 6.0.11 (44 passed); PostgreSQL 14 on Python 3.10 / Django 5.2.20 (44
  passed); MySQL 8.0 on Python 3.10 / Django 5.2.20 in a container (44 passed).
  Earlier in step 2 and the fix: PostgreSQL 17 and MySQL 8.4 on the newest versions.
- Not yet run on GitHub; the "All CI jobs pass" criterion is checked when the branch
  is pushed.
- `uv run pre-commit run --all-files` (after `git add -A`): all hooks pass.

### 2026-12-10 - 0.8.x step 3 follow-up: MySQL CI jobs

Prompt:

> The 2 mysql tests failed.

Intent:

- Both MySQL jobs in the first CI run on PR #3 (run 48714867918) failed before the
  tests, in the `apt-get install libmysqlclient-dev pkg-config` step. The other 15
  jobs passed.
- Cause: `ubuntu-latest` is the Ubuntu 26.04 image, which already has
  `libmysqlclient-dev` and `mysql-server` installed. The install upgraded the headers
  to a newer patch release, which also upgraded `mysql-server`; its postinst script
  failed on the runner (`dpkg` exit status 1, apt exit code 100).

Affected documents:

- `features/packaging-tooling/history.md` only (no requirement changes).

Implementation summary:

- `.github/workflows/ci.yml`: the MySQL job no longer installs packages. It runs
  `pkg-config --modversion mysqlclient`, so the job fails clearly if a future runner
  image drops the headers, then builds mysqlclient as before.

Verification:

- `actionlint`: no problems.
- Can't reproduce the runner image locally; verified by the next CI run on PR #3.

### 2026-12-10 - 0.8.x step 5: publish workflow

Prompt:

> Commit, start step 5.

Intent:

- Add `.github/workflows/publish.yml`, triggered when a GitHub release is published:
  build with `uv build`, check that the release tag matches the package version,
  install the built wheel into a clean environment and run the tests against it,
  then upload with `uv publish` using PyPI trusted publishing from a job in the
  protected `pypi` environment.
- Document the one-time PyPI and GitHub setup the maintainer must do.

Affected documents:

- `features/packaging-tooling/feature.md`
- `docs/architecture.md`, `README.md`

Implementation summary:

- `.github/workflows/publish.yml`, on `release: published` and `workflow_dispatch`,
  `contents: read`:
  - `build`: checks the release tag against `uv version --short` (release runs only;
    the tag is passed through an environment variable, not interpolated into the
    script); `uv build`; installs the wheel with
    `uv run --isolated --no-project --with <wheel> --with pytest --with pytest-django`
    in `$RUNNER_TEMP/wheel-test` (a copy of `testapp` only), asserts the package is
    imported from `site-packages`, and runs the tests; uploads `dist/` as an artifact.
  - `publish`: release runs only; `needs: build`; environment `pypi`;
    `id-token: write`; downloads `dist/` and runs
    `uv publish --trusted-publishing always`.
  - `actions/upload-artifact` v7.0.2 and `actions/download-artifact` v8.0.2 pinned to
    SHAs, like the others.
- README "Releasing" section with the release steps and the one-time PyPI and GitHub
  setup; `feature.md` publishing requirements, criteria, constraints, and status;
  `docs/architecture.md` layout and Decided Changes.

Verification:

- `actionlint`: no problems; every `uses:` pinned to a SHA.
- Tag check run locally: tag `0.7.0` passes against version 0.7.0; tag `0.8.0` fails
  with the error message.
- Build job simulated locally under bash with the workflow's own script: `uv build`
  produced the wheel and sdist; the package was imported from the uv cache's
  `site-packages`, and 48 tests passed against the wheel. (Two fixes found this way:
  a shell function instead of a word-split variable, and `-o pythonpath=.` so
  pytest-django finds `testapp` without `manage.py`.)
- Not run on GitHub: `workflow_dispatch` only works once the workflow is on the
  default branch, and the upload job needs a real release and the maintainer's PyPI
  and GitHub setup.
- `uv run pre-commit run --all-files` (after `git add -A`): all hooks pass.

### 2026-12-11 - 0.8.x step 6: prepare release 0.8.0

Prompt:

> Commit, start step 6.

Intent:

- Set the version to 0.8.0, turn the CHANGELOG "Unreleased" entry into the 0.8.0
  entry, and update the status in the vision and feature documents.

Affected documents:

- `CHANGELOG.md`, `docs/vision.md`, `features/packaging-tooling/feature.md`,
  `features/encrypted-fields/feature.md`

Implementation summary:

- `uv version 0.8.0`: `pyproject.toml` and `uv.lock` set to 0.8.0.
- `CHANGELOG.md`: "Unreleased (0.8.0)" became "0.8.0 - CI on SQLite, PostgreSQL, and
  MySQL; PyPI publishing", with an "Upgrading from PyPI" note (PyPI's latest release
  is 0.6.5, so PyPI users get 0.7.0's breaking changes with 0.8.0) and a "Packaging
  and development" section.
- Status lines in `docs/vision.md` and both features' `feature.md`.

Verification:

- `encrypted_model_fields.__version__` is 0.8.0 after `uv sync`.
- `uv run pytest`: 48 passed.
- `uv build`: `django_encrypted_model_fields-0.8.0` wheel and sdist; the wheel has the
  management command and the license, the sdist has `CHANGELOG.md`.
- `uv run pre-commit run --all-files` (after `git add -A`): all hooks pass.

### 2026-12-11 - Plan 1.0.0 repository and release tooling (issues #4, #5, #6)

Prompt:

> I added some issues to the repo. Incorporate them into the 1.0.0 plan.

Issues (all opened by the maintainer):

- #4 Add attestations to publish.
- #5 Add pre-commit autoupdate, modeled on the workflow in `lanshark/django-copier`.
- #6 Add LICENSE, issue templates, CONTRIBUTING.md, SECURITY.md, based on the ones in
  `lanshark/django-copier`.

Decisions (maintainer, 2026-12-11):

- #5: update pre-commit hooks only (Dependabot keeps updating GitHub Actions), and
  open the PR with a personal access token (`AUTOUPDATE_PAT`) so CI runs on it.
- #4: switch the upload step to `pypa/gh-action-pypi-publish`, which creates PEP 740
  attestations with trusted publishing; build and test stay on uv. Recorded in ADR
  0004.
- #6: keep the existing MIT LICENSE with both copyright holders and extend LANshark's
  years to 2026; add issue templates, CONTRIBUTING.md, and SECURITY.md adapted from
  django-copier.

Affected documents:

- `docs/vision.md` (Release Path), `docs/architecture.md` (Decided Changes)
- `features/packaging-tooling/feature.md`
- `docs/adr/0004-pypi-attestations-with-pypa-publish-action.md` (new),
  `docs/adr/0003-github-actions-ci-and-trusted-publishing.md` (Status only)

Implementation summary:

- Documentation only (plan); no code or workflow changes.
- `docs/vision.md`: 1.0.0 Release Path lists the tooling items with issue numbers;
  0.8.x notes that 0.8.0 was released on GitHub and PyPI.
- `docs/architecture.md`: Decided Changes for attestations, pre-commit autoupdate,
  and contributor documents.
- `features/packaging-tooling/feature.md`: "Repository and release tooling (1.0.0)"
  requirements, three acceptance criteria, and status (0.8.0 criteria now met).
- ADR 0004 (accepted); ADR 0003's Status notes that its upload step is superseded.

Verification:

- Reference files read from `lanshark/django-copier` (public): the
  `pre-commit-autoupdate.yml` workflow (nightly; also updates action pins with a
  script; opens its PR with `AUTOUPDATE_PAT`), `SECURITY.md`, `CONTRIBUTING.md`,
  `LICENSE`, and the `.github/ISSUE_TEMPLATE/` file list.
- `uv run pre-commit run --all-files` (after `git add -A`): all hooks pass.

### 2026-12-11 - Issue #6: contributor documents and templates

Prompt:

> Start work on issue #6.

Intent:

- Implement the "Repository and release tooling (1.0.0)" requirements for issue #6:
  `CONTRIBUTING.md`, `SECURITY.md`, `.github/ISSUE_TEMPLATE/` (bug report, feature
  request, documentation, question, `config.yml`), and a pull request template,
  adapted from `lanshark/django-copier` to this package; extend LANshark's years in
  `LICENSE` to 2017-2026, keeping both copyright notices.
- Repository facts that shape the adaptation: GitHub Discussions is off (no
  Discussions contact link); private vulnerability reporting is on (`SECURITY.md`
  points to it instead of an email address); the existing labels are `bug`,
  `enhancement`, `documentation`, and `question` (no `triage` label).

Affected documents:

- `features/packaging-tooling/feature.md`, `README.md`, `docs/architecture.md`

Implementation summary:

- `CONTRIBUTING.md`: the django-copier structure (before you start, setup, making a
  change, pull requests, code style, help, license), rewritten for this package: uv,
  pytest, pre-commit, `DB_BACKEND` databases, the document-first workflow, CHANGELOG
  and README expectations, and `docs/ai/standards/python.md`.
- `SECURITY.md`: supported versions (latest release only), private reporting through
  GitHub's form (django-copier's version gives an email address; not copied), a
  warning not to include keys or production data, scope (the package and its
  automation; key storage, decrypted values in the application, and database-visible
  metadata are outside it), and disclosure.
- `.github/ISSUE_TEMPLATE/`: bug report (area, reproduction, versions including the
  database, driver, and time zone settings, upgrade checkbox), feature request
  (category, effect on stored data, a note on what can't be supported by design),
  documentation, question, and `config.yml` (private report form, README,
  CHANGELOG). Shorter than django-copier's: Copier, Docker, and deployment fields
  removed. Labels limited to existing ones.
- `.github/pull_request_template.md`: summary, related issues, type, stored data and
  compatibility, testing (including databases), documentation checklist.
- `LICENSE`: `2017-21` became `2017-2026` for LANshark; FounderTherapy unchanged.
- `README.md` Development links to CONTRIBUTING.md and SECURITY.md (absolute URLs,
  for PyPI); `CHANGELOG.md` "Unreleased" entry; `docs/architecture.md` layout and
  Decided Changes; `feature.md` requirements and status.

Verification:

- Issue forms parse as YAML, have `name`, `description`, and `body`, and unique
  field ids; labels are all existing repository labels. GitHub validates issue forms
  only on the default branch, so the forms are checked again after merge.
- The `security/advisories/new` link works because private vulnerability reporting
  is enabled (checked with the GitHub API).
- `uv run pre-commit run --all-files` (after `git add -A`): all hooks pass.

### 2026-12-11 - Issue #6 follow-up: GitHub Discussions

Prompt:

> Add a Closes #6, and I turned on discussions, so update that and then commit and
> open a PR.

Intent:

- The maintainer enabled GitHub Discussions (categories include Q&A and Ideas), so
  the "no Discussions link" adaptation in the entry above no longer applies.

Implementation summary:

- `.github/ISSUE_TEMPLATE/config.yml`: contact links for Discussions Q&A ("Ask a
  question") and Ideas ("Share an idea").
- Question and feature request forms point to Q&A and Ideas for open-ended
  questions and early ideas.
- `CONTRIBUTING.md` Getting Help: questions and early ideas go to Discussions;
  issues for bugs, well-defined requests, and specific questions; no security
  reports in discussions either.
- `feature.md` requirement updated. The pull request uses "Closes #6".

Verification:

- `has_discussions` is true and the `q-a` and `ideas` category slugs exist (GitHub
  API).
- `uv run pre-commit run --all-files` (after `git add -A`): all hooks pass.

### 2026-12-11 - Code of conduct; issue #5: pre-commit autoupdate

Prompt:

> I confirmed the new issue templates. Add the code of conduct and start work on
> issue #5.

Intent:

- The maintainer confirmed on GitHub's "New issue" page that the four issue forms
  from issue #6 appear (checked signed in; it could not be checked anonymously).
- Add `CODE_OF_CONDUCT.md` (Contributor Covenant 2.1) so GitHub's community profile
  is complete. Enforcement contact: the maintainer's email address, which the
  maintainer chose to publish.
- Issue #5: add `.github/workflows/pre-commit-autoupdate.yml` per the "Repository
  and release tooling (1.0.0)" requirement: weekly and on demand, runs
  `pre-commit autoupdate`, and opens or updates a pull request with
  `peter-evans/create-pull-request` using the `AUTOUPDATE_PAT` secret; hooks only
  (Dependabot updates actions); not in forks; actions pinned to SHAs.
- Two commits on one branch: the code of conduct, then issue #5.

Affected documents:

- `features/packaging-tooling/feature.md`, `docs/architecture.md`, `README.md`,
  `CONTRIBUTING.md`, `CHANGELOG.md`

Implementation summary:

- Commit 1, code of conduct: `CODE_OF_CONDUCT.md` is the Contributor Covenant 2.1
  text downloaded from contributor-covenant.org, with `[INSERT CONTACT METHOD]`
  replaced by the maintainer's email address. Linked from `CONTRIBUTING.md` and the
  README Development section; CHANGELOG "Unreleased", architecture layout and
  Decided Changes, and `feature.md` requirement and community-profile criterion
  updated.
- Commit 2, issue #5: `.github/workflows/pre-commit-autoupdate.yml` (Mondays 06:00
  UTC and `workflow_dispatch`; `contents: read`; skipped outside `lanshark`'s
  repository). Steps: checkout (no persisted credentials), setup-uv,
  `uv sync --locked`, `uv run --no-sync pre-commit autoupdate`, then
  `peter-evans/create-pull-request` v8.1.3 (pinned SHA) with `AUTOUPDATE_PAT`,
  `add-paths: .pre-commit-config.yaml`, branch `update/pre-commit-autoupdate`,
  `delete-branch: true`. Unlike django-copier's: weekly instead of nightly, no
  action-pin script (Dependabot), actions pinned to SHAs, and no labels (the
  repository has no dependencies label).
- README "Automated updates" section (Dependabot, the autoupdate workflow, and how
  to create `AUTOUPDATE_PAT`); CHANGELOG, architecture, and `feature.md` updated.

Verification:

- `actionlint`: no problems; every `uses:` in `.github/workflows/` pinned to a SHA.
- `pre-commit autoupdate` run on a copy of `.pre-commit-config.yaml`: all three hook
  repositories already up to date, so the first run will open no pull request.
- Not run on GitHub yet: the workflow can be started by hand once it is on `main`,
  and it needs the `AUTOUPDATE_PAT` secret.
- `uv run pre-commit run --all-files`: all hooks pass.

### 2026-12-11 - Issue #4: PyPI attestations

Prompt:

> Start work on issue #4.

Intent:

- Implement ADR 0004: replace `uv publish` in the publish workflow's upload job with
  `pypa/gh-action-pypi-publish`, pinned to a commit SHA, so each release uploads PEP
  740 attestations with trusted publishing. Building, the tag check, and the wheel
  test stay on uv. The PyPI trusted publisher and the `pypi` environment are
  unchanged.

Affected documents:

- `features/packaging-tooling/feature.md`, `docs/architecture.md`, `README.md`,
  `CHANGELOG.md`

Implementation summary:

- `.github/workflows/publish.yml`: in the `publish` job, the `setup-uv` and
  `uv publish --trusted-publishing always` steps are replaced by
  `pypa/gh-action-pypi-publish` v1.14.3, pinned to
  `7245906fb61fa33a13554f9d5fb856fe61758086`, with default inputs (`packages-dir:
  dist`, `attestations: true`, `verify-metadata: true`). The `build` job is unchanged.
  Header comment mentions attestations.
- `feature.md` publishing requirements and status; `docs/architecture.md` Decided
  Changes; README Releasing; CHANGELOG "Unreleased".

Verification:

- `actionlint`: no problems; every `uses:` pinned to a SHA.
- The action's inputs and defaults read from its `action.yml` at v1.14.3.
- `uv build` then `twine check --strict` on the wheel and sdist (the check the action
  runs before uploading): both pass.
- Not run end to end: the upload, and attestations appearing on PyPI, are verified on
  the next release (the "(1.0.0)" acceptance criterion stays open until then).
- `uv run pre-commit run --all-files` (after `git add -A`): all hooks pass.

### 2026-12-11 - Prepare release 1.0.0

Prompt:

> Prepare 1.0.0.

Intent:

- Set the version to 1.0.0, turn the CHANGELOG "Unreleased" entry into the 1.0.0
  entry, update the status in the vision and feature documents, and check the built
  package, as for 0.8.0. Tagging, the GitHub release, and the PyPI approval come
  after the release pull request merges, when the maintainer asks.

Affected documents:

- `CHANGELOG.md`, `docs/vision.md`, `docs/architecture.md`,
  `features/packaging-tooling/feature.md`, `features/encrypted-fields/feature.md`

Implementation summary:

- `uv version 1.0.0`: `pyproject.toml` and `uv.lock` set to 1.0.0.
- `CHANGELOG.md`: "Unreleased" became "1.0.0 - Stable public API, new field types, key
  rotation command", with an "Upgrading from 0.8.0" note (no code changes, data
  migration, or migrations needed; stored format unchanged; the two new errors from
  the fixes; semantic versioning from this release).
- Status lines in `docs/vision.md` and both features' `feature.md`. The packaging
  status records which "(1.0.0)" criteria are met: the autoupdate run and the
  community profile (85% only because GitHub does not count YAML issue forms;
  license, contributing guide, code of conduct, and PR template are listed); the
  attestations are checked when 1.0.0 is published.

Verification:

- `encrypted_model_fields.__version__` is 1.0.0 after `uv version`.
- `uv build`: `django_encrypted_model_fields-1.0.0` wheel and sdist. The wheel has both
  management commands and the license; the sdist has `CHANGELOG.md` and `README.md`.
  `twine check --strict` passes for both (the check the PyPA action runs).
- The publish workflow's wheel test, run locally the same way (testapp copied to a
  scratch folder, wheel installed in an isolated environment): imported from
  site-packages as 1.0.0, 111 passed.
- `uv run pytest`: 111 passed.
- `uv run pre-commit run --all-files` (after `git add -A`): all hooks pass.

### 2026-12-11 - Record the 1.0.0 release

Prompt:

> Update the docs. (After the 1.0.0 release: tag and GitHub release `1.0.0` on merge
> commit `1fa0fa5`, publish run 48923059127, `pypi` environment approved by the
> maintainer.)

Implementation summary:

- `docs/vision.md` Release Path and `features/packaging-tooling/feature.md` status
  record that 1.0.0 was released on GitHub and PyPI on 2026-12-11 (22:15 EST; PyPI
  shows 2026-12-12 03:15 UTC). The attestation criterion is recorded as met, so all
  "(1.0.0)" packaging criteria are met. `features/encrypted-fields/feature.md` status
  says the 1.0.0 work is released.

Verification:

- Publish run 48923059127: "Build and test the distribution" and "Upload to PyPI"
  succeeded; the upload log shows "Generating and uploading digital attestations" and
  in-toto statements for `django_encrypted_model_fields-1.0.0-py3-none-any.whl`
  (sha256 `20f64e08…`) and `django_encrypted_model_fields-1.0.0.tar.gz`
  (`cf217d85…`).
- PyPI JSON API: release 1.0.0 lists both files with those hashes, and the project's
  latest version is 1.0.0 (the project endpoint briefly served a cached 0.8.0).
- PyPI integrity API (`/integrity/django-encrypted-model-fields/1.0.0/<file>/provenance`):
  one attestation per file, publisher GitHub `lanshark/django-encrypted-model-fields`,
  workflow `publish.yml`, environment `pypi`.
- Documentation only; `uv run pre-commit run --all-files` passes.

### 2026-12-11 - Correct the community profile note

Prompt:

> Check the community profile on GitHub. / Correct the docs.

Intent:

- Correct the statement, made in "Prepare release 1.0.0" and repeated in
  `feature.md`, that the community profile shows 85% "only because GitHub does not
  count YAML issue forms as issue templates".

Implementation summary:

- The statement held for the community profile API only. GitHub's public Community
  standards page (`/community`, checked in the browser) ticks README, code of
  conduct, contributing, license, security policy, issue templates, and pull request
  template; its only unticked item is the repository description, which is unset
  (as are the homepage and topics). The API's `files.issue_template` is null and its
  `health_percentage` is 85.
- `feature.md` status and the community profile acceptance criterion now say this.
  The earlier history entry is left as written (history is append-only).
- Noticed, not changed: the API's `documentation` field points to
  `tree/master/docs`, but the default branch is `main`. Setting the description is a
  repository setting for the maintainer.

Verification:

- Community standards page text and screenshot, and
  `gh api repos/lanshark/django-encrypted-model-fields/community/profile`, on
  2026-12-11.
- Documentation only; `uv run pre-commit run --all-files` passes.

### 2026-12-11 - Community profile at 100%; correct the cause of 85%

Prompt:

> I set a description. / Fix PR #17.

Intent:

- PR #17 (merged before this fix) said the community profile API reported 85%
  because its `issue_template` check ignores YAML issue forms. Correct it.

Implementation summary:

- After the maintainer set the repository description (with a homepage and topics),
  the community profile API reports `health_percentage` 100 while
  `files.issue_template` is still null. So the 85% came from the missing
  description; the YAML forms only leave `issue_template` empty, which does not
  count toward the score.
- `feature.md` status rewritten accordingly. The previous two history entries are
  left as written (history is append-only).
- The API's `documentation` field now points to the repository homepage, so the
  `tree/master/docs` link noted in the previous entry no longer appears.

Verification:

- `gh api repos/lanshark/django-encrypted-model-fields/community/profile` on
  2026-12-11: `health_percentage` 100, `files.issue_template` null, every other file
  present.
- Documentation only; `uv run pre-commit run --all-files` passes.

### 2026-12-12 - Type hints and py.typed

Prompt:

> I changed my mind.  Stash all this prep work and start on the type modiications
>
> Approve, run all steps

Intent:

- The 1.1.0 release prep is stashed (`stash@{0}`, "1.1.0 release prep"); type hints
  go into 1.1.0 first. Ship `py.typed`, annotate the whole package, check it with
  mypy and django-stubs in strict mode through a local pre-commit hook (so CI's lint
  job runs it), pin user-visible types with `assert_type()` checks, and record the
  decision and versioning rule in `docs/adr/0006-ship-type-hints.md`. No runtime
  behavior changes. Steps: docs and ADR; tooling and `fields.py`; `admin.py` and the
  commands; `py.typed`, checks, and docs.

Affected documents:

- `docs/adr/0006-ship-type-hints.md`, `docs/adr/0005-public-api-and-versioning.md`
  (status note), `features/packaging-tooling/feature.md`,
  `features/encrypted-fields/history.md`, `features/admin-masking/history.md`,
  `README.md`, `CHANGELOG.md`, `docs/architecture.md`

Implementation summary:

- Step 1 (`9413a44`): ADR 0006 (Accepted with the plan's approval), the ADR 0005
  status note, `feature.md` requirements, history notes in the other features.
- Step 2:
  - `pyproject.toml`: `mypy>=1.16` and `django-stubs[compatible-mypy]>=6.1` in the
    `dev` group, only for Python 3.11+ (environment markers): django-stubs 6.1, which
    matches Django 6.1, requires Python 3.11, and the package supports 3.10. mypy
    still checks for Python 3.10 (`python_version = "3.10"`). The lint job uses uv's
    default (latest) Python, so it has them; a Python 3.10 development environment
    does not run the mypy hook. `[tool.mypy]` (strict, the django-stubs plugin) and
    `[tool.django-stubs]` (test settings). In this step `files` lists only
    `__init__.py` and `fields.py`, so each commit passes its own hooks.
  - `.pre-commit-config.yaml`: a local `mypy` hook (`uv run mypy`).
  - `fields.py`: every function annotated. `EncryptedMixin` and
    `_SearchLookupMixin` subclass `Field[Any, Any]` and `Lookup[Any]` for type
    checkers only (`_FieldBase`/`_LookupBase` are `object` at runtime);
    annotation-only declarations of `_unique`, `db_index`, and `_validators`,
    which django-stubs does not declare; `get_transform()` returns `NoReturn` (it
    always raises); `cast()` where the value is known (search text is never bytes,
    the index exists when a search lookup runs). One `type: ignore[attr-defined]`,
    commented: django-stubs does not declare `F.name`. The search lookups return SQL
    params as a tuple instead of a list (Django accepts either).
- Step 3: mypy `files` widened to the whole package; strict mypy passes.
  - `admin.py`: `MaskedFieldsAdminMixin` subclasses `ModelAdmin[Any]` for type
    checkers only. Its `ModelAdmin` overrides return `Any`, because they return
    display callables where Django accepts them and django-stubs types `fields`,
    `readonly_fields`, and `list_display` as strings only. The display callable's
    description is set with `admin.display(description=...)` (which sets the same
    `short_description` attribute) instead of assigning the attribute.
  - The three commands: every function annotated; `cast()` where the type is known
    (an index's source is an encrypted field, concrete fields have a column,
    rotated values have a new token); `cursor.rowcount == 1` wrapped in `bool()`.
- Step 4:
  - `testapp/typing_checks.py` (checked by mypy, not run by pytest) showed that the
    type-checker-only `Field[Any, Any]` base made every field attribute `Any`, and
    that without it `null=True` was lost: django-stubs 6.1 applies `null=True`
    through overloaded `__init__` self types on generic field classes. So the
    field classes are now generic over `_ST`/`_GT` for type checkers: their Django
    bases are module aliases (`_CharField` and so on), which are the django-stubs
    generics for mypy and `_Unsubscripted(...)` wrappers at runtime, whose `[...]`
    returns the plain Django class. `EncryptedMixin` and `EncryptedSearchIndex` get
    a runtime-only `__class_getitem__` returning the class. Annotations use
    `EncryptedMixin[Any, Any]` and `EncryptedSearchIndex[Any, Any]`.
    `EncryptedBinaryField` has type-checker-only `__init__` overloads giving
    `bytes`; `EncryptedSearchIndex.__init__` has a self type giving `str | None`.
  - `from __future__ import annotations` in the package's modules. Found by the
    Python 3.10–3.13 runs: `type[Lookup[Any]]` in `get_lookup()`'s annotation was
    evaluated at import and Django's `Lookup` is not subscriptable; Python 3.14+
    (the local default) evaluates annotations lazily, which hid it. The step 2 and
    3 commits (`3a0f09e`, `525eeab`) therefore fail to import on Python 3.10–3.13;
    this commit fixes it (the commits were not rewritten).
  - `encrypted_model_fields/py.typed`, the `Typing :: Typed` classifier, mypy
    `files` adds `testapp/typing_checks.py`; `testapp/test_typing.py` (3 tests:
    runtime bases unchanged, subscripting returns the class, `py.typed` present).
  - README "Type Checking", the public API list, Development (mypy, Python 3.11+
    for the type check); CHANGELOG; `docs/architecture.md`.

Verification:

- `uv run mypy`: no issues in 9 files (strict), including every `assert_type()`.
- `uv run pytest`: 238 passed, 1 skipped on SQLite with Python 3.10/Django 5.2,
  Python 3.12/Django 6.0, Python 3.13/Django 6.1, the lowest versions, and Python
  3.15/Django 6.1; PostgreSQL 14 (Python 3.10/Django 5.2) and 18 (Django 6.1); MySQL
  8.0 (Python 3.10/Django 5.2) and 8.4 (Python 3.14/Django 6.1). Podman containers
  stopped afterwards. Before the `__future__` import, every run below Python 3.14
  failed to import the package.
- `uv build`: the wheel and sdist contain `py.typed`; the wheel metadata has
  `Typing :: Typed`; `twine check --strict` passes. The publish workflow's wheel test,
  run locally with Python 3.10: 238 passed, 1 skipped.
- `uv run pre-commit run --all-files`: all hooks pass, including mypy.

### 2026-12-12 - Prepare release 1.1.0

Prompt:

> Prepare 1.1.0

Intent:

- Set the version to 1.1.0, turn the CHANGELOG "Unreleased (1.1.0)" entry into the
  1.1.0 entry, update the status lines that say "unreleased", and check the built
  package, as for 1.0.0. Tagging, the GitHub release, and the PyPI approval come
  after the release pull request merges, when the maintainer asks.

Affected documents:

- `CHANGELOG.md`, `docs/vision.md`, `docs/architecture.md`,
  `features/packaging-tooling/feature.md`, `features/encrypted-fields/feature.md`,
  `features/admin-masking/feature.md`

Implementation summary:

- `uv version 1.1.0`: `pyproject.toml` and `uv.lock` set to 1.1.0.
- `CHANGELOG.md`: "Unreleased (1.1.0)" became "1.1.0 - Exact-match search, binary
  field, admin masking"; its "Upgrading from 1.0.0" note (nothing changes unless the
  new features are used; no new migrations; stored format unchanged) was already
  written with the features.
- Status lines: `docs/vision.md` (a 1.1.0 Release Path entry; the roadmap item no
  longer says "not yet released"), `docs/architecture.md` (the three decision
  entries), the three features' `feature.md`. The encrypted-fields public API line
  now lists `E004` and points to `features/admin-masking/` for it.

Verification:

- `encrypted_model_fields.__version__` is 1.1.0 after `uv version`.
- `uv build`: `django_encrypted_model_fields-1.1.0` wheel and sdist. The wheel has
  `admin.py`, all three management commands, and the license; the sdist has
  `CHANGELOG.md`, `README.md`, and `LICENSE`. `twine check --strict` passes for both.
- The publish workflow's wheel test, run locally the same way (testapp copied to a
  scratch folder, wheel installed in an isolated environment): imported from
  site-packages as 1.1.0, 235 passed, 1 skipped.
- `uv run pytest`: 235 passed, 1 skipped.
- `uv run pre-commit run --all-files` (after `git add -A`): all hooks pass.

Resumed after type hints (2026-12-12):

> I changed my mind. Stash all this prep work and start on the type modiications

> Resume 1.1.0

- The prep above was stashed on `release-1.1.0` while type hints were added
  (PR #23). After it merged, the branch was fast-forwarded to `main` and the stash
  applied; the conflicts in `docs/architecture.md` (the type hints decision entry) and
  this file (both new entries) were resolved by keeping both sides.
- Type hints added to the 1.1.0 CHANGELOG heading, the `docs/vision.md` Release Path
  entry, the `docs/architecture.md` decision entry (now "1.1.0, 2026-12-12"), and the
  status in `features/packaging-tooling/feature.md`.
- Verification: version 1.1.0; `uv run pytest`: 238 passed, 1 skipped. `uv build`:
  the wheel has `py.typed` and `Typing :: Typed`; `twine check --strict` passes. The
  wheel test on Python 3.10, run as the publish workflow does: imported from
  site-packages as 1.1.0, 238 passed, 1 skipped. `uv run pre-commit run --all-files`:
  all hooks pass, including mypy.

### 2026-12-12 - Record the 1.1.0 release

Prompt:

> Record the release (after the 1.1.0 release: tag and GitHub release `1.1.0` on merge
> commit `d29550e`, publish run 49050139017, `pypi` environment approved by the
> maintainer.)

Implementation summary:

- `docs/vision.md` Release Path, `features/packaging-tooling/feature.md`,
  `features/encrypted-fields/feature.md`, and `features/admin-masking/feature.md`
  status record that 1.1.0 was released on GitHub and PyPI on 2026-12-12 (20:17 EST;
  PyPI shows 2026-12-13 01:17 UTC), with attestations for its files.

Verification:

- Publish run 49050139017: "Build and test the distribution" and "Upload to PyPI"
  succeeded, with `attestations: true`.
- PyPI JSON API: release 1.1.0 lists
  `django_encrypted_model_fields-1.1.0-py3-none-any.whl` (sha256 `9e556932…`) and
  `django_encrypted_model_fields-1.1.0.tar.gz` (`283803e7…`), with the
  `Typing :: Typed` classifier; the project's latest version is 1.1.0.
- PyPI integrity API (`/integrity/django-encrypted-model-fields/1.1.0/<file>/provenance`):
  one attestation per file, publisher GitHub `lanshark/django-encrypted-model-fields`,
  workflow `publish.yml`, environment `pypi`.
- Installing `django-encrypted-model-fields==1.1.0` from PyPI in an isolated
  environment: imports as 1.1.0 and includes `py.typed`.
- Documentation only; `uv run pre-commit run --all-files` passes.

### 2026-12-12 - Drop Python 3.10

Prompt:

> GitHub reports 44 open Dependabot alerts on `filelock` in `uv.lock` (dev-only, via
> pre-commit → virtualenv / python-discovery). [Finding: every patched filelock
> (4.2.1, 4.2.12, 4.3.0) requires Python >= 3.11, so the 3.10 fork stays on 4.1.0.]
> "drop python 3.10 support. We should only support actively supported python
> versions" — plan approved: "Yes, implement".

Implementation summary:

- Why 4.1.0 was locked: filelock 4.1.1 and later require Python >= 3.11, so uv's
  `python_full_version < '3.11'` fork resolved 4.1.0. The 44 open alerts (17 fixed
  in 4.2.1, 1 in 4.2.12, 26 in 4.3.0) all cover 4.1.0; no 3.10-compatible fix exists.
- `pyproject.toml`: `requires-python = ">=3.11"`, Python 3.10 classifier removed,
  ruff `target-version = "py311"`, mypy `python_version = "3.11"`, and the now-redundant
  `python_full_version >= '3.11'` markers on mypy and django-stubs removed.
- `uv lock`: the 3.10 fork is gone; filelock is only 4.5.0. Also removed: `tomli`,
  `exceptiongroup`, and the 3.10-only versions of asgiref, coverage, platformdirs,
  pre-commit, and pycparser. Runtime dependency bounds are unchanged.
- CI: Python 3.10 removed from the SQLite matrix; the lowest-versions job and the
  oldest PostgreSQL and MySQL jobs run on Python 3.11.
- ruff (pyupgrade at py311) rewrote `datetime.timezone.utc` to `datetime.UTC` in
  `fields.py` and tests, and `typing_extensions.assert_type` to `typing.assert_type`
  in `testapp/typing_checks.py`.
- mypy targeting 3.11 reported three new errors (django-stubs types differ by target
  version); fixed with `cast()`: the search-index descriptor's `self.field` is an
  `EncryptedSearchIndex`, and `model._meta.pk.column` is a `str` in the two
  conditional-update helpers of `rotate_encryption_keys` and `rebuild_search_indexes`.
- Docs: README requirements and dev-setup note, `docs/vision.md` (support policy:
  only upstream-supported Python versions), `docs/architecture.md`, `feature.md`
  (new requirement to drop end-of-life Python versions), the `encrypted-fields` and
  `admin-masking` SKILL.md oldest-version commands, and a `CHANGELOG.md` Unreleased
  entry. ADR 0003 (accepted) is left unchanged; its matrix ranges are historical and
  `feature.md` holds the current matrix. The README 0.7.0 upgrade note stays as history.

Verification:

- `uv run pytest`: 238 passed, 1 skipped.
- `uv run pre-commit run --all-files`: all hooks pass, including mypy (strict) and uv-lock.
- `uv run --isolated --python 3.11 --resolution lowest-direct pytest`: 238 passed,
  1 skipped (one existing Django 5.2 `RemovedInDjango60Warning` from a URLField form).
- `uv run --isolated --python 3.11 --with "django>=5.2,<5.3" pytest`: 238 passed, 1 skipped.

### 2026-12-12 - Add Python 3.15

Prompt:

> the PR has been merged, add the python 3.15 support [plan approved: "Yes, implement";
> claim 3.15 only with Django 6.1, the one Django release that lists it]

Implementation summary:

- PyPI classifiers: Django 6.1.4 lists Python 3.12–3.15; Django 6.0.11 (3.12–3.14)
  and 5.2.20 (3.10–3.14) do not list 3.15. cryptography 51.0.1 lists 3.15.
- `pyproject.toml`: added the `Programming Language :: Python :: 3.15` classifier.
  `requires-python` is unchanged, so `uv.lock` is unchanged.
- CI: Python 3.15 added to the SQLite matrix, excluded with Django 5.2 and 6.0 (one new
  job, 3.15 / Django 6.1); the newest PostgreSQL and MySQL jobs moved from 3.14 to 3.15.
  `publish.yml` still builds on 3.14 (the build does not depend on the Python version).
- `feature.md`: classifiers and CI matrix updated; the Python support requirement now
  also says when a new release is added. `CHANGELOG.md`: Unreleased entry.

Verification:

- `uv lock --check`: the lock is up to date.
- `uv run pytest` (dev environment on Python 3.15.1): 238 passed, 1 skipped.
- `uv run --isolated --python 3.15 --with "django>=6.1,<6.2" pytest`: 238 passed, 1 skipped.
  Before the change, Django 5.2 and 6.0 also passed on 3.15.1, but are not claimed.
- `uv run pre-commit run --all-files`: all hooks pass.

### 2026-12-12 - Prepare release 1.2.0

Prompt:

> the PR has been merged, prepare release 1.2.0 [plan approved: "Yes, implement"]

Intent:

- Set the version to 1.2.0, turn the CHANGELOG "Unreleased" entry (drop Python 3.10,
  add Python 3.15) into the 1.2.0 entry with upgrade notes, update the status lines,
  and check the built package, as for 1.1.0. Tagging, the GitHub release, and the PyPI
  approval come after the release pull request merges, when the maintainer asks.

Affected documents:

- `CHANGELOG.md`, `docs/vision.md`, `features/packaging-tooling/feature.md`

Implementation summary:

- `uv version 1.2.0`: `pyproject.toml` and `uv.lock` set to 1.2.0. uv also reordered
  the `resolution-markers` lists in `uv.lock` (same markers, no package changes).
- `CHANGELOG.md`: "Unreleased" became "1.2.0 - Python 3.11 to 3.15", with an
  "Upgrading from 1.1.0" note: Python 3.11+ is required (1.1.0 is the last version
  for 3.10); no new migrations, and the stored format, settings, and public API are
  unchanged.
- Status lines: a 1.2.0 entry in the `docs/vision.md` Release Path, and the Python
  support (1.2.0) status in `features/packaging-tooling/feature.md`.

Verification:

- `uv build`: `django_encrypted_model_fields-1.2.0` wheel and sdist. Wheel metadata:
  `Version: 1.2.0`, `Requires-Python: >=3.11`, classifiers Python 3.11–3.15, and
  `py.typed` included. `twine check --strict` passes for both.
- The publish workflow's wheel test, run locally the same way (testapp copied to a
  scratch folder, wheel installed in an isolated environment) on Python 3.11 and 3.15:
  imported from site-packages as 1.2.0, 238 passed, 1 skipped on each (3.11 shows
  the known Django 5.2 `RemovedInDjango60Warning`).
- `uv run pytest`: 238 passed, 1 skipped.
- `uv run pre-commit run --all-files`: all hooks pass.

### 2026-12-12 - Record the 1.2.0 release

Prompt:

> the PR has been merged, tag and release 1.2.0

> Approved and published, record the 1.2.0 release

Implementation summary:

- Release: tag and GitHub release `1.2.0` (marked latest) on merge commit `d4ac865`
  (PR #29), with notes in the 1.1.0 style; publish run 49059020653. The `pypi`
  environment was approved by the maintainer (the first report of approval came
  before the deployment was approved; the run was still waiting, so nothing was
  recorded until it finished).
- `docs/vision.md` Release Path and `features/packaging-tooling/feature.md` status
  record that 1.2.0 was released on GitHub and PyPI on 2026-12-12 (22:00 EST; PyPI
  shows 2026-12-13 03:00 UTC), with attestations for its files.

Verification:

- Publish run 49059020653: "Build and test the distribution" and "Upload to PyPI"
  succeeded, with `attestations: true`.
- PyPI JSON API: release 1.2.0 lists
  `django_encrypted_model_fields-1.2.0-py3-none-any.whl` (sha256 `ae71b477…`) and
  `django_encrypted_model_fields-1.2.0.tar.gz` (`d49981ef…`), with
  `Requires-Python >=3.11` and classifiers Python 3.11–3.15; the project's latest
  version is 1.2.0.
- PyPI integrity API (`/integrity/django-encrypted-model-fields/1.2.0/<file>/provenance`):
  one attestation per file, publisher GitHub `lanshark/django-encrypted-model-fields`,
  workflow `publish.yml`, environment `pypi`.
- Installing `django-encrypted-model-fields==1.2.0` from PyPI on Python 3.15 in an
  isolated environment: imports as 1.2.0 and includes `py.typed`.
- Documentation only; `uv run pre-commit run --all-files` passes.

## Consolidated Implementation Notes

- Note important implementation details here after code is generated.

## Consolidated Verification Notes

- Record commands, checks, or manual verification here.
