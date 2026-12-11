# Contributing to django-encrypted-model-fields

Thank you for contributing to django-encrypted-model-fields, a set of Django model
fields that encrypt values with Fernet before they reach the database.

Everyone taking part in the project is expected to follow the
[Code of Conduct](CODE_OF_CONDUCT.md).

## Before You Start

- Check existing issues and pull requests before starting work.
- Discuss a substantial feature, or any change to how values are stored, encrypted,
  or decrypted, in an issue first. Stored data must stay readable across releases.
- Read `README.md`, `AGENTS.md`, and `docs/ai/workflow.md`. Changes follow a
  document-first workflow: each feature has a folder under `features/` whose
  `feature.md` states its requirements, and project-wide decisions are recorded as
  ADRs in `docs/adr/`.

## Development Setup

You need Git and [uv](https://docs.astral.sh/uv/). uv installs a supported Python
when needed.

```bash
git clone https://github.com/lanshark/django-encrypted-model-fields.git
cd django-encrypted-model-fields
uv sync
uv run pre-commit install
```

Run the tests (SQLite) and the checks:

```bash
uv run pytest
uv run pre-commit run --all-files
```

pre-commit only checks files that git tracks, so `git add` new files first.

To run the tests on PostgreSQL or MySQL, set `DB_BACKEND` and the `DB_*` connection
variables and add the driver's dependency group, as described in the README's
Development section. For example:

```bash
DB_BACKEND=postgres DB_PASSWORD=postgres uv run --group postgres pytest
```

## Making a Change

1. Create a focused branch from `main`.
2. Update the relevant `features/<feature>/feature.md` when the change affects
   behavior, and add an ADR in `docs/adr/` for a durable architectural decision.
3. Make the change with tests. Behavior that depends on the database, such as how
   values are stored or read back, should be checked on SQLite, PostgreSQL, and
   MySQL; CI runs all three.
4. Add an entry for the next release at the top of `CHANGELOG.md`. Call out breaking
   changes and anything users must do when upgrading.
5. Update `README.md` when user-facing behavior or settings change.

## Pull Requests

Keep each pull request focused on one concern. In the description, include:

- What changed and why, and the issue it addresses.
- Whether it changes stored data, decryption, querying, or settings, and what
  existing projects must do when upgrading.
- How you verified the change, including which databases you tested on.

Before requesting review, make sure the tests and pre-commit pass locally and the
GitHub Actions checks are green.

## Code Style

ruff formats and lints the code (run through pre-commit). Follow
`docs/ai/standards/python.md`: four-space indentation, double quotes, lines up to 120
characters, f-strings, type hints where practical, and Google-style docstrings for
public functions and classes.

## Getting Help

Use [GitHub Discussions](https://github.com/lanshark/django-encrypted-model-fields/discussions)
for questions (Q&A) and early ideas (Ideas). Use issues for reproducible bugs,
well-defined feature requests, and specific questions about the package's behavior;
the issue templates guide you through what to include. Do not report security
vulnerabilities in public issues or discussions; see `SECURITY.md` instead.

## License

By contributing, you agree that your contributions are licensed under the MIT
License (see `LICENSE`).
