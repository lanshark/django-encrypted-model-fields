# AI Development Workflow

<!--
  Managed by agent-copier-template
  (https://github.com/lanshark/agent-copier-template). Do not edit here:
  changes are overwritten by `copier update`. Put project-specific
  instructions in AGENTS.md.
-->

This file defines how AI coding agents work in django-encrypted-model-fields. It applies in
addition to `AGENTS.md`; where they conflict, `AGENTS.md` (project-specific) wins.

## Working Principles

- Preserve the user's understanding of the codebase. Favor changes that are easy to
  review, explain, and reason about locally.
- Default to supervised work: propose the next step, get approval, implement only that
  step, then stop.
- Keep concerns separate and changes reviewable. Do not combine unrelated changes or
  multiple layers of change in one step when they can be reviewed independently.
- Prefer the smallest useful change over broader restructuring. Avoid adding
  abstractions or infrastructure unless they are clearly needed for the approved step.
- Do not take irreversible workflow actions without explicit approval. Do not stage,
  commit, push, or conclude merges unless the user explicitly asks.

## Code Change Behavior

- Always present a proposed plan or patch summary first and wait for approval.
- Do not begin implementation until the user has approved the proposed plan or patch
  summary.
- If the correct solution spans multiple logical steps, stop after the first approved
  step unless the user explicitly asks you to continue through the rest.
- After staging changes, stop and wait for review/approval before committing.
- Make small, isolated commits that change one concern at a time.
- Do not bundle merge conflict resolution, architectural changes, and follow-up cleanup
  into one commit.
- Make changes that are easy to verify and easy to revert.
- Remove dead code only if it is directly related to the change being made.
- If a requested change is broad, break it into a sequence of smaller steps and
  implement the smallest useful step first.
- When in doubt, optimize for debuggability over speed of refactor.

## Document-First Workflow

Treat the repository's documents as the source of truth for product intent,
architecture, and feature behavior. Read `docs/vision.md`, `docs/architecture.md`, and
the relevant `features/<feature-slug>/feature.md` and `SKILL.md` before modifying code.

For every prompt that changes code or shipped behavior:

1. Identify the relevant feature folder in `features/`. If none exists, create one with
   `scripts/new-feature.sh <feature-slug>` (copies `features/_template/` and adds the
   skill symlinks).
2. Record the prompt in that feature's append-only `history.md` before editing code.
3. Update the feature's `feature.md` (requirements, acceptance criteria, constraints).
4. Update the feature's `SKILL.md` when its development guidance changes.
5. Add or update ADRs for durable architectural decisions (see ADR Convention).
6. Generate the code change from the documented requirements.
7. Run the smallest useful validation (see Validation), then record the implementation
   summary and verification result in `history.md`.

Existing code is documented when it is first touched, not backfilled all at once.
When a change lands in an
undocumented area, create its feature folder and describe the current behavior you are
relying on alongside the change.

## Validation

Run the checks relevant to the change:

- Tests: `uv run python manage.py test`
- Lint/format: `uv run pre-commit run --all-files`

Code must not introduce new test failures or lint errors. Do not suppress linter
warnings unless absolutely necessary. If validation cannot be run, say so and record
why in `history.md`.

## Repository Documents

- `AGENTS.md`: project-specific agent instructions; points here.
- `CLAUDE.md`: imports `AGENTS.md` and this file for Claude Code.
- `docs/ai/workflow.md`: this file — the shared workflow (managed by
  agent-copier-template).
- `docs/vision.md`: product vision, goals, scope, success criteria, open questions.
- `docs/architecture.md`: architecture, repository layout, conventions, and
  cross-feature constraints.
- `docs/adr/`: project-wide architecture decision records.
- `features/<feature-slug>/feature.md`: current feature purpose, requirements,
  acceptance criteria, and constraints.
- `features/<feature-slug>/history.md`: append-only prompts, implementation summaries,
  and verification results.
- `features/<feature-slug>/SKILL.md`: feature-specific agent guidance, discoverable via
  `.agents/skills/` (Codex / Agent Skills) and `.claude/skills/` (Claude Code).
- `features/<feature-slug>/adr/`: feature-scoped architecture decision records.
- `docs/ai/skills/`: workflow skills shipped by agent-copier-template (e.g.
  `bootstrap-ai-docs`).

## Source-of-Truth Order

When sources disagree, use this order and reconcile stale documents in the same change:

1. Code and automated tests define current executable behavior.
2. The relevant `feature.md` defines current intended feature behavior.
3. Accepted ADRs define the rationale and constraints of durable decisions.
4. `docs/architecture.md` defines the cross-feature overview and project-wide
   conventions.
5. `history.md` preserves non-normative historical context.

Keep current normative behavior in `feature.md`; keep historical records in
`history.md`.

## Feature Folder Convention

Each feature folder contains:

- `feature.md`: current normative state.
- `SKILL.md`: instructions the agent follows when changing the feature.
- `history.md`: append-only prompt log, implementation summaries, and verification
  results.
- `adr/`: feature-scoped ADRs.

Each feature is made discoverable as a skill by symlinking its folder into
`.agents/skills/` (Codex / Agent Skills) and `.claude/skills/` (Claude Code). `scripts/new-feature.sh` does this; the filename must
be `SKILL.md` (uppercase).

## ADR Convention

Use an ADR when a choice has durable consequences: runtime/framework/library/storage
choices, data-model or API-contract decisions, security or privacy decisions,
cross-feature abstractions, or significant tradeoffs. Copy `adr/template.md` from the
target folder; each ADR records Title, Status, Date, Context, Decision, Consequences,
and Alternatives Considered.

ADRs live in one of two places, depending on scope:

- `docs/adr/`: decisions that span multiple features or the whole project.
- `features/<feature-slug>/adr/`: decisions confined to that feature.

Numbering is independent per folder; each folder starts at `0001`. Never rewrite an
accepted ADR: supersede it with a new one and update the old one's Status to
"Superseded by NNNN".

## Naming Conventions

- Feature folders use kebab-case, e.g. `features/user-onboarding/`.
- ADR files use a four-digit prefix and kebab-case title, e.g.
  `0001-use-celery-for-tasks.md`.

## When to Ask

Ask before implementing when product intent is ambiguous, when a change needs a major
technology or data-model choice not already covered by `docs/architecture.md` or an ADR,
or when the request conflicts with existing vision, architecture, or feature documents.
