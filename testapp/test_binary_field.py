"""EncryptedBinaryField (features/encrypted-fields/adr/0008-store-binary-values-as-encrypted-bytes.md)."""

import io
from unittest import mock

import cryptography.fernet
from django.core import serializers
from django.core.exceptions import FieldError, ValidationError
from django.core.management import CommandError, call_command
from django.db import connection
from django.db import models as django_models
from django.test import SimpleTestCase, TestCase, override_settings
from django.test.utils import isolate_apps

from encrypted_model_fields import fields
from encrypted_model_fields.fields import DecryptionError

from . import models

ALL_BYTES = bytes(range(256))


def _stored(pk):
    """Return the raw column value, without the field's decryption."""
    quote = connection.ops.quote_name
    column = models.TestModel._meta.get_field("enc_binary_field").column
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT {quote(column)} FROM {quote(models.TestModel._meta.db_table)} WHERE id = %s", [pk])
        value = cursor.fetchone()[0]
    return value.decode("utf-8") if isinstance(value, bytes) else value


def _write_raw(pk, value) -> None:
    quote = connection.ops.quote_name
    column = models.TestModel._meta.get_field("enc_binary_field").column
    with connection.cursor() as cursor:
        cursor.execute(
            f"UPDATE {quote(models.TestModel._meta.db_table)} SET {quote(column)} = %s WHERE id = %s", [value, pk]
        )


def _create(value) -> models.TestModel:
    return models.TestModel.objects.create(enc_char_field="c", enc_text_field="t", enc_binary_field=value)


class BinaryRoundTripTests(TestCase):
    def test_round_trips(self):
        for value in (ALL_BYTES, b"", b"\x00", b"plain ascii", bytes(1024 * 1024)):
            with self.subTest(length=len(value)):
                obj = _create(value)
                loaded = models.TestModel.objects.get(pk=obj.pk).enc_binary_field
                self.assertIsInstance(loaded, bytes)
                self.assertEqual(loaded, value)
                self.assertTrue(_stored(obj.pk).startswith("gAAAAA"))

    def test_bytearray_and_memoryview_input(self):
        for value in (bytearray(ALL_BYTES), memoryview(ALL_BYTES)):
            with self.subTest(type=type(value).__name__):
                obj = _create(value)
                self.assertEqual(models.TestModel.objects.get(pk=obj.pk).enc_binary_field, ALL_BYTES)

    def test_none_is_null(self):
        obj = _create(None)
        self.assertIsNone(_stored(obj.pk))
        self.assertIsNone(models.TestModel.objects.get(pk=obj.pk).enc_binary_field)

    def test_bytes_are_encrypted_directly(self):
        obj = _create(ALL_BYTES)
        self.assertEqual(fields._get_cached_crypter().decrypt(_stored(obj.pk).encode()), ALL_BYTES)

    def test_str_is_rejected(self):
        with self.assertRaisesMessage(TypeError, "stores bytes, not str"):
            _create("text")

    def test_update_and_bulk_update(self):
        obj = _create(b"old")
        models.TestModel.objects.filter(pk=obj.pk).update(enc_binary_field=b"\x01\x02")
        self.assertEqual(models.TestModel.objects.get(pk=obj.pk).enc_binary_field, b"\x01\x02")
        obj.enc_binary_field = b"\xfe\xff"
        models.TestModel.objects.bulk_update([obj], ["enc_binary_field"])
        self.assertEqual(models.TestModel.objects.get(pk=obj.pk).enc_binary_field, b"\xfe\xff")

    def test_values_list_decrypts(self):
        obj = _create(b"\x00\x01")
        self.assertEqual(
            models.TestModel.objects.filter(pk=obj.pk).values_list("enc_binary_field", flat=True).get(), b"\x00\x01"
        )

    def test_fixture_round_trip(self):
        _create(ALL_BYTES)
        data = serializers.serialize("json", models.TestModel.objects.all())
        models.TestModel.objects.all().delete()
        for deserialized in serializers.deserialize("json", data):
            deserialized.save()
        self.assertEqual(models.TestModel.objects.get().enc_binary_field, ALL_BYTES)


class BinaryPlaintextTests(TestCase):
    @override_settings(FIELD_ENCRYPTION_ALLOW_PLAINTEXT=True)
    def test_unencrypted_value_raises_even_when_plaintext_is_allowed(self):
        obj = _create(b"x")
        _write_raw(obj.pk, "\\x68656c6c6f")
        with self.assertRaises(DecryptionError):
            models.TestModel.objects.get(pk=obj.pk)

    @override_settings(FIELD_ENCRYPTION_ALLOW_PLAINTEXT=True)
    def test_rotate_reports_an_unencrypted_value_as_undecryptable(self):
        obj = _create(b"x")
        _write_raw(obj.pk, "not encrypted")
        err = io.StringIO()
        with self.assertRaises(CommandError):
            call_command("rotate_encryption_keys", "testapp.TestModel", stdout=io.StringIO(), stderr=err)
        self.assertIn(
            f"testapp.TestModel.enc_binary_field: could not decrypt the values with primary keys {obj.pk}",
            err.getvalue(),
        )
        self.assertEqual(_stored(obj.pk), "not encrypted")


class BinaryRotationTests(TestCase):
    def test_rotate_rotates_binary_values(self):
        key_a = cryptography.fernet.Fernet.generate_key().decode()
        key_b = cryptography.fernet.Fernet.generate_key().decode()
        with override_settings(FIELD_ENCRYPTION_KEY=key_a):
            obj = _create(ALL_BYTES)
        with override_settings(FIELD_ENCRYPTION_KEY=[key_b, key_a]):
            call_command("rotate_encryption_keys", "testapp.TestModel", stdout=io.StringIO(), stderr=io.StringIO())
        with override_settings(FIELD_ENCRYPTION_KEY=key_b):
            self.assertEqual(models.TestModel.objects.get(pk=obj.pk).enc_binary_field, ALL_BYTES)


class BinaryFieldOptionTests(SimpleTestCase):
    def test_not_editable_by_default(self):
        self.assertFalse(models.TestModel._meta.get_field("enc_binary_field").editable)

    def test_max_length_validates_the_byte_length(self):
        field = fields.EncryptedBinaryField(max_length=3)
        field.clean(b"abc", None)
        with self.assertRaises(ValidationError):
            field.clean(b"abcd", None)

    def test_only_isnull_lookups(self):
        models.TestModel.objects.filter(enc_binary_field__isnull=True)
        with self.assertRaises(FieldError):
            models.TestModel.objects.filter(enc_binary_field=b"x")

    @isolate_apps("testapp")
    def test_search_index_is_an_error(self):
        class BinarySearch(django_models.Model):
            data = fields.EncryptedBinaryField()
            data_index = fields.EncryptedSearchIndex(source="data")

        ids = [m.id for m in BinarySearch._meta.get_field("data_index").check()]
        self.assertIn("encrypted_model_fields.E002", ids)

    def test_mysql_binary_placeholder_is_not_used(self):
        field = models.TestModel._meta.get_field("enc_binary_field")
        compiler = mock.Mock()
        self.assertEqual(field.get_placeholder("token", compiler, connection), "%s")
        self.assertEqual(field.get_placeholder_sql("token", compiler, connection), ("%s", ("token",)))
