# ADR 0001: Adopt Document-First AI Development

## Status

Accepted

## Date

2026-12-10

## Context

django-encrypted-model-fields is developed with AI coding agents through short, iterative prompts.
Without a durable source of truth, implementation drifts from product intent,
architectural rationale, and prior decisions, and the reasoning behind changes is lost
in chat transcripts.

## Decision

Use a document-first AI development workflow, installed from agent-copier-template:

- Shared agent workflow in `docs/ai/workflow.md`, kept current by `copier update`.
- Project-specific agent instructions in `AGENTS.md`, imported by `CLAUDE.md`.
- Product vision in `docs/vision.md`; architecture and conventions in
  `docs/architecture.md`.
- Two ADR scopes: `docs/adr/` for decisions spanning multiple features or the whole
  project, and `features/<feature-slug>/adr/` for decisions confined to one feature.
  Numbering is independent per folder; each folder keeps an unnumbered `template.md`.
- Feature requirements in `features/<feature-slug>/feature.md`, feature-specific agent
  guidance in `SKILL.md`, and append-only prompt/implementation history in
  `history.md`.
- Record every code-modifying prompt in the feature's `history.md` before
  implementation.
- Document existing code when it is first touched, rather than backfilling the whole
  codebase up front.

### Skill discovery

Each feature's `SKILL.md` is the single canonical source, kept beside the feature's
other documents. It is made discoverable through symlinks to the feature folder:

- `.agents/skills/<slug>`: the open Agent Skills location used by Codex.
- `.claude/skills/<slug>`: the location Claude Code scans; it follows the symlink, so
  the feature becomes an auto-loadable, `/`-invokable skill.

The filename must be `SKILL.md` (uppercase). `scripts/new-feature.sh` creates the
folder and symlinks.

## Consequences

- Code changes are traceable from prompt to requirements to implementation.
- Feature-specific context stays close to the feature it governs.
- Project-wide decisions have a single discoverable home in `docs/adr/`.
- Every code-modifying prompt carries documentation overhead.
- Documents must be kept current to avoid stale instructions.
- Symlinks require `core.symlinks=true` (and Developer Mode) on Windows checkouts.

## Alternatives Considered

- Chat-only development: rejected because intent and decisions would be hard to
  recover.
- Root-only documentation: rejected because feature-specific context and ADRs become
  harder to maintain as the project grows.
- Feature-scoped ADRs only: rejected because cross-cutting decisions would be filed
  under whichever feature prompted them and become hard to find.
- Copying the workflow into each project's `AGENTS.md`: rejected because generic rules
  could not be updated across projects without overwriting project-specific content.
