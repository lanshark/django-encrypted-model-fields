# Feature History: AI-Driven Development Workflow

This append-only record preserves prompts, implementation summaries, and verification
results. Current normative behavior remains in `feature.md`.

## Prompt and Implementation History

### 2026-12-10 - Adopt agent-copier-template

Prompt:

> Applied agent-copier-template to django-encrypted-model-fields to adopt the document-first AI
> development workflow.

Intent:

- Add the shared agent workflow (`docs/ai/workflow.md`), project documents, feature
  template, and skill discovery for Claude Code and Codex.

Affected documents:

- `AGENTS.md`
- `CLAUDE.md`
- `docs/ai/workflow.md`
- `docs/vision.md`
- `docs/architecture.md`
- `docs/adr/template.md`
- `features/_template/`
- `features/ai-driven-development/`

Implementation summary:

- Scaffolded by `copier copy` from agent-copier-template. Answers are recorded in
  `.copier-answers.agents.yml`.

Verification:

- Pending: run the `bootstrap-ai-docs` skill to draft `docs/vision.md` and
  `docs/architecture.md`, and confirm `AGENTS.md` points to `docs/ai/workflow.md`.

### 2026-12-10 - Bootstrap vision and architecture drafts

Prompt:

> Run the bootstrap-ai-docs skill to draft docs/vision.md and docs/architecture.md.

Intent:

- Replace the template skeletons with drafts based on the existing code, README, and
  packaging, for maintainer review.

Affected documents:

- `docs/vision.md`
- `docs/architecture.md`

Implementation summary:

- Confirmed that `AGENTS.md` requires reading `docs/ai/workflow.md` and that
  `CLAUDE.md` imports `@AGENTS.md`, `@docs/ai/workflow.md`, and the Python standard.
  No linking was needed.
- `docs/vision.md`: described the product from the README; scope taken from the
  field classes in the code; goals and success criteria left as proposals; open
  questions on supported versions, decryption-failure behavior, lookups, new field
  types, and re-encryption tooling.
- `docs/architecture.md`: system overview (key handling, module-level `CRYPTER`,
  `EncryptedMixin` hooks, concrete fields, integer validators, management command),
  data flow, repository layout, conventions (build, test, lint, configuration,
  schema, CI), and open questions. Two behaviors there were confirmed earlier with a
  scratch probe: datetime offset shift and double encryption after a failed decrypt.
- Validation commands were already set at copy time (`python manage.py test`,
  `flake8 encrypted_model_fields testapp`); no change was proposed.
- Retroactive project ADRs proposed to the maintainer, none written yet: Fernet and
  MultiFernet via `cryptography`; key supplied by a Django setting; all encrypted
  values stored as text columns; Poetry build backend.

Verification:

- Documentation only; no code changed. Drafts are awaiting maintainer review.

### 2026-12-10 - Resolve open product and architecture questions

Prompt:

> Interview me about the open questions, and update the documentation as answers are
> given.

Intent:

- Turn the open questions in the bootstrap drafts into recorded decisions.

Affected documents:

- `docs/vision.md`
- `docs/architecture.md`

Implementation summary:

- Product decisions (`docs/vision.md`): support Django 5.2+ on Python 3.10+;
  decryption failures raise, with opt-in plaintext pass-through; non-`isnull`
  lookups raise, plus a system check for `unique`/`db_index`/`primary_key`; add
  Decimal, Float, JSON, UUID, URL, Time, and PositiveBigInteger fields; add a
  key-rotation re-encryption command; searchable encryption (HMAC blind index) is a
  future roadmap item. Goals and success criteria accepted as drafted.
- Architecture decisions (`docs/architecture.md`, "Decided Changes"): lazy crypter
  rebuilt on `setting_changed`; decrypt only in `from_db_value`; read naive stored
  datetimes as UTC and store ISO strings with the offset; GitHub Actions CI against
  SQLite, PostgreSQL, and MySQL; fixed integer ranges; remove dead code and stale
  files and correct the README; pytest + pytest-django; ruff + pre-commit.
- No open questions remain in either document. Nothing has been implemented yet.

Verification:

- Documentation only; no code changed.

## Consolidated Implementation Notes

- Generic workflow rules live in `docs/ai/workflow.md` (managed by
  agent-copier-template); project-specific rules live in `AGENTS.md`.
- New features are scaffolded with `scripts/new-feature.sh <slug>`.

## Consolidated Verification Notes

- None yet.
