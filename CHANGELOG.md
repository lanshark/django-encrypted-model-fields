# django-encrypted-model-field Changelog

- 1.2.0 - Python 3.11 to 3.15
  - Upgrading from 1.1.0: Python 3.11 or later is required; on Python
    3.10, 1.1.0 is the last version you can install. Nothing else
    changes: no new migrations are needed, and the stored format,
    settings, and public API are unchanged.
  - Drop Python 3.10, which reached end of life in October 2026. Python
    3.11 or later is now required.
  - Add Python 3.15 support, with Django 6.1 (the first Django release
    that supports it).

- 1.1.0 - Exact-match search, binary field, admin masking, type hints
  - Upgrading from 1.0.0: nothing changes unless you use the new
    features; no new migrations are needed, and the stored format is
    unchanged.
  - New:
    - `EncryptedSearchIndex(source="field")` makes `exact` and `in`
      lookups work on an encrypted field: `filter(email="x")`,
      `email__in=[...]`, `exclude()`, `get_or_create()`, and admin
      `search_fields = ["email__exact"]`. It stores an HMAC-SHA256 hash
      of the value in its own column, so it can be indexed and made
      `unique`. Other lookups still raise `FieldError`. Not available on
      Boolean, Float, or JSON fields. See "Searching for an exact value"
      in the README, including what an index reveals.
    - The `FIELD_ENCRYPTION_SEARCH_KEY` setting holds the key for search
      indexes, separate from `FIELD_ENCRYPTION_KEY`; a list of keys
      allows changing it gradually.
      `manage.py generate_encryption_key --search` prints a new one.
    - `manage.py rebuild_search_indexes` fills in or recomputes index
      values from the stored encrypted values, in batches, without
      calling `save()`; `--dry-run` reports out-of-date values. Run it
      after adding an index to a table with rows, changing the search
      key, or renaming a model or field.
    - `EncryptedBinaryField` stores `bytes`, encrypted, and loads them as
      `bytes` on every database. Unencrypted stored values always raise
      `DecryptionError`, even with `FIELD_ENCRYPTION_ALLOW_PLAINTEXT`;
      convert an existing `BinaryField` with a data migration (see the
      README).
    - `encrypted_model_fields.admin.MaskedFieldsAdminMixin` masks chosen
      fields in the admin (`masked_fields = {"ssn": 4}` shows
      `****6789`): in the change list, and read-only in the change form.
      `can_view_unmasked()` shows full values to chosen users, `mask()`
      masks a value for your own display code, and system check error
      `encrypted_model_fields.E004` reports invalid settings. See
      "Masking Values in the Admin" in the README.
    - Type hints: the package ships `py.typed` and is checked with mypy
      and django-stubs in strict mode. With the django-stubs plugin,
      model attributes of encrypted fields get their Python types,
      including `null=True` (for example `datetime.date | None`), and
      `EncryptedBinaryField` values are `bytes`. See "Type Checking" in
      the README.
    - System check errors `encrypted_model_fields.E001` (the index's
      source isn't an encrypted field), `E002` (unsupported source type),
      and `E003` (missing or invalid search key). The `W001` warning for
      `unique=True` on an encrypted field now suggests a search index.

- 1.0.0 - Stable public API, new field types, key rotation command
  - Upgrading from 0.8.0: no code changes, data migration, or new
    migrations are needed, and the stored format is unchanged. Two things
    that used to pass now raise errors (see Fixes): saving expressions
    such as `Lower()` to an encrypted field raises `FieldError`, and an
    invalid `EncryptedBooleanField` value raises `ValidationError` on
    save. From this release the public API follows semantic versioning;
    see "Public API and Stability" in the README.
  - Fixes:
    - Saving an expression to an encrypted field stored the encrypted
      text of the expression instead of the value: `bulk_update()`
      stored `"CASE WHEN ..."`, `update()`, `create()`, or `save()` with
      `Value("x")` stored `"Value('x')"`, and `update(a=F("b"))` stored
      `"Col(...)"`. (In 0.8.0, `bulk_update()` of integer and date fields
      raised `TypeError` instead.) These now store the value.
      Expressions the database would have to encrypt, such as `Lower()`
      or `F()` to an unencrypted field, raise `FieldError`.
      **Check your data** if you used these with 0.8.0 or earlier: the
      affected values load as that text (for example `"CASE WHEN ..."`
      or `"Value('x')"`) or fail to load, and the original values can't
      be recovered from the database. Write them again from another
      source.
    - `EncryptedBooleanField` prepares values like `BooleanField` before
      saving, so an invalid value raises `ValidationError` on save instead
      of being stored and failing when loaded.
  - New:
    - The public API and the versioning policy are documented in the
      README ("Public API and Stability"), and
      `encrypted_model_fields.fields.__all__` lists the public names.
    - `manage.py rotate_encryption_keys` re-encrypts every stored
      encrypted value with the first key in `FIELD_ENCRYPTION_KEY`, so an
      old key can be removed. It works on the stored values, in batches,
      without calling `save()`, and doesn't overwrite rows changed while
      it runs. With `FIELD_ENCRYPTION_ALLOW_PLAINTEXT = True` it also
      encrypts plaintext values, finishing a migration from unencrypted
      columns. See "Rotating keys" in the README.
  - New fields:
    - `EncryptedDecimalField`, `EncryptedFloatField`,
      `EncryptedUUIDField`, `EncryptedURLField`, `EncryptedTimeField`,
      and `EncryptedPositiveBigIntegerField`. Decimal values are rounded
      to `decimal_places` when saved, as a `DecimalField` column does.
    - `EncryptedJSONField`, stored as JSON text with the field's encoder
      and decoder; it works on databases without JSON support.
  - Packaging and development:
    - Add a contributing guide (`CONTRIBUTING.md`), a security policy
      (`SECURITY.md`) with private vulnerability reporting through
      GitHub, issue templates, and a pull request template.
    - Update the copyright years in `LICENSE`.
    - Add a code of conduct (Contributor Covenant 2.1).
    - A weekly workflow opens a pull request when a pre-commit hook has a
      new release.
    - Releases on PyPI carry attestations (signed provenance linking each
      file to this repository's publish workflow). The upload now uses the
      PyPA publish action instead of `uv publish`.

- 0.8.0 - CI on SQLite, PostgreSQL, and MySQL; PyPI publishing
  - Upgrading from PyPI: 0.7.0 was released on GitHub only, so this is
    the first PyPI release since 0.6.5. Read the 0.7.0 breaking changes
    below before upgrading.
  - Changes:
    - Encrypted integer fields validate against Django's standard range
      for their type on every database (for example -32768 to 32767 for
      `EncryptedSmallIntegerField`), instead of asking the default
      database connection. Before, SQLite allowed any 64-bit value and
      MySQL allowed the larger unsigned range for positive fields, so
      forms and `full_clean()` there may now reject values they used to
      accept. Saving and reading existing data are not affected.
  - Fixes:
    - Saving an encrypted integer field on PostgreSQL with psycopg 3 no
      longer raises `KeyError: 'TextField'`. Stored values are unchanged
      on every database.
  - Packaging and development:
    - GitHub Actions CI runs pre-commit and the tests on every supported
      Python and Django combination (SQLite), on the lowest supported
      versions, and on PostgreSQL 14 and 18 and MySQL 8.0 and 8.4.
    - Releases are published to PyPI from GitHub releases with trusted
      publishing, after maintainer approval; the built wheel is tested
      before upload.
    - Tests run with pytest, pytest-django, and pytest-cov. The test app
      can use PostgreSQL or MySQL (`DB_BACKEND`, with the `postgres` and
      `mysql` dependency groups).
    - Dependabot proposes updates for GitHub Actions and dependencies.
    - Removed `tox.ini` and the broken `.coveragerc`.

- 0.7.0 - Correctness fixes, fail-loud behavior, modern packaging
  - Breaking changes:
    - Require Python 3.10+ and Django 5.2+ (`Django>=5.2,<7`) and
      cryptography 42+. Drop support for older Python and Django versions.
    - A stored value that can't be decrypted now raises
      `encrypted_model_fields.fields.DecryptionError` instead of returning
      the ciphertext as the value. The message names the field, never the
      value.
    - Columns that still hold unencrypted data need the new
      `FIELD_ENCRYPTION_ALLOW_PLAINTEXT = True` setting while they are
      migrated (see the README).
    - Lookups other than `isnull` on encrypted fields (`filter`, `exclude`,
      `__icontains`, `__in`, transforms such as `__year`, admin
      `search_fields`) now raise `FieldError` instead of silently matching
      nothing. Replace `filter(field=None)` with `field__isnull=True`.
    - Values are decrypted only when loaded from the database; `to_python`
      no longer decrypts. Fixtures that contain ciphertext no longer load
      (`dumpdata` writes plaintext, so normal fixtures are unaffected).
    - Assigning `encrypted_model_fields.fields.CRYPTER` no longer changes
      the key; use `FIELD_ENCRYPTION_KEY` (or `override_settings` in tests).
    - Remove `calc_encrypted_length()` and the empty
      `encrypted_model_fields.settings` module.
  - Fixes:
    - `EncryptedDateTimeField` no longer shifts values by the UTC offset on
      SQLite and MySQL when `TIME_ZONE` is not UTC. Datetimes are now stored
      as ISO 8601 with their offset; existing rows read correctly without a
      data migration.
    - Saving a record after a failed decryption can no longer encrypt the
      ciphertext a second time.
    - The key is read on first use instead of at import:
      `generate_encryption_key` works in projects that already use the
      fields, and `override_settings(FIELD_ENCRYPTION_KEY=...)` works.
  - New:
    - System checks warn about `unique=True` (`encrypted_model_fields.W001`),
      `db_index=True` (`W002`), and `primary_key=True` (`W003`) on encrypted
      fields.
    - README sections on querying, decryption errors, plaintext migration,
      and key rotation.
  - Packaging and development:
    - Build with uv and `uv_build` using standard `[project]` metadata; the
      version is declared only in `pyproject.toml`.
    - Tests are no longer shipped in the wheel.
    - ruff and pre-commit replace flake8; the defunct Travis configuration
      is removed.
    - Add the document-first AI development workflow (`AGENTS.md`,
      `docs/`, `features/`).
- 0.6.5 - RE-Correct links to repository and homepage
  - Move back to Github, update with Claude Code
- 0.6.4 - Correct links to repository and homepage
- 0.6.3 - Converted to poetry for build system
- 0.6.2 - Bump support to any python \< 4
  - Make Generating an Encryption Key more prominent
- 0.6.1 - Add Support for Python up to 3.11
- 0.6.0 - Major Update
  - Drop Python 2 Support
  - Drop support for Django \< 2.2
  - Add support for Django 2.2, 3.0, 3.1, and 3.2
  - Drop support for Python \< 3.6
  - Add Support for Python 3.6, 3.7, 3.8, and 3.9
  - Move travis-ci testing to gitlab
  - Remove Support for EncryptedNullBooleanField (deprecated by
    Django 4.0)
  - Update Test App to Django 2.2 standard
  - Include 2 of Oleg Pesok's fixes: for Timezone-aware datetimes,
    and the cached validator crash
- 0.5.8 - Move to GITLAB repository
- 0.5.7 - rearrange requirements and update dependencies
  - fix issue with output of generate_encryption_key command
  - define default value for FIELD_ENCRYPTION_KEY
  - restore support for Django 1.9, 1.10, and 1.11
- 0.5.6 - Fixed issue with generating encryption keys (thanks Dave
  Alan)
  - dropped support for Django 1.8, 1.9 and 1.10
  - fix classifier to include Django 2.0
- 0.5.5 - Fixed README
- 0.5.4 - drop python 3.4 support
  - add django 2.0 support
  - expand testing to cover python 2.7, 3.5 and 3.6 for django 1.9,
    1.10, 1.11 and 2.0
  - fix broken test
- 0.5.3 - Fork from foundertherapy/django-cryptographic-fields
  - update dependencies
  - convert to run under python 3.x
  - rename package so it can be uploaded to pypi
  - add support for tox/travis-ci testing
