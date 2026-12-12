# Django Encrypted Model Fields

## About

This is a fork of
<https://github.com/foundertherapy/django-cryptographic-fields>. It has
been renamed, and updated to properly support Python3 and latest
versions of Django.

`django-encrypted-model-fields` is set of fields that wrap standard
Django fields with encryption provided by the python cryptography
library. These fields are much more compatible with a 12-factor design
since they take their encryption key from the settings file instead of a
file on disk used by `keyczar`.

While keyczar is an excellent tool to use for encryption, it's not
compatible with Python 3, and it requires, for hosts like Heroku, that
you either check your key file into your git repository for deployment,
or implement manual post-deployment processing to write the key stored
in an environment variable into a file that keyczar can read.

## Generating an Encryption Key

There is a Django management command `generate_encryption_key` provided
with the `encrypted_model_fields` library. Use this command to generate
a new encryption key to set as `settings.FIELD_ENCRYPTION_KEY`:

    ./manage.py generate_encryption_key

Running this command will print an encryption key to the terminal, which
can be configured in your environment or settings file.

The command works in any project, including one whose models already use
encrypted fields: the key is read from settings the first time a value is
encrypted or decrypted, not when `encrypted_model_fields` is imported.

## Getting Started

Requires Python 3.10+ and Django 5.2 or later.

    pip install django-encrypted-model-fields

Add "encrypted_model_fields" to your INSTALLED_APPS setting like this:

    INSTALLED_APPS = (
        ...
        'encrypted_model_fields',
    )

`django-encrypted-model-fields` expects the encryption key to be
specified using `FIELD_ENCRYPTION_KEY` in your project's `settings.py`
file. For example, to load it from the local environment:

    import os

    FIELD_ENCRYPTION_KEY = os.environ.get('FIELD_ENCRYPTION_KEY', '')

To use an encrypted field in a Django model, use one of the fields from
the `encrypted_model_fields` module:

    from encrypted_model_fields.fields import EncryptedCharField

    class EncryptedFieldModel(models.Model):
        encrypted_char_field = EncryptedCharField(max_length=100)

Every encrypted field is stored in a text column, whatever its Python
type, because the encrypted form is much longer than the value. On fields
that take `max_length`, such as `EncryptedCharField(max_length=3)`, it
limits the value in model and form validation only. It doesn't size the
database column, and changing it doesn't create a migration.

Available fields: `EncryptedCharField`, `EncryptedTextField`,
`EncryptedEmailField`, `EncryptedURLField`, `EncryptedUUIDField`,
`EncryptedDateField`, `EncryptedDateTimeField`, `EncryptedTimeField`,
`EncryptedBooleanField`, `EncryptedIntegerField`,
`EncryptedPositiveIntegerField`, `EncryptedSmallIntegerField`,
`EncryptedPositiveSmallIntegerField`, `EncryptedBigIntegerField`,
`EncryptedPositiveBigIntegerField`, `EncryptedDecimalField`,
`EncryptedFloatField`, and `EncryptedJSONField`.

`EncryptedDecimalField` stores values rounded to its `decimal_places`, so
they load exactly as a plain `DecimalField` returns them: with
`decimal_places=2`, `Decimal("1.5")` loads as `Decimal("1.50")`. A value
with more digits than `max_digits` allows raises
`decimal.InvalidOperation` on save; model and form validation report it
first.

`EncryptedJSONField` stores its value as JSON text, using the field's
`encoder` and `decoder` arguments as `JSONField` does; pass
`encoder=DjangoJSONEncoder` to store dates and `Decimal` values. `None`
is stored as SQL NULL. Key lookups such as `data__key` are not
available, and the database does not need JSON support.

### Rotating keys

`FIELD_ENCRYPTION_KEY` can also be a list of keys. The first key encrypts
new values, and every key can decrypt:

    FIELD_ENCRYPTION_KEY = [NEW_KEY, OLD_KEY]

To replace a key:

1. Generate a new key with `python manage.py generate_encryption_key`,
   put it first in `FIELD_ENCRYPTION_KEY`, keep the old key after it, and
   deploy. New values are now encrypted with the new key.
2. Re-encrypt the stored values:

       python manage.py rotate_encryption_keys

3. Remove the old key from `FIELD_ENCRYPTION_KEY` and deploy.

`rotate_encryption_keys` re-encrypts the stored values directly. It
doesn't call `save()`, send signals, or change `auto_now` fields, and it
can run while the application is writing: a row that changes during the
run is left alone, since it was saved with the new key. Running it again
only re-encrypts values that still need it. It prints counts for each
model and field. Options:

- `app_label` or `app_label.ModelName` arguments limit it to those apps
  or models;
- `--dry-run` counts the values that would change, without writing;
- `--batch-size N` sets how many rows are read and written per
  transaction (default 1000);
- `--database ALIAS` selects the database.

If a value can't be decrypted with any configured key, it is left
unchanged and its primary key is listed, and the command exits with an
error after processing everything else. Don't remove the old key until a
run finishes without errors.

## Querying Encrypted Fields

Encrypting the same value twice gives different results, so the database
can't compare encrypted values. Only the `isnull` lookup is supported:

    EncryptedFieldModel.objects.filter(encrypted_char_field__isnull=True)

Any other lookup or transform on an encrypted field (`filter(field="x")`,
`__icontains`, `__in`, `__year`, `exclude(field="x")`, and so on) raises
`django.core.exceptions.FieldError`. This includes `filter(field=None)`;
use `field__isnull=True` instead. Don't list encrypted fields in admin
`search_fields`, `list_filter`, or `date_hierarchy`.

Ordering by an encrypted field is not supported either. It doesn't raise
an error, but the order is meaningless.

`manage.py check` warns when an encrypted field sets `unique=True`
(`encrypted_model_fields.W001`), `db_index=True` (`W002`), or
`primary_key=True` (`W003`), since none of these can work on encrypted
values.

### Saving expressions

The database can't encrypt, so encrypted fields accept only expressions
whose values are already encrypted, or can be encrypted in Python:

- `Value("x")`, in `create()`, `update()`, or `save()`;
- `F("other_field")`, when the other field is also encrypted (the stored
  token is copied);
- `bulk_update()`.

Other expressions, such as `F()` to an unencrypted field, `Lower()`,
`Concat()`, or a subquery, raise `FieldError`.

## Decryption Errors

When a stored value can't be decrypted with any key in
`FIELD_ENCRYPTION_KEY`, loading the record raises
`encrypted_model_fields.fields.DecryptionError`. The message names the
model and field, but never includes the stored value. This usually means
a key was removed from `FIELD_ENCRYPTION_KEY` too early during rotation,
or the wrong key is configured.

### Migrating existing plaintext columns

If you switch an existing column that holds unencrypted data to an
encrypted field, set:

    FIELD_ENCRYPTION_ALLOW_PLAINTEXT = True

With this setting, stored values that are not encrypted are returned as
they are, and are encrypted the next time each record is saved. To
encrypt them all at once, run `python manage.py rotate_encryption_keys`
while the setting is on (it reports them as "plaintext encrypted"), then
remove the setting. Values that *are* encrypted
but can't be decrypted still raise `DecryptionError`, so a wrong key
can't cause data to be encrypted twice.

## Public API and Stability

From 1.0.0, the package follows [semantic versioning](https://semver.org/).
These are the public API, and change incompatibly only in a new major
version:

- the field classes in `encrypted_model_fields.fields`, at that import
  path (your migrations refer to it), with their documented arguments
  and behavior;
- `encrypted_model_fields.fields.DecryptionError`, and `encrypt_str()`
  and `decrypt_str()` for encrypting and decrypting a string with the
  configured keys;
- `encrypted_model_fields.__version__`;
- the settings `FIELD_ENCRYPTION_KEY` and
  `FIELD_ENCRYPTION_ALLOW_PLAINTEXT`;
- the system check IDs `encrypted_model_fields.W001`, `W002`, and `W003`;
- the `generate_encryption_key` and `rotate_encryption_keys` commands:
  their arguments, options, and exit status, but not the wording of
  their output;
- the rules for querying encrypted fields and saving expressions to them
  (see above);
- the stored format: values written by any 1.x release can be read by
  every later 1.x release.

`get_crypter()`, `parse_key()`, and `CRYPTER` in
`encrypted_model_fields.fields` keep working throughout 1.x, but are
kept only for compatibility; use `encrypt_str()` and `decrypt_str()` in
new code.

Everything else is internal and may change in any release, including
`EncryptedMixin`, `EncryptedNumberMixin`, and names that start with an
underscore. Checking `isinstance(field, EncryptedMixin)` works, but
building your own encrypted field on it isn't supported.

What each kind of release can change:

- **Patch releases** (1.0.x) fix bugs.
- **Minor releases** (1.x.0) add features. They may drop support for a
  Python or Django version, but only after it reaches its end of life
  upstream, and the CHANGELOG lists it.
- **Major releases** (2.0.0) may change or remove public API. A name is
  removed only after at least one minor release has warned about it with
  a `DeprecationWarning`.

A bug fix may change behavior that didn't match this documentation; the
CHANGELOG notes it.

## Updating from 0.6.5 or Earlier

Version 0.7.0 made silent failures into errors, so code that worked with
0.6.5 can now raise. 0.7.0 was released on GitHub only; PyPI users get
these changes when they upgrade from 0.6.5 to 0.8.0 or later. Before
upgrading:

1. **Check your versions.** 0.7.0 and later need Python 3.10+, Django
   5.2+, and cryptography 42+.
2. **Find unencrypted data.** If any encrypted field's column still holds
   plaintext (for example, a column you switched to an encrypted field
   without re-saving every row), loading those rows now raises
   `DecryptionError` instead of returning the stored text. Set
   `FIELD_ENCRYPTION_ALLOW_PLAINTEXT = True` until they are re-saved; see
   [Migrating existing plaintext columns](#migrating-existing-plaintext-columns).
3. **Check your keys.** A value that can't be decrypted with any key in
   `FIELD_ENCRYPTION_KEY` now raises `DecryptionError` instead of being
   returned as ciphertext. Keep every key that encrypted existing rows in
   the list; see [Rotating keys](#rotating-keys).
4. **Remove queries on encrypted fields.** Lookups other than `isnull`
   (`filter`, `exclude`, `__icontains`, `__in`, transforms such as
   `__year`) now raise `FieldError` instead of silently matching nothing.
   Replace `filter(field=None)` with `filter(field__isnull=True)`, and
   remove encrypted fields from admin `search_fields`, `list_filter`, and
   `date_hierarchy`. See [Querying Encrypted Fields](#querying-encrypted-fields).
5. **Run `manage.py check`.** It now warns about `unique=True`,
   `db_index=True`, and `primary_key=True` on encrypted fields, which
   can't work on encrypted values.
6. **Check fixtures.** Values are decrypted only when loaded from the
   database, so fixtures that contain ciphertext no longer load. Fixtures
   made with `dumpdata` contain plaintext and are unaffected.
7. **Update code that uses removed or changed internals:**
   - Setting `encrypted_model_fields.fields.CRYPTER` no longer changes
     the key. Set `FIELD_ENCRYPTION_KEY` instead, or use
     `override_settings(FIELD_ENCRYPTION_KEY=...)` in tests.
   - `calc_encrypted_length()` and the empty
     `encrypted_model_fields.settings` module are removed.

No data migration is needed. In particular, `EncryptedDateTimeField`
values written by 0.6.5 on SQLite or MySQL read correctly; values saved
from 0.7.0 on include their UTC offset.

Upgrading to 0.8.0 also makes encrypted integer fields validate against
the same range on every database. On SQLite and MySQL, forms and
`full_clean()` may reject values they used to accept (see the
[CHANGELOG](https://github.com/lanshark/django-encrypted-model-fields/blob/main/CHANGELOG.md)).

## Development

See [CONTRIBUTING.md](https://github.com/lanshark/django-encrypted-model-fields/blob/main/CONTRIBUTING.md)
for how to propose changes,
[SECURITY.md](https://github.com/lanshark/django-encrypted-model-fields/blob/main/SECURITY.md)
for reporting vulnerabilities privately, and the
[Code of Conduct](https://github.com/lanshark/django-encrypted-model-fields/blob/main/CODE_OF_CONDUCT.md)
that everyone taking part is expected to follow.

The project uses [uv](https://docs.astral.sh/uv/) and
[pre-commit](https://pre-commit.com/):

    uv sync                               # create .venv with the dev tools
    uv run pre-commit install             # run the checks on every commit
    uv run pytest                         # run the tests with coverage (SQLite)
    uv run pre-commit run --all-files     # lint, format, and other checks
    uv build                              # build the wheel and sdist

Add new files with `git add` before running pre-commit: it only checks
files that git tracks.

To run the tests against PostgreSQL or MySQL, set `DB_BACKEND` and the
connection variables (`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`,
`DB_PASSWORD`), and add the driver's dependency group. For example, with a
local PostgreSQL server:

    DB_BACKEND=postgres DB_PASSWORD=postgres uv run --group postgres pytest

`mysqlclient` (the `mysql` group) is built from source, so it needs the MySQL
or MariaDB client headers and `pkg-config` installed.

### Automated updates

Dependabot opens weekly pull requests for GitHub Actions and Python
dependencies. A weekly workflow (`pre-commit-autoupdate.yml`, also runnable
by hand from the Actions tab) runs `pre-commit autoupdate` and opens a pull
request when a hook has a new release.

That workflow needs a repository secret named `AUTOUPDATE_PAT`: a
fine-grained personal access token for this repository only, with
Contents and Pull requests set to read and write. Without it, the
workflow fails at the pull request step. A pull request opened with the
default `GITHUB_TOKEN` would not trigger CI, which is why a token is used.

### Releasing

1. Set the version in `pyproject.toml`, update `CHANGELOG.md`, and merge to
   `main`.
2. Create a GitHub release whose tag is the version, without a `v` prefix
   (for example `0.8.0`).
3. The Publish workflow checks the tag, builds the package, and tests the
   built wheel. The upload to PyPI waits for a maintainer to approve the
   `pypi` environment in the workflow run, and publishes attestations
   (signed provenance) with the files.

One-time setup, before the first release:

- On PyPI, add a trusted publisher to the project: owner `lanshark`,
  repository `django-encrypted-model-fields`, workflow `publish.yml`,
  environment `pypi`.
- On GitHub, create an environment named `pypi` (Settings, Environments) with
  the maintainers as required reviewers.
