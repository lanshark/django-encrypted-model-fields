import datetime
import decimal
import json
from unittest import mock

from django import forms
from django.core.exceptions import FieldError, ValidationError
from django.db import connection
from django.forms import ModelForm
from django.test import TestCase

from encrypted_model_fields.fields import EncryptedJSONField, decrypt_str, encrypt_str

from . import models

DOCUMENTS = [
    {"a": [1, 2.5, None, True, False], "b": {"c": "é ∞"}, "d": None},
    [1, "two", [3], {}],
    "just a string",
    42,
    -1.5,
    True,
    {},
    [],
    # Falsy values are stored as JSON, not as SQL NULL.
    False,
    0,
    "",
]


def _create(**values) -> models.TestModel:
    return models.TestModel.objects.create(enc_char_field="c", enc_text_field="t", **values)


def _stored(inst: models.TestModel, name: str = "enc_json_field") -> str | None:
    """Return the raw column value, without the field's decryption."""
    column = models.TestModel._meta.get_field(name).column
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT {column} FROM {models.TestModel._meta.db_table} WHERE id = %s", [inst.pk])
        value = cursor.fetchone()[0]
    return value.decode("utf-8") if isinstance(value, bytes) else value


class _PointDecoder(json.JSONDecoder):
    """Decode {"x": ..., "y": ...} objects as tuples."""

    def __init__(self, **kwargs):
        super().__init__(object_hook=self._hook, **kwargs)

    @staticmethod
    def _hook(obj):
        return (obj["x"], obj["y"]) if set(obj) == {"x", "y"} else obj


class TestEncryptedJSONField(TestCase):
    def test_documents_round_trip(self):
        for document in DOCUMENTS:
            with self.subTest(document=document):
                inst = _create(enc_json_field=document)
                loaded = models.TestModel.objects.get(pk=inst.pk).enc_json_field
                self.assertEqual(loaded, document)
                self.assertIs(type(loaded), type(document))

    def test_none_is_sql_null(self):
        inst = _create(enc_json_field=None)
        self.assertIsNone(_stored(inst))
        self.assertIsNone(models.TestModel.objects.get(pk=inst.pk).enc_json_field)

    def test_stored_value_is_encrypted_json(self):
        document = {"a": None, "b": [True, 1.5]}
        inst = _create(enc_json_field=document)
        stored = _stored(inst)
        self.assertTrue(stored.startswith("gAAAAA"))
        self.assertEqual(decrypt_str(stored), json.dumps(document))

    def test_encoder_is_used(self):
        when = datetime.datetime(2020, 1, 2, 3, 4, 5, tzinfo=datetime.timezone.utc)
        inst = _create(enc_json_encoder_field={"amount": decimal.Decimal("1.10"), "when": when})
        loaded = models.TestModel.objects.get(pk=inst.pk).enc_json_encoder_field
        self.assertEqual(loaded, {"amount": "1.10", "when": "2020-01-02T03:04:05Z"})

    def test_unserializable_value_without_encoder(self):
        field = models.TestModel._meta.get_field("enc_json_field")
        with self.assertRaises(ValidationError):
            field.clean({"amount": decimal.Decimal("1.10")}, None)
        with self.assertRaises(TypeError):
            _create(enc_json_field={"amount": decimal.Decimal("1.10")})

    def test_decoder_is_used(self):
        field = EncryptedJSONField(decoder=_PointDecoder)
        stored = encrypt_str(json.dumps({"p": {"x": 1, "y": 2}})).decode("utf-8")
        self.assertEqual(field.from_db_value(stored, None, connection), {"p": (1, 2)})

    def test_encoder_and_decoder_are_migrated(self):
        kwargs = EncryptedJSONField(encoder=json.JSONEncoder, decoder=_PointDecoder).deconstruct()[3]
        self.assertIs(kwargs["encoder"], json.JSONEncoder)
        self.assertIs(kwargs["decoder"], _PointDecoder)

    def test_column_is_text(self):
        self.assertEqual(models.TestModel._meta.get_field("enc_json_field").get_internal_type(), "TextField")


class TestEncryptedJSONFieldLookups(TestCase):
    def test_lookups_and_key_transforms_raise(self):
        for lookup, value in [
            ("", {"a": 1}),
            ("__a", 1),
            ("__a__b", 1),
            ("__has_key", "a"),
            ("__has_keys", ["a"]),
            ("__contains", {"a": 1}),
            ("__contained_by", {"a": 1}),
        ]:
            with self.subTest(lookup=lookup), self.assertRaises(FieldError):
                models.TestModel.objects.filter(**{f"enc_json_field{lookup}": value}).count()

    def test_isnull_works(self):
        _create(enc_json_field={"a": 1})
        _create(enc_json_field=False)
        _create()
        self.assertEqual(models.TestModel.objects.filter(enc_json_field__isnull=True).count(), 1)
        self.assertEqual(models.TestModel.objects.filter(enc_json_field__isnull=False).count(), 2)


class TestEncryptedJSONFieldChecksAndForms(TestCase):
    def test_database_json_support_is_not_required(self):
        field = models.TestModel._meta.get_field("enc_json_field")
        with mock.patch.object(connection.features, "supports_json_field", False):
            self.assertEqual(field.check(databases=["default"]), [])

    def test_model_form(self):
        class TestModelForm(ModelForm):
            class Meta:
                model = models.TestModel
                fields = ("enc_json_field",)

        self.assertIsInstance(TestModelForm().fields["enc_json_field"], forms.JSONField)
        form = TestModelForm(data={"enc_json_field": '{"a": [1, null]}'})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["enc_json_field"], {"a": [1, None]})
        self.assertFalse(TestModelForm(data={"enc_json_field": "{not json"}).is_valid())
