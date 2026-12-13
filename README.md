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

## Features

- Transparent encryption and decryption: models, querysets, and forms see
  ordinary Python values; the database stores a Fernet token in the
  field's own column.
- 19 field types: Char, Text, Email, URL, UUID, Boolean, Integer,
  SmallInteger, BigInteger, PositiveInteger, PositiveSmallInteger,
  PositiveBigInteger, Decimal, Float, Date, DateTime, Time, JSON, and
  Binary.
- Exact-match search through an optional `EncryptedSearchIndex` field
  that stores a keyed hash (HMAC-SHA256) in its own column: `exact` and
  `in` lookups, database indexes, and `unique=True`. Not available for
  Boolean, Float, or JSON fields.
- Key rotation: `FIELD_ENCRYPTION_KEY` accepts a list of keys
  (MultiFernet), and `manage.py rotate_encryption_keys` re-encrypts
  stored values with the first one.
- Opt-in masking of chosen fields in the Django admin, such as
  `****6789`.
- Type hints (`py.typed`), checked with mypy and django-stubs.

## Requirements

- Python 3.10 or later
- Django 5.2 or later (up to 6.x)
- cryptography 42 or later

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

With `--search`, it prints a key for `FIELD_ENCRYPTION_SEARCH_KEY` instead
(see "Searching for an exact value" below):

    ./manage.py generate_encryption_key --search

## Getting Started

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
`EncryptedFloatField`, `EncryptedJSONField`, and `EncryptedBinaryField`
(from 1.1.0).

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

`EncryptedBinaryField` stores `bytes`: save `bytes`, `bytearray`, or
`memoryview`, and it loads as `bytes` on every database (a plain
`BinaryField` returns `memoryview` on PostgreSQL). As with `BinaryField`,
it isn't editable in forms unless you pass `editable=True`, and
`max_length` limits the number of bytes. The whole value is encrypted in
memory, so it suits small binary values, not large files. To convert an
existing `BinaryField`, don't change its class: add an
`EncryptedBinaryField` next to it, copy the values in a data migration,
then remove the old field. `FIELD_ENCRYPTION_ALLOW_PLAINTEXT` doesn't
apply to binary fields (converting a binary column to text gives the
database's text form of the bytes, not the bytes), so an unencrypted
stored value always raises `DecryptionError`.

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
can't compare encrypted values. Unless the field has a search index (see
"Searching for an exact value" below), only the `isnull` lookup is
supported:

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
values. For unique values, use a search index with `unique=True`.

### Searching for an exact value

To find rows by an exact value, such as an email address or an account
number, add an `EncryptedSearchIndex` next to the encrypted field. The
index stores a keyed hash (HMAC-SHA256) of the value; equal values give
equal hashes, so the database can compare and index them while the value
itself stays encrypted.

1. Generate a search key and add it to your settings. It is separate from
   `FIELD_ENCRYPTION_KEY`; keep it as secret, and store it apart from the
   database:

       ./manage.py generate_encryption_key --search

       FIELD_ENCRYPTION_SEARCH_KEY = "..."

2. Add an index for each field you want to search, then run
   `makemigrations` and `migrate`:

       from encrypted_model_fields.fields import EncryptedEmailField, EncryptedSearchIndex

       class Customer(models.Model):
           email = EncryptedEmailField()
           email_index = EncryptedSearchIndex(source="email", unique=True)

3. If the table already has rows, fill in their index values:

       ./manage.py rebuild_search_indexes

Then `exact` and `in` lookups on the encrypted field use the index:

    Customer.objects.filter(email="alice@example.com")
    Customer.objects.get(email="alice@example.com")
    Customer.objects.filter(email__in=["alice@example.com", "bob@example.com"])
    Customer.objects.exclude(email="alice@example.com")
    Customer.objects.get_or_create(email="alice@example.com")

Search values are prepared as saved values are, so `filter(age="30")`
finds `30`, a Decimal is rounded to the field's `decimal_places`, and a
datetime matches the same moment in any time zone. `filter(email=None)`
finds rows where the field is NULL. Matching is case-sensitive, and every
other lookup (`iexact`, `contains`, `gt`, and so on) still raises
`FieldError`.

In the admin, use `search_fields = ["email__exact"]`; the `"=email"`
prefix means `iexact` and isn't supported. This works for text-based
fields (Char, Text, Email, URL) on every supported Django version. For
other types (integer, Decimal, date, datetime, time, UUID) it needs
Django 6.1 or later: earlier versions compare the field converted to
text, which is the encrypted value, so the search silently finds
nothing. On those versions, override `ModelAdmin.get_search_results()`
to filter with `field=value` instead.

`EncryptedSearchIndex` takes the usual field options. Its defaults are
`db_index=True`, `editable=False`, `blank=True`, and `null` copied from
the source field. With `unique=True`, the database enforces uniqueness
and model validation reports duplicates. The index can't be used on
`EncryptedBooleanField`, `EncryptedFloatField`, or `EncryptedJSONField`
(`encrypted_model_fields.E002`).

The index value is computed from the encrypted field whenever the record
is saved through `save()`, `create()`, `bulk_create()`,
`get_or_create()`, `update_or_create()`, or `loaddata`. These leave the
index out of date:

- `QuerySet.update()` of the encrypted field;
- `bulk_update()` or `save(update_fields=[...])` that list the encrypted
  field but not its index (list both);
- raw SQL.

`./manage.py rebuild_search_indexes --dry-run` reports out-of-date index
values without changing anything, and running it without `--dry-run`
repairs them. The command takes `app_label`, `app_label.Model`, or
`app_label.Model.field` labels, and `--batch-size` and `--database`, like
`rotate_encryption_keys`.

To change the search key, put the new key first in a list:

    FIELD_ENCRYPTION_SEARCH_KEY = ["new key", "old key"]

New index values use the first key, and searches match values made with
any key, so searching keeps working. Run `rebuild_search_indexes`, then
remove the old key. While both keys are in use, a `unique=True` index
doesn't detect a duplicate whose index value was made with the other key.

Each index uses its own derived key, chosen by its `context`, which
defaults to `"<app_label>.<model_name>.<source field>"`. Renaming the
model or the field changes it, so run `rebuild_search_indexes` after a
rename, or set `context` to a fixed string first to keep the index values
valid:

    email_index = EncryptedSearchIndex(source="email", context="customers.customer.email")

What an index reveals:

- Anyone who can read the database can see which rows share a value. Use
  an index only for values that are rarely shared, such as email addresses
  or account numbers, not for values with a few common choices, such as a
  status or a country.
- Someone who has both the database and the search key can find a value
  with few possibilities, such as a date of birth or a national ID number,
  by hashing every candidate. Keep the search key secret, and separate
  from the database.

`manage.py check` reports an error when an index's source isn't an
encrypted field on the same model (`E001`), when the source type is
unsupported (`E002`), or when `FIELD_ENCRYPTION_SEARCH_KEY` is missing or
invalid (`E003`).

### Saving expressions

The database can't encrypt, so encrypted fields accept only expressions
whose values are already encrypted, or can be encrypted in Python:

- `Value("x")`, in `create()`, `update()`, or `save()`;
- `F("other_field")`, when the other field is also encrypted (the stored
  token is copied);
- `bulk_update()`.

Other expressions, such as `F()` to an unencrypted field, `Lower()`,
`Concat()`, or a subquery, raise `FieldError`.

## Masking Values in the Admin

From 1.1.0, the admin can show chosen fields masked, such as `****6789`
for a social security number, so staff can recognize a record without
seeing the full value. Add `MaskedFieldsAdminMixin` before `ModelAdmin`,
and list the fields with how many trailing characters stay visible:

```python
from django.contrib import admin
from encrypted_model_fields.admin import MaskedFieldsAdminMixin


@admin.register(Customer)
class CustomerAdmin(MaskedFieldsAdminMixin, admin.ModelAdmin):
    list_display = ["name", "ssn", "card_number"]
    masked_fields = {"ssn": 4, "card_number": 4}

    # Optional: who may see and edit the full values.
    def can_view_unmasked(self, request, field_name):
        return request.user.has_perm("customers.view_full_ssn")
```

- In the change list, a masked field shows `****` followed by its last
  characters. The mask is always four characters, so it doesn't reveal
  the value's length; a value no longer than the visible count, or a
  count of 0, shows `****` alone.
- In the change form, a masked field is read-only and masked, so the
  full value is never sent to the page. The add form isn't masked, so
  staff can enter the value.
- Users for whom `can_view_unmasked()` returns True (nobody, unless you
  override it) see and edit the field as usual.
- It works with any field, encrypted or not. A masked field can't be in
  `list_editable` or `list_filter`, which would show its values; system
  check error `encrypted_model_fields.E004` reports these and invalid
  `masked_fields` entries.
- `mask(value, visible=4)` from the same module masks a value for your
  own `list_display` methods or templates.

Masking only changes what the admin displays. Admin search can still
find a record by the full value, and other places your project shows
the value (exports, APIs, your own display methods unless they call
`mask()`) aren't masked. The package doesn't import
`encrypted_model_fields.admin` unless you do.

## Type Checking

From 1.1.0, the package ships type hints (`py.typed`), checked with mypy
and [django-stubs](https://github.com/typeddjango/django-stubs) in strict
mode. With the django-stubs mypy plugin, model attributes get their
Python types, `null=True` included:

```python
class Customer(models.Model):
    name = EncryptedCharField(max_length=100)
    born = EncryptedDateField(null=True)
    photo = EncryptedBinaryField(null=True)


reveal_type(customer.name)  # str
reveal_type(customer.born)  # datetime.date | None
reveal_type(customer.photo)  # bytes | None (always bytes, unlike BinaryField)
```

A search index is `str | None`, since its value is None whenever the
source's is. The field classes take two type parameters, as Django's do
in django-stubs, and can be subscripted at runtime
(`EncryptedCharField[str, str]`). Annotations may become more precise in
a minor release; see "Public API and Stability".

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
can't cause data to be encrypted twice. This doesn't apply to
`EncryptedBinaryField`; see its notes above.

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
- `encrypted_model_fields.admin.MaskedFieldsAdminMixin` (its
  `masked_fields` and `can_view_unmasked()`) and `mask()`, with the
  mask format (from 1.1.0);
- `encrypted_model_fields.__version__`;
- the type hints of these names (from 1.1.0), which a minor release may
  make more precise but not incompatible with how the names work;
- the settings `FIELD_ENCRYPTION_KEY`, `FIELD_ENCRYPTION_ALLOW_PLAINTEXT`,
  and `FIELD_ENCRYPTION_SEARCH_KEY` (from 1.1.0);
- the system check IDs `encrypted_model_fields.W001`, `W002`, and `W003`,
  and `E001`, `E002`, `E003`, and `E004` (from 1.1.0);
- the `generate_encryption_key`, `rotate_encryption_keys`, and
  `rebuild_search_indexes` (from 1.1.0) commands: their arguments,
  options, and exit status, but not the wording of their output;
- the rules for querying encrypted fields, searching them through an
  `EncryptedSearchIndex` (from 1.1.0), and saving expressions to them
  (see above);
- the stored format: values written by any 1.x release can be read by
  every later 1.x release, and search index values written by any 1.x
  release keep matching in every later 1.x release with the same key and
  context.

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
    uv run pre-commit run --all-files     # lint, format, type check, and other checks
    uv run mypy                           # strict type check on its own
    uv build                              # build the wheel and sdist

Add new files with `git add` before running pre-commit: it only checks
files that git tracks.

The type check needs Python 3.11 or later (django-stubs 6.1 does), so
create the development environment with a newer Python than 3.10, for
example `uv sync --python 3.14`; mypy still checks the code against
Python 3.10. `testapp/typing_checks.py` pins the types users see, with
`assert_type()`.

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
