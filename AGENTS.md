# AGENTS.md

Instructions for AI coding agents working in django-encrypted-model-fields.

## Required Reading

Before changing code or shipped behavior, read and follow
`docs/ai/workflow.md`. It defines the working principles, the document-first
workflow, the source-of-truth order, and when to ask.
Also follow the style rules in `docs/ai/standards/python.md`.

## Project-Specific Instructions

Add instructions that apply only to this project below this line: environment
setup, module invariants, commands not covered by `docs/ai/workflow.md`. Keep
generic workflow rules in `docs/ai/workflow.md`, which `copier update` maintains.

Subdirectories may add their own `AGENTS.md` with module-specific invariants;
those layer on top of this file.
