import datetime
import decimal
import math
import uuid

from django import forms
from django.core.exceptions import FieldError, ValidationError
from django.db import connection
from django.forms import ModelForm
from django.test import TestCase

from encrypted_model_fields.fields import decrypt_str

from . import models

# Values that must load back exactly as saved, per field.
ROUND_TRIPS = {
    "enc_decimal_field": [
        decimal.Decimal("999.99"),
        decimal.Decimal("-999.99"),
        decimal.Decimal("0.00"),
        decimal.Decimal("0.01"),
    ],
    "enc_float_field": [0.1 + 0.2, -1.5e-308, 1.7976931348623157e308, float("inf"), float("-inf"), 0.0],
    "enc_uuid_field": [uuid.UUID("12345678-1234-5678-1234-567812345678"), uuid.uuid4()],
    "enc_url_field": ["https://example.com/a/b?c=d&e=%C3%A9#frag", "http://localhost:8000/"],
    "enc_time_field": [datetime.time(13, 45, 7, 123456), datetime.time(0, 0), datetime.time(23, 59, 59, 999999)],
    "enc_positive_big_integer_field": [0, 9223372036854775807],
}


def _create(**values) -> models.TestModel:
    return models.TestModel.objects.create(enc_char_field="c", enc_text_field="t", **values)


def _stored(inst: models.TestModel, name: str) -> str:
    """Return the raw column value, without the field's decryption."""
    column = models.TestModel._meta.get_field(name).column
    table = models.TestModel._meta.db_table
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT {column} FROM {table} WHERE id = %s", [inst.pk])
        value = cursor.fetchone()[0]
    return value.decode("utf-8") if isinstance(value, bytes) else value


class TestNewFieldTypesRoundTrip(TestCase):
    def test_values_round_trip(self):
        for name, values in ROUND_TRIPS.items():
            for value in values:
                with self.subTest(field=name, value=value):
                    inst = _create(**{name: value})
                    loaded = getattr(models.TestModel.objects.get(pk=inst.pk), name)
                    self.assertEqual(loaded, value)
                    self.assertIs(type(loaded), type(value))

    def test_float_nan_round_trips(self):
        inst = _create(enc_float_field=float("nan"))
        self.assertTrue(math.isnan(models.TestModel.objects.get(pk=inst.pk).enc_float_field))

    def test_none_round_trips(self):
        inst = _create()
        loaded = models.TestModel.objects.get(pk=inst.pk)
        for name in ROUND_TRIPS:
            with self.subTest(field=name):
                self.assertIsNone(getattr(loaded, name))
                self.assertIsNone(_stored(inst, name))

    def test_stored_values_are_encrypted(self):
        expected = {
            "enc_decimal_field": (decimal.Decimal("12.3"), "12.30"),
            "enc_float_field": (0.1 + 0.2, "0.30000000000000004"),
            "enc_uuid_field": (
                uuid.UUID("12345678-1234-5678-1234-567812345678"),
                "12345678-1234-5678-1234-567812345678",
            ),
            "enc_url_field": ("https://example.com/", "https://example.com/"),
            "enc_time_field": (datetime.time(1, 2, 3, 4), "01:02:03.000004"),
            "enc_positive_big_integer_field": (9223372036854775807, "9223372036854775807"),
        }
        inst = _create(**{name: value for name, (value, _) in expected.items()})
        for name, (_, plaintext) in expected.items():
            with self.subTest(field=name):
                stored = _stored(inst, name)
                self.assertTrue(stored.startswith("gAAAAA"))
                self.assertEqual(decrypt_str(stored), plaintext)

    def test_string_input_is_converted(self):
        inst = _create(
            enc_decimal_field="1.5",
            enc_float_field="2.5",
            enc_uuid_field="12345678123456781234567812345678",
            enc_time_field="10:30",
            enc_positive_big_integer_field="42",
        )
        loaded = models.TestModel.objects.get(pk=inst.pk)
        self.assertEqual(loaded.enc_decimal_field, decimal.Decimal("1.50"))
        self.assertEqual(loaded.enc_float_field, 2.5)
        self.assertEqual(loaded.enc_uuid_field, uuid.UUID("12345678-1234-5678-1234-567812345678"))
        self.assertEqual(loaded.enc_time_field, datetime.time(10, 30))
        self.assertEqual(loaded.enc_positive_big_integer_field, 42)


class TestEncryptedDecimalField(TestCase):
    def test_value_is_rounded_to_decimal_places(self):
        inst = _create(enc_decimal_field=decimal.Decimal("1.5"))
        loaded = models.TestModel.objects.get(pk=inst.pk).enc_decimal_field
        self.assertEqual(str(loaded), "1.50")

    def test_extra_places_are_rounded(self):
        inst = _create(enc_decimal_field=decimal.Decimal("1.005"))
        self.assertEqual(str(models.TestModel.objects.get(pk=inst.pk).enc_decimal_field), "1.00")

    def test_validation_rejects_too_many_digits(self):
        field = models.TestModel._meta.get_field("enc_decimal_field")
        field.clean(decimal.Decimal("999.99"), None)
        for value in (decimal.Decimal("1234.5"), decimal.Decimal("1.234")):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                field.clean(value, None)

    def test_saving_too_many_digits_raises(self):
        with self.assertRaises(decimal.InvalidOperation):
            _create(enc_decimal_field=decimal.Decimal("1234.5"))


class TestNewFieldTypesValidation(TestCase):
    def test_url_validation(self):
        field = models.TestModel._meta.get_field("enc_url_field")
        field.clean("https://example.com/", None)
        with self.assertRaises(ValidationError):
            field.clean("not a url", None)

    def test_uuid_validation(self):
        field = models.TestModel._meta.get_field("enc_uuid_field")
        with self.assertRaises(ValidationError):
            field.clean("not-a-uuid", None)

    def test_url_max_length_is_validated_but_not_migrated(self):
        field = models.TestModel._meta.get_field("enc_url_field")
        self.assertEqual(field.max_length, 200)
        self.assertNotIn("max_length", field.deconstruct()[3])
        with self.assertRaises(ValidationError):
            field.clean("https://example.com/" + "a" * 200, None)

    def test_columns_are_text(self):
        for name in ROUND_TRIPS:
            with self.subTest(field=name):
                self.assertEqual(models.TestModel._meta.get_field(name).get_internal_type(), "TextField")

    def test_model_form(self):
        class TestModelForm(ModelForm):
            class Meta:
                model = models.TestModel
                fields = ("enc_decimal_field", "enc_float_field", "enc_uuid_field", "enc_url_field", "enc_time_field")

        form = TestModelForm()
        self.assertIsInstance(form.fields["enc_decimal_field"], forms.DecimalField)
        self.assertIsInstance(form.fields["enc_float_field"], forms.FloatField)
        self.assertIsInstance(form.fields["enc_uuid_field"], forms.UUIDField)
        self.assertIsInstance(form.fields["enc_url_field"], forms.URLField)
        self.assertIsInstance(form.fields["enc_time_field"], forms.TimeField)

        valid = TestModelForm(
            data={
                "enc_decimal_field": "12.34",
                "enc_float_field": "1.5",
                "enc_uuid_field": "12345678-1234-5678-1234-567812345678",
                "enc_url_field": "https://example.com/",
                "enc_time_field": "10:30",
            }
        )
        self.assertTrue(valid.is_valid(), valid.errors)
        invalid = TestModelForm(
            data={
                "enc_decimal_field": "1234.5",
                "enc_float_field": "x",
                "enc_uuid_field": "x",
                "enc_url_field": "x",
                "enc_time_field": "25:00",
            }
        )
        self.assertFalse(invalid.is_valid())
        self.assertEqual(set(invalid.errors), set(invalid.fields))


class TestNewFieldTypesLookups(TestCase):
    def test_lookups_raise(self):
        values = {
            "enc_decimal_field": decimal.Decimal("1.00"),
            "enc_float_field": 1.0,
            "enc_uuid_field": uuid.UUID(int=1),
            "enc_url_field": "https://example.com/",
            "enc_time_field": datetime.time(1),
            "enc_positive_big_integer_field": 1,
        }
        for name, value in values.items():
            with self.subTest(field=name), self.assertRaises(FieldError):
                models.TestModel.objects.filter(**{name: value}).count()

    def test_isnull_works(self):
        _create(enc_decimal_field=decimal.Decimal("1.00"))
        _create()
        self.assertEqual(models.TestModel.objects.filter(enc_decimal_field__isnull=True).count(), 1)
        self.assertEqual(models.TestModel.objects.filter(enc_uuid_field__isnull=True).count(), 2)
