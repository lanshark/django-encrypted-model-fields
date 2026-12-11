## Summary

<!-- What does this pull request change, and why? -->

## Related Issues

<!-- "Fixes #123" closes the issue when this is merged; "Related to #123" only links it. -->

## Type of Change

- [ ] Bug fix
- [ ] New feature
- [ ] Breaking change (existing code, settings, or behavior must change)
- [ ] Documentation
- [ ] CI, packaging, or tooling
- [ ] Dependency update
- [ ] Refactoring (no behavior change)

## Stored Data and Compatibility

- [ ] Existing stored values are read and written exactly as before
- [ ] This changes how values are stored, encrypted, or decrypted (explain below,
      including what existing projects must do)
- [ ] This changes settings, queries, or validation in a way users may notice

<!-- Upgrade guidance, if any: -->

## Testing

- [ ] `uv run pytest` passes
- [ ] `uv run pre-commit run --all-files` passes
- [ ] Tested on PostgreSQL and/or MySQL locally, if the change depends on the
      database (CI runs SQLite, PostgreSQL, and MySQL)
- [ ] New or changed behavior has tests

## Documentation

- [ ] `CHANGELOG.md` updated
- [ ] `README.md` updated, if user-facing behavior or settings changed
- [ ] `features/<feature>/feature.md` updated, if requirements changed
- [ ] ADR added in `docs/adr/` or `features/<feature>/adr/`, for a durable decision
- [ ] No documentation needed

## Notes for Reviewers

<!-- Anything that needs special attention. -->
