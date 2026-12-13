"""Re-encrypt stored values of encrypted fields with the first key in FIELD_ENCRYPTION_KEY.

See features/encrypted-fields/adr/0006-rotate-stored-tokens.md.
"""

from __future__ import annotations

import dataclasses
from typing import Any, cast

import cryptography.fernet
from django.apps import apps
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import DEFAULT_DB_ALIAS, connections, router, transaction
from django.db.backends.base.base import BaseDatabaseWrapper
from django.db.models import ExpressionWrapper, F, Model, TextField

from encrypted_model_fields.fields import (
    EncryptedMixin,
    _allow_plaintext,
    _looks_like_fernet_token,
    get_crypter,
    parse_key,
)

# How many undecryptable primary keys to list per field.
_MAX_LISTED_KEYS = 20

# What _new_token found for a stored value.
_CURRENT = "current"
_ROTATE = "rotate"
_ENCRYPT = "encrypt"
_UNDECRYPTABLE = "undecryptable"


@dataclasses.dataclass
class _FieldResult:
    rotated: int = 0
    current: int = 0
    changed: int = 0
    encrypted: int = 0
    undecryptable: list[Any] = dataclasses.field(default_factory=list)


class Command(BaseCommand):
    help = (
        "Re-encrypts every stored value of every encrypted field with the first key in "
        "FIELD_ENCRYPTION_KEY. Run it after adding a new key at the front of the list; "
        "then the old keys can be removed."
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "labels",
            nargs="*",
            metavar="app_label[.ModelName]",
            help="Limit rotation to these apps or models. Default: every installed model.",
        )
        parser.add_argument(
            "--batch-size",
            type=int,
            default=1000,
            help="Rows read and written per batch and transaction (default 1000).",
        )
        parser.add_argument(
            "--database",
            default=DEFAULT_DB_ALIAS,
            help='The database to rotate (default "default").',
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Count the values that would change, without writing anything.",
        )

    def handle(
        self, *args: Any, labels: list[str], batch_size: int, database: str, dry_run: bool, **options: Any
    ) -> None:
        if batch_size < 1:
            raise CommandError("--batch-size must be a positive integer.")
        if database not in connections:
            raise CommandError(f"Unknown database {database!r}.")
        try:
            self.crypter = get_crypter()
        except ImproperlyConfigured as e:
            raise CommandError(str(e)) from e
        self.primary = parse_key(_first_key(settings.FIELD_ENCRYPTION_KEY))
        self.dry_run = dry_run
        self.allow_plaintext = _allow_plaintext()
        self.verbosity = options["verbosity"]

        results: dict[str, _FieldResult] = {}
        for model in self._models(labels, database):
            self._rotate_model(model, database, batch_size, results)

        self._report(results)
        undecryptable = sum(len(result.undecryptable) for result in results.values())
        if undecryptable:
            raise CommandError(
                f"{undecryptable} value(s) could not be decrypted with any key in FIELD_ENCRYPTION_KEY "
                "and were left unchanged."
            )

    def _models(self, labels: list[str], database: str) -> list[type[Model]]:
        """Return the concrete, managed models to rotate on this database, in label order."""
        if labels:
            models: list[type[Model]] = []
            for label in labels:
                app_label, _, model_name = label.partition(".")
                try:
                    app_config = apps.get_app_config(app_label)
                    models.extend([app_config.get_model(model_name)] if model_name else app_config.get_models())
                except LookupError as e:
                    raise CommandError(str(e)) from e
        else:
            models = apps.get_models()
        selected = []
        for model in dict.fromkeys(models):
            if model._meta.proxy or not model._meta.managed or not router.allow_migrate_model(database, model):
                continue
            if not _encrypted_fields(model):
                continue
            if isinstance(model._meta.pk, EncryptedMixin):
                self.stderr.write(f"Skipping {model._meta.label}: its primary key is encrypted.")
                continue
            selected.append(model)
        return sorted(selected, key=lambda model: model._meta.label)

    def _rotate_model(
        self, model: type[Model], database: str, batch_size: int, results: dict[str, _FieldResult]
    ) -> None:
        fields = _encrypted_fields(model)
        for field in fields:
            results[f"{model._meta.label}.{field.name}"] = _FieldResult()
        # Read the stored tokens: a TextField output skips the fields' decryption.
        raw = {
            f"rotate_raw_{i}": ExpressionWrapper(F(field.name), output_field=TextField())
            for i, field in enumerate(fields)
        }
        queryset = model._base_manager.using(database).annotate(**raw).order_by("pk")
        connection = connections[database]
        pk_field = model._meta.pk
        last_pk = None
        while True:
            batch = queryset if last_pk is None else queryset.filter(pk__gt=last_pk)
            rows = list(batch.values_list("pk", *raw)[:batch_size])
            if not rows:
                break
            last_pk = rows[-1][0]
            with transaction.atomic(using=database):
                for pk, *tokens in rows:
                    db_pk = pk_field.get_db_prep_value(pk, connection)
                    for field, token in zip(fields, tokens, strict=True):
                        self._rotate_value(model, field, pk, db_pk, token, connection, results)

    def _rotate_value(
        self,
        model: type[Model],
        field: EncryptedMixin[Any, Any],
        pk: Any,
        db_pk: Any,
        token: str | bytes | None,
        connection: BaseDatabaseWrapper,
        results: dict[str, _FieldResult],
    ) -> None:
        result = results[f"{model._meta.label}.{field.name}"]
        if token is None:
            return
        if isinstance(token, bytes):
            token = token.decode("utf-8")
        status, new_token = self._new_token(token, self.allow_plaintext and field._plaintext_supported)
        if status == _CURRENT:
            result.current += 1
        elif status == _UNDECRYPTABLE:
            result.undecryptable.append(pk)
        # Rotated and encrypted values always have a new token.
        elif self.dry_run or _write_if_unchanged(model, field, db_pk, token, cast(str, new_token), connection):
            if status == _ENCRYPT:
                result.encrypted += 1
            else:
                result.rotated += 1
        else:
            result.changed += 1

    def _new_token(self, token: str, plaintext_allowed: bool) -> tuple[str, str | None]:
        """Return (status, new token): the token re-encrypted with the first key, if it needs it."""
        data = token.encode("utf-8")
        try:
            self.primary.decrypt(data)
            return _CURRENT, None
        except cryptography.fernet.InvalidToken:
            pass
        try:
            return _ROTATE, self.crypter.rotate(data).decode("utf-8")
        except cryptography.fernet.InvalidToken:
            pass
        # The same rule as loading: plaintext only if allowed and not shaped like a token.
        if plaintext_allowed and not _looks_like_fernet_token(token):
            return _ENCRYPT, self.crypter.encrypt(data).decode("utf-8")
        return _UNDECRYPTABLE, None

    def _report(self, results: dict[str, _FieldResult]) -> None:
        rotated_label = "would be rotated" if self.dry_run else "rotated"
        totals = _FieldResult()
        for name, result in results.items():
            totals.rotated += result.rotated
            totals.current += result.current
            totals.changed += result.changed
            totals.encrypted += result.encrypted
            totals.undecryptable += result.undecryptable
            if self.verbosity >= 1:
                self.stdout.write(f"{name}: {self._summary(result, rotated_label)}")
            if result.undecryptable:
                listed = ", ".join(str(pk) for pk in result.undecryptable[:_MAX_LISTED_KEYS])
                more = len(result.undecryptable) - _MAX_LISTED_KEYS
                suffix = f" and {more} more" if more > 0 else ""
                self.stderr.write(f"{name}: could not decrypt the values with primary keys {listed}{suffix}.")
        if self.verbosity >= 1:
            prefix = "Dry run, nothing written. " if self.dry_run else ""
            self.stdout.write(f"{prefix}Total: {self._summary(totals, rotated_label)}")

    def _summary(self, result: _FieldResult, rotated_label: str) -> str:
        summary = (
            f"{result.rotated} {rotated_label}, {result.current} already current, "
            f"{result.changed} changed during the run, {len(result.undecryptable)} undecryptable"
        )
        if self.allow_plaintext:
            encrypted_label = "would be encrypted" if self.dry_run else "encrypted"
            summary += f", {result.encrypted} plaintext {encrypted_label}"
        return summary


def _first_key(configured: Any) -> Any:
    return configured[0] if isinstance(configured, (list, tuple)) else configured


def _encrypted_fields(model: type[Model]) -> list[EncryptedMixin[Any, Any]]:
    """Return the model's own concrete encrypted fields (inherited ones belong to the parent)."""
    return [field for field in model._meta.local_concrete_fields if isinstance(field, EncryptedMixin)]


def _write_if_unchanged(
    model: type[Model],
    field: EncryptedMixin[Any, Any],
    db_pk: Any,
    old_token: str,
    new_token: str,
    connection: BaseDatabaseWrapper,
) -> bool:
    """Write new_token only if the column still holds old_token; return True if written."""
    quote = connection.ops.quote_name
    # Encrypted fields are concrete, so they have a column.
    column = cast(str, field.column)
    sql = (
        f"UPDATE {quote(model._meta.db_table)} SET {quote(column)} = %s "
        f"WHERE {quote(cast(str, model._meta.pk.column))} = %s AND {quote(column)} = %s"
    )
    with connection.cursor() as cursor:
        cursor.execute(sql, [new_token, db_pk, old_token])
        return bool(cursor.rowcount == 1)
