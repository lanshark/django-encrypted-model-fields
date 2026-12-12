import base64
import hashlib
import hmac
import itertools
import json

import cryptography.fernet
import django.db.models
from django.conf import settings
from django.core import checks, validators
from django.core.exceptions import FieldDoesNotExist, FieldError, ImproperlyConfigured
from django.core.signals import setting_changed
from django.db.backends.base.operations import BaseDatabaseOperations
from django.db.backends.utils import format_number
from django.db.models.expressions import Case, Col, F, Value, When
from django.db.models.functions import Cast
from django.dispatch import receiver
from django.utils import timezone
from django.utils.functional import cached_property

# The public API (docs/adr/0005-public-api-and-versioning.md). get_crypter and
# parse_key are kept for compatibility. CRYPTER is too, but it is left out so that
# "import *" does not read FIELD_ENCRYPTION_KEY.
__all__ = [
    "DecryptionError",
    "EncryptedBigIntegerField",
    "EncryptedBooleanField",
    "EncryptedCharField",
    "EncryptedDateField",
    "EncryptedDateTimeField",
    "EncryptedDecimalField",
    "EncryptedEmailField",
    "EncryptedFloatField",
    "EncryptedIntegerField",
    "EncryptedJSONField",
    "EncryptedPositiveBigIntegerField",
    "EncryptedPositiveIntegerField",
    "EncryptedPositiveSmallIntegerField",
    "EncryptedSmallIntegerField",
    "EncryptedTextField",
    "EncryptedTimeField",
    "EncryptedURLField",
    "EncryptedUUIDField",
    "decrypt_str",
    "encrypt_str",
    "get_crypter",
    "parse_key",
]


def parse_key(key):
    """
    If the key is a string we need to ensure that it can be decoded
    :param key:
    :return:
    """
    return cryptography.fernet.Fernet(key)


def get_crypter():
    configured_keys = getattr(settings, "FIELD_ENCRYPTION_KEY", None)

    if configured_keys is None:
        raise ImproperlyConfigured("FIELD_ENCRYPTION_KEY must be defined in settings")

    try:
        # Allow the use of key rotation
        if isinstance(configured_keys, (tuple, list)):
            keys = [parse_key(k) for k in configured_keys]
        else:
            # else turn the single key into a list of one
            keys = [
                parse_key(configured_keys),
            ]
    except Exception as e:
        raise ImproperlyConfigured(f"FIELD_ENCRYPTION_KEY defined incorrectly: {e}") from e

    if len(keys) == 0:
        raise ImproperlyConfigured("No keys defined in setting FIELD_ENCRYPTION_KEY")

    return cryptography.fernet.MultiFernet(keys)


_crypter: cryptography.fernet.MultiFernet | None = None


def _get_cached_crypter() -> cryptography.fernet.MultiFernet:
    """Return the crypter for the current settings, building it on first use."""
    global _crypter
    if _crypter is None:
        _crypter = get_crypter()
    return _crypter


@receiver(setting_changed)
def _reset_crypter(*, setting: str, **kwargs) -> None:
    """Drop the cached crypter when FIELD_ENCRYPTION_KEY changes (e.g. override_settings)."""
    global _crypter
    if setting == "FIELD_ENCRYPTION_KEY":
        _crypter = None


def __getattr__(name: str):
    # Keep the module-level CRYPTER attribute readable without building it at import time.
    if name == "CRYPTER":
        return _get_cached_crypter()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def encrypt_str(s):
    # be sure to encode the string to bytes
    return _get_cached_crypter().encrypt(s.encode("utf-8"))


def decrypt_str(t):
    # be sure to decode the bytes to a string
    return _get_cached_crypter().decrypt(t.encode("utf-8")).decode("utf-8")


# Search keys and digests for exact-match search indexes. See
# features/encrypted-fields/adr/0007-exact-match-search-index.md.
_SEARCH_KEY_SETTING = "FIELD_ENCRYPTION_SEARCH_KEY"
_SEARCH_KEY_MIN_BYTES = 32
_SEARCH_CONTEXT_PREFIX = b"encrypted_model_fields.search:"

_search_keys: list[bytes] | None = None
_search_subkeys_by_context: dict[str, list[bytes]] = {}


def _parse_search_key(key: str | bytes, position: int) -> bytes:
    """Decode one configured search key; the key itself never appears in errors."""
    try:
        if isinstance(key, str):
            key = key.encode("ascii")
        raw = base64.b64decode(key, altchars=b"-_", validate=True)
    except (TypeError, ValueError) as e:
        raise ImproperlyConfigured(f"{_SEARCH_KEY_SETTING} key {position + 1} is not valid urlsafe base64.") from e
    if len(raw) < _SEARCH_KEY_MIN_BYTES:
        raise ImproperlyConfigured(
            f"{_SEARCH_KEY_SETTING} key {position + 1} is too short: it must decode to at least "
            f"{_SEARCH_KEY_MIN_BYTES} bytes. Generate one with 'manage.py generate_encryption_key --search'."
        )
    return raw


def _get_search_keys() -> list[bytes]:
    """Return the configured search keys, first key first, reading the setting on first use."""
    global _search_keys
    if _search_keys is None:
        configured = getattr(settings, _SEARCH_KEY_SETTING, None)
        if not configured:
            raise ImproperlyConfigured(
                f"{_SEARCH_KEY_SETTING} must be defined in settings to use encrypted search indexes."
            )
        values = list(configured) if isinstance(configured, (list, tuple)) else [configured]
        _search_keys = [_parse_search_key(value, position) for position, value in enumerate(values)]
    return _search_keys


def _search_subkeys(context: str) -> list[bytes]:
    """Return one subkey per search key for an index context, first key first."""
    subkeys = _search_subkeys_by_context.get(context)
    if subkeys is None:
        info = _SEARCH_CONTEXT_PREFIX + context.encode("utf-8")
        subkeys = [hmac.new(key, info, hashlib.sha256).digest() for key in _get_search_keys()]
        _search_subkeys_by_context[context] = subkeys
    return subkeys


def _search_digest(text: str, context: str) -> str:
    """Return the hex HMAC-SHA256 digest of text with the first search key, for saving."""
    return hmac.new(_search_subkeys(context)[0], text.encode("utf-8"), hashlib.sha256).hexdigest()


def _search_digests(text: str, context: str) -> list[str]:
    """Return the digest of text with every search key, first key first, for lookups."""
    data = text.encode("utf-8")
    return [hmac.new(subkey, data, hashlib.sha256).hexdigest() for subkey in _search_subkeys(context)]


@receiver(setting_changed)
def _reset_search_keys(*, setting: str, **kwargs) -> None:
    """Drop the cached search keys and subkeys when FIELD_ENCRYPTION_SEARCH_KEY changes."""
    global _search_keys
    if setting == _SEARCH_KEY_SETTING:
        _search_keys = None
        _search_subkeys_by_context.clear()


class DecryptionError(Exception):
    """A stored value could not be decrypted with any configured key.

    Raised when a value is loaded from the database. The stored value is not included
    in the message.
    """


# A Fernet token is base64 of: version byte 0x80, 8-byte timestamp, 16-byte IV,
# ciphertext in 16-byte blocks (at least one), and a 32-byte HMAC.
_FERNET_VERSION = 0x80
_FERNET_OVERHEAD = 1 + 8 + 16 + 32
_FERNET_BLOCK = 16


def _looks_like_fernet_token(value: str) -> bool:
    """Return True if value has the structure of a Fernet token (it may still be undecryptable)."""
    try:
        data = base64.urlsafe_b64decode(value.encode("ascii"))
    except (ValueError, UnicodeEncodeError):
        return False
    ciphertext_length = len(data) - _FERNET_OVERHEAD
    return (
        bool(data)
        and data[0] == _FERNET_VERSION
        and ciphertext_length >= _FERNET_BLOCK
        and ciphertext_length % _FERNET_BLOCK == 0
    )


def _allow_plaintext() -> bool:
    return bool(getattr(settings, "FIELD_ENCRYPTION_ALLOW_PLAINTEXT", False))


# Lookups that work on encrypted columns: NULL is stored as NULL, not encrypted.
_ALLOWED_LOOKUPS = frozenset({"isnull"})


def _output_field(expression):
    """Return the expression's output field, or None if it cannot be determined."""
    try:
        return expression._output_field_or_none
    except FieldError:
        return None


class EncryptedMixin:
    def get_lookup(self, lookup_name):
        if lookup_name not in _ALLOWED_LOOKUPS:
            raise FieldError(
                f"{self} is encrypted and cannot be queried with '{lookup_name}'. Encrypted values are "
                "randomized, so only the 'isnull' lookup is supported."
            )
        return super().get_lookup(lookup_name)

    def get_transform(self, lookup_name):
        raise FieldError(f"{self} is encrypted and does not support the '{lookup_name}' transform.")

    def check(self, **kwargs):
        return [*super().check(**kwargs), *self._check_encrypted_options()]

    def _check_encrypted_options(self) -> list[checks.CheckMessage]:
        hint = "Encrypted values are randomized, so the database cannot compare or index them."
        warnings = []
        if self.primary_key:
            warnings.append(
                checks.Warning(
                    "Encrypted fields should not be primary keys.",
                    hint=hint,
                    obj=self,
                    id="encrypted_model_fields.W003",
                )
            )
        elif self._unique:
            warnings.append(
                checks.Warning(
                    "unique=True has no effect on an encrypted field, and uniqueness validation will fail.",
                    hint=hint,
                    obj=self,
                    id="encrypted_model_fields.W001",
                )
            )
        if self.db_index:
            warnings.append(
                checks.Warning(
                    "db_index=True has no useful effect on an encrypted field.",
                    hint=hint,
                    obj=self,
                    id="encrypted_model_fields.W002",
                )
            )
        return warnings

    def from_db_value(self, value, expression, connection):
        if value is None:
            return value
        if isinstance(value, bytes):
            value = value.decode("utf-8")
        try:
            value = decrypt_str(value)
        except cryptography.fernet.InvalidToken as e:
            # Never pass a token through: re-saving it would encrypt ciphertext.
            if not _allow_plaintext() or _looks_like_fernet_token(value):
                raise DecryptionError(
                    f"Could not decrypt {self.model._meta.label}.{self.name} with the configured FIELD_ENCRYPTION_KEY."
                ) from e
        return self._from_db_plaintext(value, connection)

    def _from_db_plaintext(self, value, connection):
        """Convert a decrypted database value to its Python type."""
        return self.to_python(value)

    def pre_save(self, model_instance, add):
        # Inserts compile expressions without calling get_db_prep_save, so check here too.
        return self._check_save_expression(super().pre_save(model_instance, add))

    def _check_save_expression(self, value):
        """Return a value or expression that is safe to save, or raise FieldError.

        The database cannot encrypt, so only expressions whose values are already
        encrypted are kept. See features/encrypted-fields/adr/0005-expressions-on-encrypted-fields.md.
        """
        if not hasattr(value, "resolve_expression"):
            return value
        if isinstance(value, Value) and not isinstance(_output_field(value), EncryptedMixin):
            return value.value
        if self._yields_encrypted(value):
            return value
        raise FieldError(
            f"{self} is encrypted and cannot be saved from the expression {value!r}, because the database "
            "cannot encrypt it. Save a Python value, Value(), F() to another encrypted field, or use bulk_update()."
        )

    def _yields_encrypted(self, expression) -> bool:
        """Return True if every value the expression produces is already encrypted."""
        if isinstance(expression, Value):
            return expression.value is None or isinstance(_output_field(expression), EncryptedMixin)
        if isinstance(expression, Col):
            return isinstance(expression.target, EncryptedMixin)
        if isinstance(expression, F):
            try:
                return isinstance(self.model._meta.get_field(expression.name), EncryptedMixin)
            except FieldDoesNotExist:
                return False
        if isinstance(expression, Case):
            return all(self._yields_encrypted(case) for case in expression.cases) and self._yields_encrypted(
                expression.default
            )
        if isinstance(expression, When):
            return self._yields_encrypted(expression.result)
        if isinstance(expression, Cast):
            return self._yields_encrypted(expression.get_source_expressions()[0])
        return False

    def get_db_prep_save(self, value, connection):
        value = self._check_save_expression(value)
        if hasattr(value, "as_sql"):
            # Already encrypted (see _check_save_expression); the database evaluates it.
            return value
        # The column is text, so skip the wrapped field's database adaptation
        # (get_db_prep_value): on PostgreSQL with psycopg 3, integer adaptation fails
        # for internal type "TextField". Prepare the Python value, then encrypt it.
        value = self.get_prep_value(value)

        if value is None:
            return value
        # decode the encrypted value to a unicode string, else this breaks in pgsql
        return (encrypt_str(self._to_db_plaintext(value))).decode("utf-8")

    def _to_db_plaintext(self, value) -> str:
        """Convert a prepared, non-None Python value to the text that is encrypted."""
        return str(value)

    def get_db_prep_value(self, value, connection, prepared=False):
        # The stored form is always the encrypted token. Django 5.2.0 compiles the
        # Value()s inside bulk_update()'s CASE with get_db_prep_value instead of
        # get_db_prep_save, which would write plaintext.
        return self.get_db_prep_save(value, connection)

    def get_internal_type(self):
        return "TextField"

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()

        if "max_length" in kwargs:
            del kwargs["max_length"]

        return name, path, args, kwargs


class EncryptedCharField(EncryptedMixin, django.db.models.CharField):
    pass


class EncryptedTextField(EncryptedMixin, django.db.models.TextField):
    pass


class EncryptedDateField(EncryptedMixin, django.db.models.DateField):
    pass


class EncryptedDateTimeField(EncryptedMixin, django.db.models.DateTimeField):
    def _to_db_plaintext(self, value) -> str:
        # Store ISO 8601 with the offset on every backend, instead of the backend's
        # adapted value (SQLite and MySQL drop the offset). See ADR 0002.
        return value.isoformat()

    def _from_db_plaintext(self, value, connection):
        # Rows written before 0.7.0 on SQLite and MySQL have no offset and are in the
        # connection's time zone, which is how Django itself reads these backends.
        value = super().to_python(value)
        if value is not None and settings.USE_TZ and timezone.is_naive(value):
            value = timezone.make_aware(value, connection.timezone)
        return value

    # credit to Oleg Pesok...
    def to_python(self, value):
        value = super().to_python(value)

        if value is not None and settings.USE_TZ and timezone.is_naive(value):
            default_timezone = timezone.get_default_timezone()
            value = timezone.make_aware(value, default_timezone)

        return value


class EncryptedEmailField(EncryptedMixin, django.db.models.EmailField):
    pass


class EncryptedBooleanField(EncryptedMixin, django.db.models.BooleanField):
    def _to_db_plaintext(self, value) -> str:
        return "1" if value else "0"


class EncryptedNumberMixin(EncryptedMixin):
    @cached_property
    def validators(self):
        # Encrypted columns are text, so no database limits the value. Use Django's
        # standard range for the wrapped integer type, the same on every backend,
        # instead of asking a connection (which may not be the model's database).
        internal_type = super(EncryptedMixin, self).get_internal_type()
        min_value, max_value = BaseDatabaseOperations.integer_field_ranges[internal_type]
        range_validators = [validators.MinValueValidator(min_value), validators.MaxValueValidator(max_value)]
        return list(itertools.chain(self.default_validators, self._validators, range_validators))


class EncryptedIntegerField(EncryptedNumberMixin, django.db.models.IntegerField):
    description = (
        "An IntegerField that is encrypted before inserting into a database using the python cryptography library"
    )
    pass


class EncryptedPositiveIntegerField(EncryptedNumberMixin, django.db.models.PositiveIntegerField):
    pass


class EncryptedSmallIntegerField(EncryptedNumberMixin, django.db.models.SmallIntegerField):
    pass


class EncryptedPositiveSmallIntegerField(EncryptedNumberMixin, django.db.models.PositiveSmallIntegerField):
    pass


class EncryptedPositiveBigIntegerField(EncryptedNumberMixin, django.db.models.PositiveBigIntegerField):
    pass


class EncryptedBigIntegerField(EncryptedNumberMixin, django.db.models.BigIntegerField):
    pass


class EncryptedDecimalField(EncryptedMixin, django.db.models.DecimalField):
    def _to_db_plaintext(self, value) -> str:
        # A numeric column rounds to decimal_places; a text column does not. Round
        # the way Django formats decimals, so loaded values match DecimalField.
        # See features/encrypted-fields/adr/0004-store-decimal-and-json-values.md.
        return format_number(value, self.max_digits, self.decimal_places)


class EncryptedFloatField(EncryptedMixin, django.db.models.FloatField):
    pass


class EncryptedUUIDField(EncryptedMixin, django.db.models.UUIDField):
    pass


class EncryptedURLField(EncryptedMixin, django.db.models.URLField):
    pass


class EncryptedTimeField(EncryptedMixin, django.db.models.TimeField):
    pass


class EncryptedJSONField(EncryptedMixin, django.db.models.JSONField):
    # Stored as JSON text with the field's encoder and decoder, not the backend's
    # JSON adaptation. See features/encrypted-fields/adr/0004-store-decimal-and-json-values.md.
    def _to_db_plaintext(self, value) -> str:
        return json.dumps(value, cls=self.encoder)

    def _from_db_plaintext(self, value, connection):
        return json.loads(value, cls=self.decoder)

    def _check_supported(self, databases):
        # The column is text, so the database does not need JSON support.
        return []
