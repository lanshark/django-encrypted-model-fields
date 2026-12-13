from __future__ import annotations

import base64
import datetime
import hashlib
import hmac
import itertools
import json
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any, Literal, NoReturn, TypeVar, cast, overload

import cryptography.fernet
import django.db.models
from django.conf import settings
from django.core import checks, validators
from django.core.exceptions import (
    EmptyResultSet,
    FieldDoesNotExist,
    FieldError,
    ImproperlyConfigured,
    ValidationError,
)
from django.core.signals import setting_changed
from django.db.backends.base.base import BaseDatabaseWrapper
from django.db.backends.base.operations import BaseDatabaseOperations
from django.db.backends.utils import format_number
from django.db.models.expressions import Case, Col, F, Value, When
from django.db.models.functions import Cast
from django.db.models.lookups import Exact, In, Lookup
from django.db.models.query_utils import DeferredAttribute
from django.db.models.signals import class_prepared
from django.dispatch import receiver
from django.utils import timezone
from django.utils.functional import cached_property

# Type checkers see the field classes as generic, as django-stubs declares them, so
# the django-stubs plugin types model attributes, including null=True. Django's field
# classes are not generic at runtime, so there X[...] is X and the class bases are the
# plain Django classes. See docs/adr/0006-ship-type-hints.md.
_ST = TypeVar("_ST", contravariant=True)
_GT = TypeVar("_GT", covariant=True)


class _Unsubscripted:
    """Wrap a class so that subscripting it returns the class itself."""

    def __init__(self, cls: type) -> None:
        self.cls = cls

    def __getitem__(self, item: object) -> type:
        return self.cls


if TYPE_CHECKING:
    from django.db.models.sql.compiler import SQLCompiler, _AsSqlType

    # The mixins are only used with these classes; type checkers see them as bases.
    _FieldBase = django.db.models.Field
    _LookupBase = Lookup[Any]
    _BigIntegerField = django.db.models.BigIntegerField
    _BinaryField = django.db.models.BinaryField
    _BooleanField = django.db.models.BooleanField
    _CharField = django.db.models.CharField
    _DateField = django.db.models.DateField
    _DateTimeField = django.db.models.DateTimeField
    _DecimalField = django.db.models.DecimalField
    _EmailField = django.db.models.EmailField
    _FloatField = django.db.models.FloatField
    _IntegerField = django.db.models.IntegerField
    _JSONField = django.db.models.JSONField
    _PositiveBigIntegerField = django.db.models.PositiveBigIntegerField
    _PositiveIntegerField = django.db.models.PositiveIntegerField
    _PositiveSmallIntegerField = django.db.models.PositiveSmallIntegerField
    _SmallIntegerField = django.db.models.SmallIntegerField
    _TextField = django.db.models.TextField
    _TimeField = django.db.models.TimeField
    _URLField = django.db.models.URLField
    _UUIDField = django.db.models.UUIDField
else:
    _FieldBase = _Unsubscripted(object)
    _LookupBase = object
    _BigIntegerField = _Unsubscripted(django.db.models.BigIntegerField)
    _BinaryField = _Unsubscripted(django.db.models.BinaryField)
    _BooleanField = _Unsubscripted(django.db.models.BooleanField)
    _CharField = _Unsubscripted(django.db.models.CharField)
    _DateField = _Unsubscripted(django.db.models.DateField)
    _DateTimeField = _Unsubscripted(django.db.models.DateTimeField)
    _DecimalField = _Unsubscripted(django.db.models.DecimalField)
    _EmailField = _Unsubscripted(django.db.models.EmailField)
    _FloatField = _Unsubscripted(django.db.models.FloatField)
    _IntegerField = _Unsubscripted(django.db.models.IntegerField)
    _JSONField = _Unsubscripted(django.db.models.JSONField)
    _PositiveBigIntegerField = _Unsubscripted(django.db.models.PositiveBigIntegerField)
    _PositiveIntegerField = _Unsubscripted(django.db.models.PositiveIntegerField)
    _PositiveSmallIntegerField = _Unsubscripted(django.db.models.PositiveSmallIntegerField)
    _SmallIntegerField = _Unsubscripted(django.db.models.SmallIntegerField)
    _TextField = _Unsubscripted(django.db.models.TextField)
    _TimeField = _Unsubscripted(django.db.models.TimeField)
    _URLField = _Unsubscripted(django.db.models.URLField)
    _UUIDField = _Unsubscripted(django.db.models.UUIDField)

# The public API (docs/adr/0005-public-api-and-versioning.md). get_crypter and
# parse_key are kept for compatibility. CRYPTER is too, but it is left out so that
# "import *" does not read FIELD_ENCRYPTION_KEY.
__all__ = [
    "DecryptionError",
    "EncryptedBigIntegerField",
    "EncryptedBinaryField",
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
    "EncryptedSearchIndex",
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


def parse_key(key: str | bytes) -> cryptography.fernet.Fernet:
    """
    If the key is a string we need to ensure that it can be decoded
    :param key:
    :return:
    """
    return cryptography.fernet.Fernet(key)


def get_crypter() -> cryptography.fernet.MultiFernet:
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
def _reset_crypter(*, setting: str, **kwargs: Any) -> None:
    """Drop the cached crypter when FIELD_ENCRYPTION_KEY changes (e.g. override_settings)."""
    global _crypter
    if setting == "FIELD_ENCRYPTION_KEY":
        _crypter = None


def __getattr__(name: str) -> cryptography.fernet.MultiFernet:
    # Keep the module-level CRYPTER attribute readable without building it at import time.
    if name == "CRYPTER":
        return _get_cached_crypter()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def encrypt_str(s: str) -> bytes:
    # be sure to encode the string to bytes
    return _get_cached_crypter().encrypt(s.encode("utf-8"))


def decrypt_str(t: str) -> str:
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
def _reset_search_keys(*, setting: str, **kwargs: Any) -> None:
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
# Lookups that also work on a field with an EncryptedSearchIndex (ADR 0007).
_SEARCH_LOOKUPS = frozenset({"exact", "in"})


def _output_field(expression: Any) -> Any:
    """Return the expression's output field, or None if it cannot be determined."""
    try:
        return expression._output_field_or_none
    except FieldError:
        return None


class EncryptedMixin(_FieldBase[_ST, _GT]):
    # Whether an EncryptedSearchIndex may use this field as its source (ADR 0007).
    _search_supported = True
    # Whether FIELD_ENCRYPTION_ALLOW_PLAINTEXT passes unencrypted stored values through
    # (ADR 0008: not for binary values).
    _plaintext_supported = True

    if not TYPE_CHECKING:

        def __class_getitem__(cls, item: object) -> type:
            # EncryptedMixin[_ST, _GT] in a class's bases is EncryptedMixin at runtime.
            return cls

    # Field attributes that django-stubs does not declare (annotations only).
    _unique: bool
    db_index: bool
    _validators: list[Any]

    def get_lookup(self, lookup_name: str) -> type[Lookup[Any]] | None:
        if lookup_name in _ALLOWED_LOOKUPS:
            return super().get_lookup(lookup_name)
        has_index = self._search_index() is not None
        if has_index and lookup_name == "exact":
            return _SearchExact
        if has_index and lookup_name == "in":
            return _SearchIn
        supported = "'exact', 'in', and 'isnull' lookups are" if has_index else "'isnull' lookup is"
        raise FieldError(
            f"{self} is encrypted and cannot be queried with '{lookup_name}'. Encrypted values are "
            f"randomized, so only the {supported} supported."
        )

    def _search_index(self) -> EncryptedSearchIndex[Any, Any] | None:
        """Return the EncryptedSearchIndex whose source is this field, if any."""
        model = getattr(self, "model", None)
        if model is None:
            return None
        for field in model._meta.fields:
            if isinstance(field, EncryptedSearchIndex) and field.source == self.name:
                return field
        return None

    def get_transform(self, lookup_name: str) -> NoReturn:
        raise FieldError(f"{self} is encrypted and does not support the '{lookup_name}' transform.")

    def check(self, **kwargs: Any) -> list[checks.CheckMessage]:
        return [*super().check(**kwargs), *self._check_encrypted_options()]

    def _check_encrypted_options(self) -> list[checks.CheckMessage]:
        hint = "Encrypted values are randomized, so the database cannot compare or index them."
        warnings: list[checks.CheckMessage] = []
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
                    hint=f"{hint} To make values unique, add an EncryptedSearchIndex(source=...) with unique=True.",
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

    def from_db_value(self, value: Any, expression: Any, connection: BaseDatabaseWrapper) -> Any:
        if value is None:
            return value
        if isinstance(value, bytes):
            value = value.decode("utf-8")
        try:
            value = self._decrypt_token(value)
        except cryptography.fernet.InvalidToken as e:
            # Never pass a token through: re-saving it would encrypt ciphertext.
            if not (self._plaintext_supported and _allow_plaintext()) or _looks_like_fernet_token(value):
                raise DecryptionError(
                    f"Could not decrypt {self.model._meta.label}.{self.name} with the configured FIELD_ENCRYPTION_KEY."
                ) from e
        return self._from_db_plaintext(value, connection)

    def _decrypt_token(self, token: str) -> str | bytes:
        """Decrypt a stored token to the plaintext that _from_db_plaintext converts."""
        return decrypt_str(token)

    def _from_db_plaintext(self, value: Any, connection: BaseDatabaseWrapper) -> Any:
        """Convert a decrypted database value to its Python type."""
        return self.to_python(value)

    def pre_save(self, model_instance: django.db.models.Model, add: bool) -> Any:
        # Inserts compile expressions without calling get_db_prep_save, so check here too.
        return self._check_save_expression(super().pre_save(model_instance, add))

    def _check_save_expression(self, value: Any) -> Any:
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

    def _yields_encrypted(self, expression: Any) -> bool:
        """Return True if every value the expression produces is already encrypted."""
        if isinstance(expression, Value):
            return expression.value is None or isinstance(_output_field(expression), EncryptedMixin)
        if isinstance(expression, Col):
            return isinstance(expression.target, EncryptedMixin)
        if isinstance(expression, F):
            try:
                # django-stubs does not declare F.name, which F.__init__ sets.
                name: str = expression.name  # type: ignore[attr-defined]
                return isinstance(self.model._meta.get_field(name), EncryptedMixin)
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

    def get_db_prep_save(self, value: Any, connection: BaseDatabaseWrapper) -> Any:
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
        plaintext = self._to_db_plaintext(value)
        data = plaintext if isinstance(plaintext, bytes) else plaintext.encode("utf-8")
        # decode the encrypted value to a unicode string, else this breaks in pgsql
        return _get_cached_crypter().encrypt(data).decode("utf-8")

    def _to_db_plaintext(self, value: Any) -> str | bytes:
        """Convert a prepared, non-None Python value to the text (or bytes) that is encrypted."""
        return str(value)

    def _search_text(self, value: Any) -> str | None:
        """Return the text a search index hashes for value, or None for NULL.

        It is the text that is encrypted, so saved and searched values match. See
        features/encrypted-fields/adr/0007-exact-match-search-index.md.
        """
        value = self.get_prep_value(self.to_python(value))
        if value is None:
            return None
        # Only binary fields return bytes, and they cannot have a search index (E002).
        return cast(str, self._to_db_plaintext(value))

    def get_db_prep_value(self, value: Any, connection: BaseDatabaseWrapper, prepared: bool = False) -> Any:
        # The stored form is always the encrypted token. Django 5.2.0 compiles the
        # Value()s inside bulk_update()'s CASE with get_db_prep_value instead of
        # get_db_prep_save, which would write plaintext.
        return self.get_db_prep_save(value, connection)

    def get_internal_type(self) -> str:
        return "TextField"

    def deconstruct(self) -> Any:
        name, path, args, kwargs = super().deconstruct()

        if "max_length" in kwargs:
            del kwargs["max_length"]

        return name, path, args, kwargs


class EncryptedCharField(EncryptedMixin[_ST, _GT], _CharField[_ST, _GT]):
    pass


class EncryptedTextField(EncryptedMixin[_ST, _GT], _TextField[_ST, _GT]):
    pass


class EncryptedDateField(EncryptedMixin[_ST, _GT], _DateField[_ST, _GT]):
    pass


class EncryptedDateTimeField(EncryptedMixin[_ST, _GT], _DateTimeField[_ST, _GT]):
    def _to_db_plaintext(self, value: datetime.datetime) -> str:
        # Store ISO 8601 with the offset on every backend, instead of the backend's
        # adapted value (SQLite and MySQL drop the offset). See ADR 0002.
        return value.isoformat()

    def _search_text(self, value: Any) -> str | None:
        # The same moment gives the same digest whatever its offset (ADR 0007).
        value = self.get_prep_value(self.to_python(value))
        if value is None:
            return None
        if timezone.is_aware(value):
            value = value.astimezone(datetime.UTC)
        return self._to_db_plaintext(value)

    def _from_db_plaintext(self, value: Any, connection: BaseDatabaseWrapper) -> Any:
        # Rows written before 0.7.0 on SQLite and MySQL have no offset and are in the
        # connection's time zone, which is how Django itself reads these backends.
        value = super().to_python(value)
        if value is not None and settings.USE_TZ and timezone.is_naive(value):
            value = timezone.make_aware(value, connection.timezone)
        return value

    # credit to Oleg Pesok...
    def to_python(self, value: Any) -> Any:
        value = super().to_python(value)

        if value is not None and settings.USE_TZ and timezone.is_naive(value):
            default_timezone = timezone.get_default_timezone()
            value = timezone.make_aware(value, default_timezone)

        return value


class EncryptedEmailField(EncryptedMixin[_ST, _GT], _EmailField[_ST, _GT]):
    pass


class EncryptedBinaryField(EncryptedMixin[_ST, _GT], _BinaryField[_ST, _GT]):
    """Encrypted binary data, loaded as bytes.

    The bytes are encrypted directly, and unencrypted stored values are never passed
    through. See features/encrypted-fields/adr/0008-store-binary-values-as-encrypted-bytes.md.
    """

    _search_supported = False
    _plaintext_supported = False

    if TYPE_CHECKING:
        # Values load as bytes, not BinaryField's bytes | memoryview.
        @overload
        def __init__(
            self: EncryptedBinaryField[bytes | bytearray | memoryview, bytes],
            *args: Any,
            null: Literal[False] = False,
            **kwargs: Any,
        ) -> None: ...
        @overload
        def __init__(
            self: EncryptedBinaryField[bytes | bytearray | memoryview | None, bytes | None],
            *args: Any,
            null: Literal[True],
            **kwargs: Any,
        ) -> None: ...
        def __init__(self, *args: Any, **kwargs: Any) -> None: ...

    def _to_db_plaintext(self, value: Any) -> bytes:
        if isinstance(value, str):
            raise TypeError(f"{self} stores bytes, not str; encode the text first.")
        return bytes(value)

    def _decrypt_token(self, token: str) -> bytes:
        return _get_cached_crypter().decrypt(token.encode("utf-8"))

    def _from_db_plaintext(self, value: Any, connection: BaseDatabaseWrapper) -> bytes:
        return bytes(value)

    # The column holds a text token, so do not use BinaryField's binary placeholder
    # (MySQL's "_binary %s"). Django 5.2 calls get_placeholder; 6.0+ get_placeholder_sql.
    def get_placeholder(self, value: Any, compiler: SQLCompiler, connection: BaseDatabaseWrapper) -> str:
        return "%s"

    def get_placeholder_sql(
        self, value: Any, compiler: SQLCompiler, connection: BaseDatabaseWrapper
    ) -> tuple[str, Any]:
        if hasattr(value, "as_sql"):
            return compiler.compile(value)
        return "%s", (value,)


class EncryptedBooleanField(EncryptedMixin[_ST, _GT], _BooleanField[_ST, _GT]):
    # Two values: a digest would reveal the value (ADR 0007).
    _search_supported = False

    def _to_db_plaintext(self, value: Any) -> str:
        return "1" if value else "0"


class EncryptedNumberMixin(EncryptedMixin[_ST, _GT]):
    @cached_property
    def validators(self) -> list[Any]:
        # Encrypted columns are text, so no database limits the value. Use Django's
        # standard range for the wrapped integer type, the same on every backend,
        # instead of asking a connection (which may not be the model's database).
        internal_type = super(EncryptedMixin, self).get_internal_type()
        min_value, max_value = BaseDatabaseOperations.integer_field_ranges[internal_type]
        range_validators = [validators.MinValueValidator(min_value), validators.MaxValueValidator(max_value)]
        return list(itertools.chain(self.default_validators, self._validators, range_validators))


class EncryptedIntegerField(EncryptedNumberMixin[_ST, _GT], _IntegerField[_ST, _GT]):
    description = (
        "An IntegerField that is encrypted before inserting into a database using the python cryptography library"
    )
    pass


class EncryptedPositiveIntegerField(EncryptedNumberMixin[_ST, _GT], _PositiveIntegerField[_ST, _GT]):
    pass


class EncryptedSmallIntegerField(EncryptedNumberMixin[_ST, _GT], _SmallIntegerField[_ST, _GT]):
    pass


class EncryptedPositiveSmallIntegerField(EncryptedNumberMixin[_ST, _GT], _PositiveSmallIntegerField[_ST, _GT]):
    pass


class EncryptedPositiveBigIntegerField(EncryptedNumberMixin[_ST, _GT], _PositiveBigIntegerField[_ST, _GT]):
    pass


class EncryptedBigIntegerField(EncryptedNumberMixin[_ST, _GT], _BigIntegerField[_ST, _GT]):
    pass


class EncryptedDecimalField(EncryptedMixin[_ST, _GT], _DecimalField[_ST, _GT]):
    def _to_db_plaintext(self, value: Any) -> str:
        # A numeric column rounds to decimal_places; a text column does not. Round
        # the way Django formats decimals, so loaded values match DecimalField.
        # See features/encrypted-fields/adr/0004-store-decimal-and-json-values.md.
        return cast(str, format_number(value, self.max_digits, self.decimal_places))


class EncryptedFloatField(EncryptedMixin[_ST, _GT], _FloatField[_ST, _GT]):
    # Float equality is unreliable (ADR 0007).
    _search_supported = False

    pass


class EncryptedUUIDField(EncryptedMixin[_ST, _GT], _UUIDField[_ST, _GT]):
    pass


class EncryptedURLField(EncryptedMixin[_ST, _GT], _URLField[_ST, _GT]):
    pass


class EncryptedTimeField(EncryptedMixin[_ST, _GT], _TimeField[_ST, _GT]):
    pass


class EncryptedJSONField(EncryptedMixin[_ST, _GT], _JSONField[_ST, _GT]):
    # JSON has no single canonical text to hash (ADR 0007).
    _search_supported = False

    # Stored as JSON text with the field's encoder and decoder, not the backend's
    # JSON adaptation. See features/encrypted-fields/adr/0004-store-decimal-and-json-values.md.
    def _to_db_plaintext(self, value: Any) -> str:
        return json.dumps(value, cls=self.encoder)

    def _from_db_plaintext(self, value: Any, connection: BaseDatabaseWrapper) -> Any:
        return json.loads(value, cls=self.decoder)

    def _check_supported(self, databases: Any) -> list[checks.CheckMessage]:
        # The column is text, so the database does not need JSON support.
        return []


class _SearchIndexDescriptor(DeferredAttribute):
    """Read the index value from the source field, so it is never out of date.

    Values assigned (from the database or the constructor) are kept in the instance
    dict, so Django does not treat the field as deferred, but they are not returned.
    """

    def __get__(self, instance: Any, cls: Any = None) -> Any:
        if instance is None:
            return self
        # descriptor_class is set only on EncryptedSearchIndex.
        return cast("EncryptedSearchIndex[Any, Any]", self.field)._digest_for(instance)

    def __set__(self, instance: Any, value: Any) -> None:
        # Defining __set__ makes this a data descriptor, so __get__ is used even though
        # the instance dict holds a value.
        instance.__dict__[self.field.attname] = value


class EncryptedSearchIndex(_CharField[_ST, _GT]):
    """A blind index that makes exact-match lookups on an encrypted field possible.

    Stores the hex HMAC-SHA256 digest of the source field's value, keyed by
    FIELD_ENCRYPTION_SEARCH_KEY. See features/encrypted-fields/adr/0007-exact-match-search-index.md.

    Args:
        source: The name of the encrypted field on the same model.
        context: Text that selects this index's subkey. Defaults to
            "<app_label>.<model_name>.<source>"; set it to keep digests valid when the
            model or field is renamed.
        null: Whether the column allows NULL. Defaults to the source field's null.
    """

    descriptor_class = _SearchIndexDescriptor
    _DEFAULTS: dict[str, Any] = {"max_length": 64, "db_index": True, "editable": False, "blank": True}

    if not TYPE_CHECKING:

        def __class_getitem__(cls, item: object) -> type:
            # EncryptedSearchIndex[...] in an annotation is the class at runtime.
            return cls

    def __init__(
        # The value is None when the source's value is, whatever null says.
        self: EncryptedSearchIndex[str | None, str | None],
        *args: Any,
        source: str,
        context: str | None = None,
        null: bool | None = None,
        **kwargs: Any,
    ) -> None:
        self.source = source
        self.context = context
        self._null_from_source = null is None
        for key, default in self._DEFAULTS.items():
            kwargs.setdefault(key, default)
        super().__init__(*args, null=bool(null), **kwargs)

    def contribute_to_class(self, cls: type[django.db.models.Model], name: str, *args: Any, **kwargs: Any) -> None:
        super().contribute_to_class(cls, name, *args, **kwargs)
        if self._null_from_source:
            # The source may be declared after the index, so also copy once the whole
            # model is prepared.
            self._copy_null_from_source(cls)
            class_prepared.connect(self._copy_null_from_source, sender=cls)

    def _copy_null_from_source(self, sender: Any, **kwargs: Any) -> None:
        source = self._source_field()
        if source is not None:
            self.null = source.null

    def _source_field(self) -> django.db.models.Field[Any, Any] | None:
        try:
            # A relation or generic foreign key here is reported by the E001 check.
            return cast("django.db.models.Field[Any, Any]", self.model._meta.get_field(self.source))
        except FieldDoesNotExist:
            return None

    @property
    def search_context(self) -> str:
        """The text that selects this index's subkey."""
        if self.context is not None:
            return self.context
        return f"{self.model._meta.label_lower}.{self.source}"

    def pre_save(self, model_instance: django.db.models.Model, add: bool) -> Any:
        # Overriding pre_save also makes update_or_create() add this field to the
        # update_fields it saves, so the index follows a changed source.
        return getattr(model_instance, self.attname)

    def _digest_for(self, instance: django.db.models.Model) -> str | None:
        source = self._source_field()
        if not isinstance(source, EncryptedMixin):
            return None  # Reported by the E001 check.
        try:
            text = source._search_text(getattr(instance, source.attname))
        except (ValidationError, TypeError, ValueError):
            # An invalid source value: the source field reports it on validation or save.
            return None
        if text is None:
            return None
        return _search_digest(text, self.search_context)

    def deconstruct(self) -> Any:
        name, path, args, kwargs = super().deconstruct()
        kwargs["source"] = self.source
        if self.context is not None:
            kwargs["context"] = self.context
        # null is written explicitly, as resolved from the source, so migrations show it
        # and change when the source's null changes.
        kwargs["null"] = self.null
        # Leave out this field's own defaults; write any other value, even one that
        # equals Field's default (which Field.deconstruct leaves out).
        for key, default in self._DEFAULTS.items():
            value = getattr(self, key)
            if value == default:
                kwargs.pop(key, None)
            else:
                kwargs[key] = value
        return name, path, args, kwargs

    def check(self, **kwargs: Any) -> list[checks.CheckMessage]:
        return [*super().check(**kwargs), *self._check_search_index()]

    def _check_search_index(self) -> list[checks.CheckMessage]:
        source = self._source_field()
        if source is None or not isinstance(source, EncryptedMixin):
            return [
                checks.Error(
                    f"EncryptedSearchIndex source '{self.source}' is not an encrypted field on "
                    f"{self.model._meta.label}.",
                    obj=self,
                    id="encrypted_model_fields.E001",
                )
            ]
        errors: list[checks.CheckMessage] = []
        if not source._search_supported:
            errors.append(
                checks.Error(
                    f"{type(source).__name__} cannot have an EncryptedSearchIndex.",
                    hint="Boolean, Float, and JSON fields have too few values or no exact text to compare.",
                    obj=self,
                    id="encrypted_model_fields.E002",
                )
            )
        try:
            _get_search_keys()
        except ImproperlyConfigured as e:
            errors.append(
                checks.Error(
                    str(e),
                    hint="Generate a key with 'manage.py generate_encryption_key --search'.",
                    obj=self,
                    id="encrypted_model_fields.E003",
                )
            )
        return errors


class _SearchLookupMixin(_LookupBase):
    """Compare digests on the source field's search index instead of the encrypted column.

    The value is prepared as a saved value would be when the lookup is built, so an
    invalid value raises then, as it would for the unencrypted field. Digests are
    computed when the query is compiled, with every configured search key.
    """

    def _search_text(self, value: Any) -> str | None:
        if hasattr(value, "resolve_expression"):
            raise FieldError(
                f"{self.lhs.output_field} is encrypted and can only be compared with Python values, not {value!r}."
            )
        output_field: EncryptedMixin[Any, Any] = self.lhs.output_field
        return output_field._search_text(value)

    def _index_sql(self, compiler: SQLCompiler, connection: BaseDatabaseWrapper) -> _AsSqlType:
        if not isinstance(self.lhs, Col):
            raise FieldError(f"{self.lhs!r} cannot be searched through an encrypted search index.")
        index = self._index()
        return compiler.compile(index.get_col(self.lhs.alias))

    def _index(self) -> EncryptedSearchIndex[Any, Any]:
        """Return the source field's index; the lookup is only used when there is one."""
        output_field: EncryptedMixin[Any, Any] = self.lhs.output_field
        return cast(EncryptedSearchIndex[Any, Any], output_field._search_index())

    def _digests(self, texts: Iterable[str]) -> list[str]:
        context = self._index().search_context
        return [digest for text in texts for digest in _search_digests(text, context)]

    def _match_sql(self, compiler: SQLCompiler, connection: BaseDatabaseWrapper, texts: Iterable[str]) -> _AsSqlType:
        lhs_sql, lhs_params = self._index_sql(compiler, connection)
        digests = self._digests(texts)
        if len(digests) == 1:
            return f"{lhs_sql} = %s", (*lhs_params, *digests)
        return f"{lhs_sql} IN ({', '.join(['%s'] * len(digests))})", (*lhs_params, *digests)


class _SearchExact(_SearchLookupMixin, Exact):
    def get_prep_lookup(self) -> Any:
        # None is kept, so Django turns exact=None into isnull on the source column.
        return self._search_text(self.rhs)

    def as_sql(self, compiler: SQLCompiler, connection: BaseDatabaseWrapper) -> _AsSqlType:
        return self._match_sql(compiler, connection, [self.rhs])


class _SearchIn(_SearchLookupMixin, In):
    def get_prep_lookup(self) -> Any:
        if hasattr(self.rhs, "resolve_expression"):
            raise FieldError(
                f"{self.lhs.output_field} is encrypted and can only be compared with a list of Python values."
            )
        # None never matches in SQL IN, so it is dropped, as Django does.
        texts = {self._search_text(value) for value in self.rhs if value is not None}
        texts.discard(None)
        return tuple(sorted(texts))

    def as_sql(self, compiler: SQLCompiler, connection: BaseDatabaseWrapper) -> _AsSqlType:
        if not self.rhs:
            raise EmptyResultSet
        return self._match_sql(compiler, connection, self.rhs)
