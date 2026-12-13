"""Fill in or recompute the digests stored by EncryptedSearchIndex fields.

See features/encrypted-fields/adr/0007-exact-match-search-index.md. It works like
rotate_encryption_keys (adr/0006-rotate-stored-tokens.md): it reads stored tokens and
writes with conditional updates, without save().
"""

from __future__ import annotations

import dataclasses
from typing import Any, cast

import cryptography.fernet
from django.apps import apps
from django.core.exceptions import ImproperlyConfigured
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import DEFAULT_DB_ALIAS, connections, router, transaction
from django.db.backends.base.base import BaseDatabaseWrapper
from django.db.models import ExpressionWrapper, F, Field, Model, TextField

from encrypted_model_fields.fields import (
    EncryptedMixin,
    EncryptedSearchIndex,
    _allow_plaintext,
    _get_search_keys,
    _looks_like_fernet_token,
    _search_digest,
    get_crypter,
)

# How many undecryptable primary keys to list per index.
_MAX_LISTED_KEYS = 20


@dataclasses.dataclass
class _IndexResult:
    updated: int = 0
    current: int = 0
    changed: int = 0
    undecryptable: list[Any] = dataclasses.field(default_factory=list)


class Command(BaseCommand):
    help = (
        "Computes the digest stored by every EncryptedSearchIndex from its encrypted source field. "
        "Run it after adding an index to a table with rows, after changing FIELD_ENCRYPTION_SEARCH_KEY, "
        "or after changing an index's context."
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "labels",
            nargs="*",
            metavar="app_label[.ModelName[.field]]",
            help=(
                "Limit the rebuild to these apps, models, or fields (an index or its source field). "
                "Default: every installed model."
            ),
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
            help='The database to rebuild (default "default").',
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Count the digests that are missing or out of date, without writing anything.",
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
            _get_search_keys()
        except ImproperlyConfigured as e:
            raise CommandError(str(e)) from e
        self.dry_run = dry_run
        self.allow_plaintext = _allow_plaintext()
        self.verbosity = options["verbosity"]

        results: dict[str, _IndexResult] = {}
        for model, indexes in self._targets(labels, database):
            self._rebuild_model(model, indexes, database, batch_size, results)

        self._report(results)
        undecryptable = sum(len(result.undecryptable) for result in results.values())
        if undecryptable:
            raise CommandError(
                f"{undecryptable} source value(s) could not be decrypted with any key in FIELD_ENCRYPTION_KEY; "
                "their digests were left unchanged."
            )

    def _targets(
        self, labels: list[str], database: str
    ) -> list[tuple[type[Model], list[EncryptedSearchIndex[Any, Any]]]]:
        """Return (model, indexes) pairs to rebuild on this database, in label order."""
        selected: dict[type[Model], list[EncryptedSearchIndex[Any, Any]]] = {}
        for model, field_name in self._labelled_models(labels):
            if model._meta.proxy or not model._meta.managed or not router.allow_migrate_model(database, model):
                continue
            indexes = [
                index
                for index in _search_indexes(model)
                if field_name is None or field_name in (index.name, index.source)
            ]
            if field_name is not None and not indexes:
                raise CommandError(
                    f"{model._meta.label}.{field_name} is not an EncryptedSearchIndex or the source of one."
                )
            if not indexes:
                continue
            if isinstance(model._meta.pk, EncryptedMixin):
                self.stderr.write(f"Skipping {model._meta.label}: its primary key is encrypted.")
                continue
            selected.setdefault(model, [])
            selected[model].extend(index for index in indexes if index not in selected[model])
        return sorted(selected.items(), key=lambda item: item[0]._meta.label)

    def _labelled_models(self, labels: list[str]) -> list[tuple[type[Model], str | None]]:
        if not labels:
            return [(model, None) for model in apps.get_models()]
        models: list[tuple[type[Model], str | None]] = []
        for label in labels:
            app_label, _, rest = label.partition(".")
            model_name, _, field_name = rest.partition(".")
            try:
                app_config = apps.get_app_config(app_label)
                if model_name:
                    models.append((app_config.get_model(model_name), field_name or None))
                else:
                    models.extend((model, None) for model in app_config.get_models())
            except LookupError as e:
                raise CommandError(str(e)) from e
        return models

    def _rebuild_model(
        self,
        model: type[Model],
        indexes: list[EncryptedSearchIndex[Any, Any]],
        database: str,
        batch_size: int,
        results: dict[str, _IndexResult],
    ) -> None:
        for index in indexes:
            results[f"{model._meta.label}.{index.name}"] = _IndexResult()
        # Read the stored source tokens (a TextField output skips decryption) and the
        # stored digests (values_list does not use the index's computed value).
        raw = {
            f"rebuild_raw_{i}": ExpressionWrapper(F(index.source), output_field=TextField())
            for i, index in enumerate(indexes)
        }
        queryset = model._base_manager.using(database).annotate(**raw).order_by("pk")
        columns = [name for i, index in enumerate(indexes) for name in (f"rebuild_raw_{i}", index.attname)]
        connection = connections[database]
        pk_field = model._meta.pk
        last_pk = None
        while True:
            batch = queryset if last_pk is None else queryset.filter(pk__gt=last_pk)
            rows = list(batch.values_list("pk", *columns)[:batch_size])
            if not rows:
                break
            last_pk = rows[-1][0]
            with transaction.atomic(using=database):
                for pk, *values in rows:
                    db_pk = pk_field.get_db_prep_value(pk, connection)
                    for i, index in enumerate(indexes):
                        token, stored = values[2 * i], values[2 * i + 1]
                        self._rebuild_value(model, index, pk, db_pk, token, stored, connection, results)

    def _rebuild_value(
        self,
        model: type[Model],
        index: EncryptedSearchIndex[Any, Any],
        pk: Any,
        db_pk: Any,
        token: str | bytes | None,
        stored: str | None,
        connection: BaseDatabaseWrapper,
        results: dict[str, _IndexResult],
    ) -> None:
        result = results[f"{model._meta.label}.{index.name}"]
        if isinstance(token, bytes):
            token = token.decode("utf-8")
        try:
            expected = self._digest(index, token, connection)
        except cryptography.fernet.InvalidToken:
            result.undecryptable.append(pk)
            return
        if expected == stored:
            result.current += 1
        elif self.dry_run or _write_if_unchanged(model, index, db_pk, token, stored, expected, connection):
            result.updated += 1
        else:
            result.changed += 1

    def _digest(
        self, index: EncryptedSearchIndex[Any, Any], token: str | None, connection: BaseDatabaseWrapper
    ) -> str | None:
        """Return the digest for a stored source token, or raise InvalidToken."""
        if token is None:
            return None
        # _targets() only selects indexes, whose E001 check requires an encrypted source.
        source = cast(EncryptedMixin[Any, Any], index.model._meta.get_field(index.source))
        try:
            plaintext = self.crypter.decrypt(token.encode("utf-8")).decode("utf-8")
        except cryptography.fernet.InvalidToken:
            # The same rule as loading: plaintext only if allowed and not shaped like a token.
            if not (self.allow_plaintext and source._plaintext_supported) or _looks_like_fernet_token(token):
                raise
            plaintext = token
        text = source._search_text(source._from_db_plaintext(plaintext, connection))
        return None if text is None else _search_digest(text, index.search_context)

    def _report(self, results: dict[str, _IndexResult]) -> None:
        updated_label = "would be updated" if self.dry_run else "updated"
        totals = _IndexResult()
        for name, result in results.items():
            totals.updated += result.updated
            totals.current += result.current
            totals.changed += result.changed
            totals.undecryptable += result.undecryptable
            if self.verbosity >= 1:
                self.stdout.write(f"{name}: {_summary(result, updated_label)}")
            if result.undecryptable:
                listed = ", ".join(str(pk) for pk in result.undecryptable[:_MAX_LISTED_KEYS])
                more = len(result.undecryptable) - _MAX_LISTED_KEYS
                suffix = f" and {more} more" if more > 0 else ""
                self.stderr.write(f"{name}: could not decrypt the source values with primary keys {listed}{suffix}.")
        if self.verbosity >= 1:
            prefix = "Dry run, nothing written. " if self.dry_run else ""
            self.stdout.write(f"{prefix}Total: {_summary(totals, updated_label)}")


def _summary(result: _IndexResult, updated_label: str) -> str:
    return (
        f"{result.updated} {updated_label}, {result.current} already current, "
        f"{result.changed} changed during the run, {len(result.undecryptable)} undecryptable"
    )


def _search_indexes(model: type[Model]) -> list[EncryptedSearchIndex[Any, Any]]:
    """Return the model's own search indexes (inherited ones belong to the parent)."""
    return [field for field in model._meta.local_concrete_fields if isinstance(field, EncryptedSearchIndex)]


def _write_if_unchanged(
    model: type[Model],
    index: EncryptedSearchIndex[Any, Any],
    db_pk: Any,
    token: str | None,
    old_digest: str | None,
    new_digest: str | None,
    connection: BaseDatabaseWrapper,
) -> bool:
    """Write new_digest only if the row still holds the token and digest that were read.

    The token condition applies when the source is in the same table; it catches a
    source changed by QuerySet.update(), which does not touch the index.
    """
    quote = connection.ops.quote_name
    conditions = [f"{quote(cast(str, model._meta.pk.column))} = %s"]
    params: list[Any] = [new_digest, db_pk]
    for column, value in ((index.column, old_digest), (_same_table_source_column(model, index), token)):
        if column is None:
            continue
        if value is None:
            conditions.append(f"{quote(column)} IS NULL")
        else:
            conditions.append(f"{quote(column)} = %s")
            params.append(value)
    index_column = cast(str, index.column)  # Search indexes are concrete, so they have a column.
    sql = f"UPDATE {quote(model._meta.db_table)} SET {quote(index_column)} = %s WHERE {' AND '.join(conditions)}"
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        return bool(cursor.rowcount == 1)


def _same_table_source_column(model: type[Model], index: EncryptedSearchIndex[Any, Any]) -> str | None:
    source = cast("Field[Any, Any]", model._meta.get_field(index.source))
    return source.column if source in model._meta.local_concrete_fields else None
