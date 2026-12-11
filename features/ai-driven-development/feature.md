# Feature: AI-Driven Development Workflow

## Purpose

Establish a document-first workflow for developing django-encrypted-model-fields with AI coding
agents. The workflow makes prompts, intent, architecture, feature behavior, and
implementation rationale traceable before code changes are made.

## Status

Accepted

## Requirements

- `docs/ai/workflow.md` defines how agents work in this repository, including the
  document-first workflow, source-of-truth order, and when to ask. It is maintained by
  agent-copier-template via `copier update`.
- `AGENTS.md` holds project-specific agent instructions and points to
  `docs/ai/workflow.md`.
- `CLAUDE.md` imports `AGENTS.md` and `docs/ai/workflow.md` for Claude Code.
- `docs/vision.md` and `docs/architecture.md` describe product intent and architecture.
- Feature documents live under `features/<feature-slug>/`, each with `feature.md`,
  `SKILL.md`, `history.md`, and `adr/`.
- `docs/adr/` holds project-wide ADRs; a feature's `adr/` holds feature-scoped ADRs.
- Each feature is discoverable as a skill through symlinks in
  `.agents/skills/` and `.claude/skills/`.
- Every prompt that modifies code or shipped behavior is recorded in the feature's
  `history.md` before implementation.
- Existing code is documented when first touched rather than backfilled.

## Acceptance Criteria

- The repository has `AGENTS.md`, `docs/ai/workflow.md`, `docs/vision.md`, and
  `docs/architecture.md`.
- `features/_template/` contains `feature.md`, `SKILL.md`, `history.md`, and
  `adr/template.md`.
- `scripts/new-feature.sh <slug>` creates a feature folder and its skill symlinks.
- The documents state when the agent should ask the user for clarification.

## Constraints

- Do not invent product scope, data models, or integrations before requirements justify
  them.
- Keep conventions easy to follow for short prompts.
- Keep feature-specific instructions close to each feature.
- Change generic workflow rules upstream in agent-copier-template, not in
  `docs/ai/workflow.md`; project-specific rules go in `AGENTS.md`.

## Open Questions

- Which existing areas of the code should get feature folders first?
