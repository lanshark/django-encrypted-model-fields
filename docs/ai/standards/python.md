# Python Style

<!--
  Managed by agent-copier-template. Override project-specific rules in AGENTS.md.
-->

## General

- Use 4 spaces for indentation.
- Limit lines to 120 characters.
- Use double quotes for strings and docstrings, unless single quotes are required.
- Use f-strings for string interpolation.
- Use type hints for all function arguments and return values where possible.
- Use snake_case for function and variable names; PascalCase for class names.
- Include a docstring for public functions and classes, in Google style.
- Use explicit imports; avoid wildcard imports.
- Place standard library imports first, then third-party, then local imports,
  separated by blank lines (isort ordering).
- Avoid unnecessary `else`/`elif` after `return` or `raise`.
- Use logging instead of print statements.
- Use `is None` / `is not None` for None checks.
- Use `if x:` and `if not x:` for truthy checks, unless explicit comparison is needed.

## YAML

- Use double quotes for strings, unless single quotes are required (e.g. the string
  itself contains a double quote).
- Indent with 4 spaces: sequences are indented under their parent key, and keys inside
  a list item align 2 spaces after the dash.
