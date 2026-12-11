# ADR 0002: Use ruff and pre-commit

## Status

Accepted

## Date

2026-12-10

## Context

Linting is configured for flake8 and pycodestyle, but nothing runs it automatically,
and there is no formatter. The Python standard in `docs/ai/standards/python.md` asks
for double quotes, isort ordering, and a 120-character line limit, which the current
code does not follow consistently.

## Decision

Use ruff for linting and formatting, run through pre-commit:

- ruff configuration in `pyproject.toml`: line length 120, double quotes, rule sets
  for pyflakes, pycodestyle, isort, pyupgrade, flake8-django, and flake8-bugbear.
- pre-commit hooks: standard file checks, `ruff check --fix`, `ruff format`,
  `uv-lock`, and a local `makemigrations --check` hook.
- Apply formatting to the whole repository in one mechanical commit listed in
  `.git-blame-ignore-revs`.
- The workflow's lint command becomes `uv run pre-commit run --all-files`.

## Consequences

- One fast tool replaces flake8, pycodestyle, isort, and pyupgrade.
- The same checks run locally on commit and (from 0.8.x) in CI.
- A one-time formatting commit touches most Python files; `.git-blame-ignore-revs`
  keeps `git blame` useful.
- Contributors run `uv run pre-commit install` once per clone.

## Alternatives Considered

- Keep flake8 without a formatter: no automatic enforcement and no formatting.
- black + isort + flake8: three tools with overlapping configuration where one
  suffices.
