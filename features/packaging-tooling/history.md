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

## Consolidated Implementation Notes

- Note important implementation details here after code is generated.

## Consolidated Verification Notes

- Record commands, checks, or manual verification here.
