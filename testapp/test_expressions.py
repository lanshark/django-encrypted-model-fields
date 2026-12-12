import datetime
import decimal

from django.core.exceptions import FieldError
from django.db import connection, transaction
from django.db.models import F, Value
from django.db.models.functions import Concat, Lower
from django.test import TestCase

from encrypted_model_fields.fields import EncryptedCharField, decrypt_str

from . import models


def _create(**values) -> models.TestModel:
    return models.TestModel.objects.create(**{"enc_char_field": "c", "enc_text_field": "t", **values})


def _stored(inst: models.TestModel, name: str) -> str | None:
    """Return the raw column value, without the field's decryption."""
    column = models.TestModel._meta.get_field(name).column
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT {column} FROM {models.TestModel._meta.db_table} WHERE id = %s", [inst.pk])
        value = cursor.fetchone()[0]
    return value.decode("utf-8") if isinstance(value, bytes) else value


class TestAllowedExpressions(TestCase):
    def assertStoredEncrypted(self, inst, name, plaintext):
        stored = _stored(inst, name)
        self.assertTrue(stored.startswith("gAAAAA"), stored)
        self.assertEqual(decrypt_str(stored), plaintext)

    def test_update_with_value(self):
        inst = _create()
        models.TestModel.objects.filter(pk=inst.pk).update(enc_char_field=Value("x"), enc_integer_field=Value(5))
        inst.refresh_from_db()
        self.assertEqual(inst.enc_char_field, "x")
        self.assertEqual(inst.enc_integer_field, 5)
        self.assertStoredEncrypted(inst, "enc_char_field", "x")

    def test_create_with_value(self):
        inst = _create(enc_char_field=Value("x"))
        self.assertEqual(models.TestModel.objects.get(pk=inst.pk).enc_char_field, "x")
        self.assertStoredEncrypted(inst, "enc_char_field", "x")

    def test_save_with_value(self):
        inst = _create()
        inst.enc_char_field = Value("y")
        inst.save()
        self.assertEqual(models.TestModel.objects.get(pk=inst.pk).enc_char_field, "y")
        self.assertStoredEncrypted(inst, "enc_char_field", "y")

    def test_update_with_value_none(self):
        inst = _create(enc_integer_field=1)
        models.TestModel.objects.filter(pk=inst.pk).update(enc_integer_field=Value(None))
        self.assertIsNone(_stored(inst, "enc_integer_field"))

    def test_value_with_encrypted_output_field(self):
        inst = _create()
        models.TestModel.objects.filter(pk=inst.pk).update(enc_char_field=Value("z", output_field=EncryptedCharField()))
        self.assertEqual(models.TestModel.objects.get(pk=inst.pk).enc_char_field, "z")
        self.assertStoredEncrypted(inst, "enc_char_field", "z")

    def test_copy_between_encrypted_fields(self):
        inst = _create(enc_char_field="copied")
        models.TestModel.objects.filter(pk=inst.pk).update(enc_text_field=F("enc_char_field"))
        self.assertEqual(models.TestModel.objects.get(pk=inst.pk).enc_text_field, "copied")
        self.assertEqual(_stored(inst, "enc_text_field"), _stored(inst, "enc_char_field"))

    def test_bulk_update(self):
        first = _create(enc_char_field="a", enc_integer_field=1)
        second = _create(enc_char_field="b", enc_integer_field=2)
        when = datetime.datetime(2020, 1, 2, 3, 4, 5, tzinfo=datetime.timezone.utc)
        first.enc_char_field = "first"
        first.enc_integer_field = None
        first.enc_boolean_field = False
        first.enc_datetime_field = when
        first.enc_decimal_field = decimal.Decimal("1.5")
        first.enc_json_field = {"a": [1, None]}
        second.enc_char_field = "second"
        second.enc_integer_field = -7
        fields = [
            "enc_char_field",
            "enc_integer_field",
            "enc_boolean_field",
            "enc_datetime_field",
            "enc_decimal_field",
            "enc_json_field",
        ]
        models.TestModel.objects.bulk_update([first, second], fields)

        loaded = models.TestModel.objects.get(pk=first.pk)
        self.assertEqual(loaded.enc_char_field, "first")
        self.assertIsNone(loaded.enc_integer_field)
        self.assertIs(loaded.enc_boolean_field, False)
        self.assertEqual(loaded.enc_datetime_field, when)
        self.assertEqual(loaded.enc_decimal_field, decimal.Decimal("1.50"))
        self.assertEqual(loaded.enc_json_field, {"a": [1, None]})
        loaded = models.TestModel.objects.get(pk=second.pk)
        self.assertEqual(loaded.enc_char_field, "second")
        self.assertEqual(loaded.enc_integer_field, -7)
        self.assertStoredEncrypted(first, "enc_char_field", "first")
        self.assertStoredEncrypted(second, "enc_integer_field", "-7")


class TestDbPrepValue(TestCase):
    def test_get_db_prep_value_encrypts(self):
        # Django 5.2.0 prepares bulk_update()'s values with get_db_prep_value.
        field = models.TestModel._meta.get_field("enc_integer_field")
        token = field.get_db_prep_value(7, connection)
        self.assertTrue(token.startswith("gAAAAA"))
        self.assertEqual(decrypt_str(token), "7")
        self.assertIsNone(field.get_db_prep_value(None, connection))


class TestRejectedExpressions(TestCase):
    # Each rejected call runs in a savepoint: the error is raised inside Django's
    # atomic(savepoint=False) block, which would otherwise break the test transaction.
    def test_rejected_in_update(self):
        inst = _create(enc_char_field="keep")
        for expression in (F("id"), Lower("enc_char_field"), Concat(Value("a"), Value("b"))):
            with self.subTest(expression=expression):
                with (
                    self.assertRaisesMessage(FieldError, "testapp.TestModel.enc_char_field is encrypted"),
                    transaction.atomic(),
                ):
                    models.TestModel.objects.filter(pk=inst.pk).update(enc_char_field=expression)
                self.assertEqual(models.TestModel.objects.get(pk=inst.pk).enc_char_field, "keep")

    def test_rejected_in_create(self):
        with self.assertRaises(FieldError), transaction.atomic():
            _create(enc_char_field=Lower(Value("X")))
        self.assertFalse(models.TestModel.objects.exists())

    def test_rejected_in_save(self):
        inst = _create(enc_char_field="keep")
        inst.enc_char_field = Concat(Value("a"), Value("b"))
        with self.assertRaises(FieldError), transaction.atomic():
            inst.save()
        self.assertEqual(models.TestModel.objects.get(pk=inst.pk).enc_char_field, "keep")
