---
name: bootstrap-ai-docs
description: Use once, right after agent-copier-template is applied to a project, to draft docs/vision.md and docs/architecture.md from the existing code and wire AGENTS.md/CLAUDE.md to the workflow. Also use when asked to "bootstrap", "adopt", or "backfill" the AI workflow documents.
---

# Bootstrap AI Docs Skill

Use this skill to bring a project that already has code onto the document-first
workflow in `docs/ai/workflow.md`. It produces drafts for the user to review; it does
not change application code.

## Steps

1. **Check the wiring.** Confirm `AGENTS.md` tells the agent to read
   `docs/ai/workflow.md`, and (for Claude Code) that `CLAUDE.md` imports `@AGENTS.md`
   and `@docs/ai/workflow.md`. If not, propose running `scripts/link-agent-docs.sh` or
   adding the lines by hand. Move any generic workflow rules already in an existing
   `AGENTS.md` that duplicate or contradict `docs/ai/workflow.md` into a proposal for
   the user; do not delete them unasked.
2. **Survey the code.** Read the README, build/packaging files, entry points, top-level
   directories, CI configuration, and tests. Note the language, frameworks, runtime,
   storage, external integrations, and how the project is built, tested, and deployed.
3. **Draft `docs/architecture.md`.** Fill in the System Overview, Repository Layout,
   and Conventions from what the code shows. Mark anything inferred rather than
   observed with "(inferred)", and list uncertainties under Open Architecture
   Questions.
4. **Draft `docs/vision.md`.** Only state what the README, docs, or code make evident.
   Leave product goals and success criteria as questions for the user rather than
   inventing them.
5. **Propose project-wide ADRs.** List durable decisions already embodied in the code
   (framework, database, deployment target, auth approach). Offer to record each as a
   retroactive ADR in `docs/adr/` with Status "Accepted" and a Context noting it
   predates the workflow. Write only the ones the user approves.
6. **Suggest validation commands.** If `docs/ai/workflow.md` has no validation
   commands, report the test/lint/type-check commands you found so the user can set
   them with `copier update --data test_cmd=...`.
7. **Record the work.** Append an entry to
   `features/ai-driven-development/history.md` summarizing what was drafted and what
   remains open.

## Guardrails

- Do not create feature folders for the whole codebase. Features are documented when
  first touched.
- Do not invent product scope, users, or goals.
- Present drafts for review before treating them as accepted.
