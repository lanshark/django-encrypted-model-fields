import datetime
import io
from unittest import mock

import cryptography.fernet
from django.core.management import CommandError, call_command
from django.db import connection
from django.test import TestCase

from encrypted_model_fields.management.commands import rotate_encryption_keys

from . import models

KEY_A = cryptography.fernet.Fernet.generate_key().decode()
KEY_B = cryptography.fernet.Fernet.generate_key().decode()
KEY_C = cryptography.fernet.Fernet.generate_key().decode()

# Fields written in the tests, with values of several types.
VALUES = {
    "enc_char_field": "secret",
    "enc_text_field": "more text",
    "enc_integer_field": -5,
    "enc_boolean_field": False,
    "enc_datetime_field": datetime.datetime(2020, 1, 2, 3, 4, 5, tzinfo=datetime.timezone.utc),
    "enc_json_field": {"a": [1, None]},
}


def _stored(model, pk, name: str) -> str | None:
    """Return the raw column value, without the field's decryption."""
    column = model._meta.get_field(name).column
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT {column} FROM {model._meta.db_table} WHERE id = %s", [pk])
        value = cursor.fetchone()[0]
    return value.decode("utf-8") if isinstance(value, bytes) else value


def _rotate(*args, **options) -> tuple[str, str]:
    out, err = io.StringIO(), io.StringIO()
    call_command("rotate_encryption_keys", *args, stdout=out, stderr=err, **options)
    return out.getvalue(), err.getvalue()


def _decrypts_with(key: str, token: str) -> bool:
    try:
        cryptography.fernet.Fernet(key).decrypt(token.encode())
    except cryptography.fernet.InvalidToken:
        return False
    return True


class TestRotateEncryptionKeys(TestCase):
    def _create_with_key_a(self, count: int = 1) -> list[int]:
        with self.settings(FIELD_ENCRYPTION_KEY=KEY_A):
            return [models.TestModel.objects.create(**VALUES).pk for _ in range(count)]

    def test_rotates_to_the_first_key(self):
        pks = self._create_with_key_a(2)
        with self.settings(FIELD_ENCRYPTION_KEY=[KEY_B, KEY_A]):
            out, err = _rotate("testapp.TestModel")
        self.assertIn(
            "testapp.TestModel.enc_char_field: 2 rotated, 0 already current, 0 changed during the run, 0 undecryptable",
            out,
        )
        self.assertEqual(err, "")
        with self.settings(FIELD_ENCRYPTION_KEY=KEY_B):
            for pk in pks:
                inst = models.TestModel.objects.get(pk=pk)
                for name, value in VALUES.items():
                    with self.subTest(pk=pk, field=name):
                        self.assertEqual(getattr(inst, name), value)
                        self.assertTrue(_decrypts_with(KEY_B, _stored(models.TestModel, pk, name)))

    def test_second_run_rotates_nothing(self):
        (pk,) = self._create_with_key_a()
        with self.settings(FIELD_ENCRYPTION_KEY=[KEY_B, KEY_A]):
            _rotate()
            before = _stored(models.TestModel, pk, "enc_char_field")
            out, _ = _rotate()
        self.assertIn("Total: 0 rotated", out)
        self.assertEqual(_stored(models.TestModel, pk, "enc_char_field"), before)

    def test_null_values_are_skipped(self):
        (pk,) = self._create_with_key_a()
        with self.settings(FIELD_ENCRYPTION_KEY=[KEY_B, KEY_A]):
            out, _ = _rotate("testapp.TestModel")
        self.assertIsNone(_stored(models.TestModel, pk, "enc_float_field"))
        self.assertIn("testapp.TestModel.enc_float_field: 0 rotated, 0 already current", out)

    def test_auto_now_fields_are_not_changed(self):
        (pk,) = self._create_with_key_a()
        with self.settings(FIELD_ENCRYPTION_KEY=KEY_A):
            models.TestModel.objects.filter(pk=pk).update(enc_date_now_field=datetime.date(2000, 1, 1))
        with self.settings(FIELD_ENCRYPTION_KEY=[KEY_B, KEY_A]):
            _rotate()
        with self.settings(FIELD_ENCRYPTION_KEY=KEY_B):
            self.assertEqual(models.TestModel.objects.get(pk=pk).enc_date_now_field, datetime.date(2000, 1, 1))

    def test_dry_run_writes_nothing(self):
        (pk,) = self._create_with_key_a()
        before = _stored(models.TestModel, pk, "enc_char_field")
        with self.settings(FIELD_ENCRYPTION_KEY=[KEY_B, KEY_A]):
            out, _ = _rotate(dry_run=True)
        self.assertIn("testapp.TestModel.enc_char_field: 1 would be rotated", out)
        self.assertIn("Dry run, nothing written.", out)
        self.assertEqual(_stored(models.TestModel, pk, "enc_char_field"), before)

    def test_batches(self):
        pks = self._create_with_key_a(5)
        with self.settings(FIELD_ENCRYPTION_KEY=[KEY_B, KEY_A]):
            out, _ = _rotate("testapp.TestModel", batch_size=2)
        self.assertIn("testapp.TestModel.enc_char_field: 5 rotated", out)
        for pk in pks:
            self.assertTrue(_decrypts_with(KEY_B, _stored(models.TestModel, pk, "enc_char_field")))

    def test_row_changed_during_the_run_is_not_overwritten(self):
        (pk,) = self._create_with_key_a()
        original = rotate_encryption_keys.Command._new_token

        def change_row_first(command, token, plaintext_allowed):
            if token == _stored(models.TestModel, pk, "enc_char_field"):
                models.TestModel.objects.filter(pk=pk).update(enc_char_field="written meanwhile")
            return original(command, token, plaintext_allowed)

        with (
            self.settings(FIELD_ENCRYPTION_KEY=[KEY_B, KEY_A]),
            mock.patch.object(rotate_encryption_keys.Command, "_new_token", change_row_first),
        ):
            out, _ = _rotate("testapp.TestModel")
            self.assertEqual(models.TestModel.objects.get(pk=pk).enc_char_field, "written meanwhile")
        self.assertIn("testapp.TestModel.enc_char_field: 0 rotated, 0 already current, 1 changed during the run", out)

    def test_undecryptable_values_are_reported_and_kept(self):
        (good,) = self._create_with_key_a()
        with self.settings(FIELD_ENCRYPTION_KEY=KEY_C):
            bad = models.TestModel.objects.create(**VALUES).pk
        before = _stored(models.TestModel, bad, "enc_char_field")
        with self.settings(FIELD_ENCRYPTION_KEY=[KEY_B, KEY_A]):
            with self.assertRaisesMessage(CommandError, "could not be decrypted"):
                _rotate("testapp.TestModel")
        self.assertEqual(_stored(models.TestModel, bad, "enc_char_field"), before)
        self.assertTrue(_decrypts_with(KEY_B, _stored(models.TestModel, good, "enc_char_field")))

    def test_undecryptable_primary_keys_are_listed(self):
        with self.settings(FIELD_ENCRYPTION_KEY=KEY_C):
            bad = models.TestModel.objects.create(**VALUES).pk
        out, err = io.StringIO(), io.StringIO()
        with self.settings(FIELD_ENCRYPTION_KEY=[KEY_B, KEY_A]), self.assertRaises(CommandError):
            call_command("rotate_encryption_keys", "testapp.TestModel", stdout=out, stderr=err)
        self.assertIn(
            f"testapp.TestModel.enc_char_field: could not decrypt the values with primary keys {bad}.", err.getvalue()
        )
        self.assertNotIn("secret", out.getvalue() + err.getvalue())

    def test_inherited_fields_are_rotated_once(self):
        with self.settings(FIELD_ENCRYPTION_KEY=KEY_A):
            inst = models.InheritedModel.objects.create(enc_extra_field="extra", **VALUES)
        with self.settings(FIELD_ENCRYPTION_KEY=[KEY_B, KEY_A]):
            out, _ = _rotate("testapp")
        self.assertIn("testapp.TestModel.enc_char_field: 1 rotated", out)
        self.assertIn("testapp.InheritedModel.enc_extra_field: 1 rotated", out)
        self.assertNotIn("testapp.InheritedModel.enc_char_field", out)
        with self.settings(FIELD_ENCRYPTION_KEY=KEY_B):
            loaded = models.InheritedModel.objects.get(pk=inst.pk)
            self.assertEqual((loaded.enc_char_field, loaded.enc_extra_field), ("secret", "extra"))

    def test_unknown_labels(self):
        for label in ("nope", "testapp.Nope"):
            with self.subTest(label=label), self.assertRaises(CommandError):
                _rotate(label)

    def test_invalid_options(self):
        with self.assertRaisesMessage(CommandError, "--batch-size"):
            _rotate(batch_size=0)
        with self.assertRaisesMessage(CommandError, "Unknown database"):
            _rotate(database="nope")

    def test_single_key_rotates_nothing(self):
        self._create_with_key_a()
        with self.settings(FIELD_ENCRYPTION_KEY=KEY_A):
            out, _ = _rotate()
        self.assertIn("Total: 0 rotated", out)

    def test_missing_key_is_a_command_error(self):
        with self.settings(FIELD_ENCRYPTION_KEY=None), self.assertRaisesMessage(CommandError, "FIELD_ENCRYPTION_KEY"):
            _rotate()


class TestRotatePlaintext(TestCase):
    def _create_plaintext(self) -> int:
        """Create a row whose enc_char_field holds plaintext, as an unmigrated column would."""
        with self.settings(FIELD_ENCRYPTION_KEY=KEY_A):
            pk = models.TestModel.objects.create(**VALUES).pk
        table = models.TestModel._meta.db_table
        with connection.cursor() as cursor:
            cursor.execute(f"UPDATE {table} SET enc_char_field = %s WHERE id = %s", ["plain value", pk])
        return pk

    def test_plaintext_is_encrypted_when_allowed(self):
        pk = self._create_plaintext()
        with self.settings(FIELD_ENCRYPTION_KEY=[KEY_B, KEY_A], FIELD_ENCRYPTION_ALLOW_PLAINTEXT=True):
            out, err = _rotate("testapp.TestModel")
        self.assertIn(
            "testapp.TestModel.enc_char_field: 0 rotated, 0 already current, 0 changed during the run, "
            "0 undecryptable, 1 plaintext encrypted",
            out,
        )
        self.assertIn("testapp.TestModel.enc_text_field: 1 rotated", out)
        self.assertEqual(err, "")
        self.assertTrue(_decrypts_with(KEY_B, _stored(models.TestModel, pk, "enc_char_field")))
        with self.settings(FIELD_ENCRYPTION_KEY=KEY_B):
            self.assertEqual(models.TestModel.objects.get(pk=pk).enc_char_field, "plain value")

    def test_plaintext_dry_run(self):
        pk = self._create_plaintext()
        with self.settings(FIELD_ENCRYPTION_KEY=[KEY_B, KEY_A], FIELD_ENCRYPTION_ALLOW_PLAINTEXT=True):
            out, _ = _rotate("testapp.TestModel", dry_run=True)
        self.assertIn("1 plaintext would be encrypted", out)
        self.assertEqual(_stored(models.TestModel, pk, "enc_char_field"), "plain value")

    def test_plaintext_is_undecryptable_when_not_allowed(self):
        pk = self._create_plaintext()
        with self.settings(FIELD_ENCRYPTION_KEY=[KEY_B, KEY_A]), self.assertRaises(CommandError):
            out, _ = _rotate("testapp.TestModel")
        self.assertEqual(_stored(models.TestModel, pk, "enc_char_field"), "plain value")

    def test_undecryptable_token_is_not_treated_as_plaintext(self):
        with self.settings(FIELD_ENCRYPTION_KEY=KEY_C):
            pk = models.TestModel.objects.create(**VALUES).pk
        before = _stored(models.TestModel, pk, "enc_char_field")
        with (
            self.settings(FIELD_ENCRYPTION_KEY=[KEY_B, KEY_A], FIELD_ENCRYPTION_ALLOW_PLAINTEXT=True),
            self.assertRaisesMessage(CommandError, "could not be decrypted"),
        ):
            _rotate("testapp.TestModel")
        self.assertEqual(_stored(models.TestModel, pk, "enc_char_field"), before)
