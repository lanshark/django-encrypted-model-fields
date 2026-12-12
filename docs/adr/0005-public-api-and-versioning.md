# ADR 0005: Public API and Versioning from 1.0.0

## Status

Accepted. Type hints are part of the public API from 1.1.0; see
`0006-ship-type-hints.md` for what may change in minor releases.

## Date

2026-12-11

## Context

1.0.0 is the first release that promises stability (`docs/vision.md`). Until now nothing
said which names, settings, and behaviors users can rely on. The package exposes:

- `encrypted_model_fields.fields`: the field classes, `DecryptionError`,
  `get_crypter()`, `encrypt_str()`, `decrypt_str()`, `parse_key()`, the module
  attribute `CRYPTER`, and the base classes `EncryptedMixin` and
  `EncryptedNumberMixin` with underscore hooks (`_to_db_plaintext` and others);
- `encrypted_model_fields.__version__`;
- the settings `FIELD_ENCRYPTION_KEY` and `FIELD_ENCRYPTION_ALLOW_PLAINTEXT`;
- the system checks `encrypted_model_fields.W001` to `W003`;
- the `generate_encryption_key` and `rotate_encryption_keys` management commands.

Users' migrations import the field classes by path, and their databases hold values in
the package's stored format, so both outlive any one release.

## Decision

The public API, which changes incompatibly only in a new major version:

- The field classes in `encrypted_model_fields.fields`, at that import path, with
  their arguments and behavior as documented.
- `DecryptionError`, `encrypt_str()`, and `decrypt_str()`.
- `encrypted_model_fields.__version__`.
- The settings `FIELD_ENCRYPTION_KEY` and `FIELD_ENCRYPTION_ALLOW_PLAINTEXT`.
- The system check IDs `encrypted_model_fields.W001`, `W002`, and `W003`.
- The management commands, their arguments and options, and their exit status (not
  the wording of their output).
- The query and expression rules: only `isnull` lookups, and the expressions accepted
  when saving.
- The stored format: values written by any 1.x release can be read by every later
  1.x release.

`get_crypter()`, `parse_key()`, and `CRYPTER` keep working throughout 1.x but are
documented as kept for compatibility and not recommended for new code. No deprecation
warning is added now.

Not public, and free to change in any release: `EncryptedMixin`,
`EncryptedNumberMixin`, every name starting with an underscore, and the management
command classes. `isinstance()` checks against `EncryptedMixin` work, but subclassing
it to build other encrypted fields is not supported in 1.x.

`fields.py` lists the public names in `__all__`, and a test fails if one of them is
removed.

Versioning follows semantic versioning:

- Patch releases fix bugs. Minor releases add features. Incompatible changes to the
  public API wait for a major release, and a name is removed only after at least one
  minor release has emitted a `DeprecationWarning` for it.
- Support for a Python or Django version is dropped only after it reaches its
  upstream end of life. That may happen in a minor release and is always listed in
  the CHANGELOG.
- A bug fix may change behavior that contradicts the documentation; the CHANGELOG
  says so.

## Consequences

- Users can upgrade within 1.x without code or data changes, and know what to check
  when a major release arrives.
- Internals (the save and load hooks, the mixins) stay free to change, as they did for
  the 1.0.0 field types and expression handling.
- Users who built custom encrypted fields on `EncryptedMixin` have no stability
  promise. A supported extension point can be added later in a minor release.
- The README must keep the public API section current when the API grows.

## Alternatives Considered

- Make `EncryptedMixin` public: it would freeze hooks that changed twice in the 1.0.0
  work.
- Deprecate `get_crypter()`, `parse_key()`, and `CRYPTER` now with warnings: they are
  harmless and may be in use; warnings can come in a later minor release if needed.
- Document the API in a separate file: PyPI shows only the README.
