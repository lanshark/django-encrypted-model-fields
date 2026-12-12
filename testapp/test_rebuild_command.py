"""manage.py rebuild_search_indexes (features/encrypted-fields/adr/0007-exact-match-search-index.md)."""

import base64
import datetime
import io
import uuid
from decimal import Decimal
from unittest import mock

import cryptography.fernet
from django.core.management import CommandError, call_command
from django.db import connection
from django.test import TestCase, override_settings

from encrypted_model_fields.management.commands import rebuild_search_indexes

from . import models

SEARCH_A = base64.urlsafe_b64encode(bytes(range(32))).decode("ascii")
SEARCH_B = base64.urlsafe_b64encode(bytes(range(32, 64))).decode("ascii")

Search = models.SearchModel
WRONG = "0" * 64
INDEXES = ["email_index", "code_index", "number_index", "amount_index", "moment_index", "day_index", "token_index"]


def _rebuild(*args, **options) -> tuple[str, str]:
    out, err = io.StringIO(), io.StringIO()
    call_command("rebuild_search_indexes", *args, stdout=out, stderr=err, **options)
    return out.getvalue(), err.getvalue()


def _stored(pk, name: str):
    return Search.objects.filter(pk=pk).values_list(name, flat=True).get()


def _write_column(pk, name: str, value) -> None:
    """Write a raw column value, bypassing the fields."""
    quote = connection.ops.quote_name
    column = Search._meta.get_field(name).column
    with connection.cursor() as cursor:
        cursor.execute(f"UPDATE {quote(Search._meta.db_table)} SET {quote(column)} = %s WHERE id = %s", [value, pk])


def _full_row(**overrides) -> Search:
    values = {
        "email": "alice@example.com",
        "code": "A1",
        "number": 30,
        "amount": Decimal("1.5"),
        "moment": datetime.datetime(2026, 12, 12, 15, 30, tzinfo=datetime.timezone.utc),
        "day": datetime.date(2026, 12, 12),
        "token": uuid.UUID("12345678-1234-5678-1234-567812345678"),
    }
    values.update(overrides)
    return Search.objects.create(**values)


class RebuildTests(TestCase):
    def test_rows_saved_normally_are_current_for_every_field_type(self):
        _full_row()
        out, err = _rebuild("testapp.SearchModel")
        for name in INDEXES:
            self.assertIn(f"testapp.SearchModel.{name}: 0 updated, 1 already current", out)
        self.assertEqual(err, "")

    def test_recomputes_missing_and_wrong_digests(self):
        obj = _full_row()
        expected = {name: _stored(obj.pk, name) for name in INDEXES}
        for name in INDEXES:
            # code_index is NOT NULL, so it gets a wrong digest instead of NULL.
            _write_column(obj.pk, name, WRONG if name == "code_index" else None)
        out, _ = _rebuild("testapp")
        self.assertIn("Total: 7 updated, 0 already current, 0 changed during the run, 0 undecryptable", out)
        for name in INDEXES:
            self.assertEqual(_stored(obj.pk, name), expected[name], name)
        self.assertEqual(Search.objects.get(email="alice@example.com"), obj)

    def test_second_run_updates_nothing(self):
        obj = _full_row()
        _write_column(obj.pk, "email_index", None)
        _rebuild()
        out, _ = _rebuild()
        self.assertIn("Total: 0 updated", out)

    def test_new_search_key(self):
        with override_settings(FIELD_ENCRYPTION_SEARCH_KEY=SEARCH_A):
            obj = Search.objects.create(email="alice@example.com", code="A1")
        with override_settings(FIELD_ENCRYPTION_SEARCH_KEY=[SEARCH_B, SEARCH_A]):
            out, _ = _rebuild("testapp.SearchModel.email")
        self.assertIn("testapp.SearchModel.email_index: 1 updated", out)
        with override_settings(FIELD_ENCRYPTION_SEARCH_KEY=SEARCH_B):
            self.assertEqual(Search.objects.get(email="alice@example.com"), obj)

    def test_changed_context(self):
        obj = Search.objects.create(email="alice@example.com", code="A1")
        index = Search._meta.get_field("email_index")
        with mock.patch.object(index, "context", "testapp.renamed.email"):
            out, _ = _rebuild("testapp.SearchModel.email_index")
            self.assertIn("testapp.SearchModel.email_index: 1 updated", out)
            self.assertEqual(Search.objects.get(email="alice@example.com"), obj)

    def test_repairs_an_index_left_stale_by_update(self):
        obj = Search.objects.create(email="alice@example.com", code="A1")
        Search.objects.filter(pk=obj.pk).update(email="bob@example.com")
        self.assertFalse(Search.objects.filter(email="bob@example.com").exists())
        out, _ = _rebuild(dry_run=True)
        self.assertIn("Dry run, nothing written. Total: 1 would be updated", out)
        self.assertFalse(Search.objects.filter(email="bob@example.com").exists())
        _rebuild()
        self.assertEqual(Search.objects.get(email="bob@example.com"), obj)

    def test_null_source_clears_a_stale_digest(self):
        obj = Search.objects.create(email="alice@example.com", code="A1")
        Search.objects.filter(pk=obj.pk).update(email=None)
        _rebuild()
        self.assertIsNone(_stored(obj.pk, "email_index"))

    def test_batches(self):
        objs = [Search.objects.create(code=f"C{i}") for i in range(5)]
        for obj in objs:
            _write_column(obj.pk, "code_index", WRONG)
        out, _ = _rebuild("testapp.SearchModel.code", batch_size=2)
        self.assertIn("testapp.SearchModel.code_index: 5 updated", out)

    def test_row_changed_during_the_run_is_not_overwritten(self):
        obj = Search.objects.create(email="alice@example.com", code="A1")
        _write_column(obj.pk, "email_index", None)
        original = rebuild_search_indexes.Command._digest

        def change_row_first(command, index, token, conn):
            Search.objects.filter(pk=obj.pk).update(email="written meanwhile")
            return original(command, index, token, conn)

        with mock.patch.object(rebuild_search_indexes.Command, "_digest", change_row_first):
            out, _ = _rebuild("testapp.SearchModel.email")
        self.assertIn("testapp.SearchModel.email_index: 0 updated, 0 already current, 1 changed during the run", out)
        self.assertIsNone(_stored(obj.pk, "email_index"))

    def test_undecryptable_source_is_reported_and_kept(self):
        obj = Search.objects.create(email="alice@example.com", code="A1")
        before = _stored(obj.pk, "email_index")
        other_key = cryptography.fernet.Fernet(cryptography.fernet.Fernet.generate_key())
        _write_column(obj.pk, "email", other_key.encrypt(b"x").decode())
        with self.assertRaisesMessage(CommandError, "1 source value(s) could not be decrypted"):
            out = io.StringIO()
            err = io.StringIO()
            call_command("rebuild_search_indexes", "testapp.SearchModel", stdout=out, stderr=err)
        self.assertIn(f"could not decrypt the source values with primary keys {obj.pk}", err.getvalue())
        self.assertEqual(_stored(obj.pk, "email_index"), before)

    @override_settings(FIELD_ENCRYPTION_ALLOW_PLAINTEXT=True)
    def test_plaintext_source_when_allowed(self):
        obj = Search.objects.create(code="A1")
        _write_column(obj.pk, "email", "plain@example.com")
        out, _ = _rebuild("testapp.SearchModel.email")
        self.assertIn("1 updated", out)
        self.assertEqual(Search.objects.get(email="plain@example.com"), obj)

    def test_other_models_are_not_touched(self):
        models.TestModel.objects.create(enc_char_field="x", enc_text_field="y")
        out, _ = _rebuild()
        self.assertNotIn("TestModel", out)


class RebuildOptionTests(TestCase):
    def test_unknown_labels(self):
        for label in ("nope", "testapp.Nope", "testapp.SearchModel.nope", "testapp.SearchModel.id"):
            with self.subTest(label=label), self.assertRaises(CommandError):
                _rebuild(label)

    def test_invalid_options(self):
        with self.assertRaisesMessage(CommandError, "--batch-size must be a positive integer"):
            _rebuild(batch_size=0)
        with self.assertRaisesMessage(CommandError, "Unknown database"):
            _rebuild(database="nope")

    def test_missing_search_key_is_a_command_error(self):
        with (
            override_settings(FIELD_ENCRYPTION_SEARCH_KEY=None),
            self.assertRaisesMessage(CommandError, "FIELD_ENCRYPTION_SEARCH_KEY"),
        ):
            _rebuild()

    def test_quiet(self):
        Search.objects.create(code="A1")
        out, _ = _rebuild(verbosity=0)
        self.assertEqual(out, "")
