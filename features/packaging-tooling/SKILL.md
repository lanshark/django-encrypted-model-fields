---
name: packaging-tooling
description: Use when changing packaging, build backend, dependencies, versioning, lint/format tooling, pre-commit hooks, CI, or release publishing for django-encrypted-model-fields.
---

# Packaging and Tooling Skill

Use this skill when changing `features/packaging-tooling/` requirements or
implementation code for Packaging and Tooling: `pyproject.toml`, `uv.lock`, `.pre-
commit-config.yaml`, `.github/workflows/`, `.github/dependabot.yml`, and the version in
`encrypted_model_fields/__init__.py`.

## Before Editing Code

1. Read `AGENTS.md`, `docs/ai/workflow.md`, `docs/vision.md`, `docs/architecture.md`,
   and this feature's `feature.md`.
2. Record the user's modifying prompt in this feature's `history.md`.
3. Update requirements and acceptance criteria in `feature.md` before implementation.
4. Add or update ADRs in `adr/` for durable architectural choices.

## Implementation Guidance

- Keep changes scoped to this feature unless an ADR justifies a broader change.
- Follow established project conventions from `docs/architecture.md` and `AGENTS.md`.
- Prefer explicit behavior and testable acceptance criteria.
- Preserve existing user work.
- Keep the version only in `pyproject.toml`; never hard-code it elsewhere.
- After changing dependencies, run `uv lock` and commit `uv.lock` in the same change.
- Keep formatting-only changes in their own commit, and add large ones to
  `.git-blame-ignore-revs`.
- Keep the supported Python and Django versions identical in `requires-python`, the
  dependency bounds, the classifiers, and (from 0.8.x) the CI matrix.

## Validation

- Run the smallest useful validation for the change (see `docs/ai/workflow.md`).
- Record validation results in `history.md`.
- If validation cannot be run, document the reason.

## When to Ask the User

Ask before implementation when product behavior, data contracts, or architectural
choices are ambiguous enough that different reasonable answers would produce different
outcomes.
