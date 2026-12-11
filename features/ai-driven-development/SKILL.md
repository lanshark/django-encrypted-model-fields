---
name: ai-driven-development
description: Use when changing the repository's document-first AI development workflow, agent instructions (AGENTS.md, CLAUDE.md), feature documentation conventions, or ADR process, or when creating a new feature folder.
---

# AI-Driven Development Skill

Use this skill when modifying the repository workflow for AI-assisted development.

## Required Reading

- `AGENTS.md`
- `docs/ai/workflow.md`
- `docs/vision.md`
- `docs/architecture.md`
- `docs/adr/`
- `features/ai-driven-development/feature.md`
- ADRs in `features/ai-driven-development/adr/`

## Creating a Feature

Run `scripts/new-feature.sh <feature-slug>` (kebab-case). It copies
`features/_template/` and creates the skill symlinks. Then fill in `feature.md` and
record the prompt in `history.md`.

## Changing the Workflow

1. Record the user's modifying prompt in `features/ai-driven-development/history.md`.
2. Decide where the change belongs:
   - Project-specific rule: edit `AGENTS.md`.
   - Generic rule that should apply to every project: it belongs upstream in
     agent-copier-template. `docs/ai/workflow.md`, `docs/ai/standards/`,
     `docs/ai/skills/`, `features/_template/`, and `scripts/new-feature.sh` are
     overwritten by `copier update`; tell the user rather than editing them here.
3. Add or update an ADR when the change affects durable process, repository layout,
   documentation rules, or architectural governance.
4. Apply the smallest documentation change that satisfies the requirement.
5. Validate by checking document consistency and repository structure.
6. Record implementation and verification notes in `history.md`.

## Guardrails

- Do not choose product scope, framework, or storage technology from workflow-only
  prompts.
- Keep this skill focused on the AI development process and documentation architecture.
- Preserve the separation between root project guidance and feature-specific guidance.
