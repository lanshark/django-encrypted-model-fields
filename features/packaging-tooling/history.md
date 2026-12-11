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

## Consolidated Implementation Notes

- Note important implementation details here after code is generated.

## Consolidated Verification Notes

- Record commands, checks, or manual verification here.
