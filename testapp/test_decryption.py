import cryptography.fernet
from django.db import connection
from django.test import TestCase

from encrypted_model_fields import fields

from . import models


def _write_raw(pk: int, column: str, value: str) -> None:
    """Store value in column exactly as given, bypassing field encryption."""
    table = connection.ops.quote_name(models.TestModel._meta.db_table)
    with connection.cursor() as cursor:
        cursor.execute(f"UPDATE {table} SET {connection.ops.quote_name(column)} = %s WHERE id = %s", [value, pk])


def _read_raw(pk: int, column: str) -> str:
    table = connection.ops.quote_name(models.TestModel._meta.db_table)
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT {connection.ops.quote_name(column)} FROM {table} WHERE id = %s", [pk])
        return cursor.fetchone()[0]


class TestDecryptionFailures(TestCase):
    def setUp(self):
        self.key1 = cryptography.fernet.Fernet.generate_key()
        self.key2 = cryptography.fernet.Fernet.generate_key()

    def _create(self) -> models.TestModel:
        return models.TestModel.objects.create(enc_char_field="secret", enc_text_field="text")

    def test_wrong_key_raises(self):
        with self.settings(FIELD_ENCRYPTION_KEY=self.key1):
            self._create()
        with self.settings(FIELD_ENCRYPTION_KEY=self.key2):
            with self.assertRaises(fields.DecryptionError):
                models.TestModel.objects.get()

    def test_error_names_field_but_not_value(self):
        with self.settings(FIELD_ENCRYPTION_KEY=self.key1):
            inst = self._create()
            stored = _read_raw(inst.pk, "enc_char_field")
        with self.settings(FIELD_ENCRYPTION_KEY=self.key2):
            with self.assertRaises(fields.DecryptionError) as ctx:
                models.TestModel.objects.only("enc_char_field").get()
        message = str(ctx.exception)
        self.assertIn("testapp.TestModel.enc_char_field", message)
        self.assertNotIn(stored, message)
        self.assertNotIn("secret", message)

    def test_plaintext_raises_by_default(self):
        inst = self._create()
        _write_raw(inst.pk, "enc_char_field", "legacy plaintext")
        with self.assertRaises(fields.DecryptionError):
            models.TestModel.objects.get()

    def test_plaintext_passes_through_when_allowed_and_is_encrypted_on_save(self):
        inst = self._create()
        _write_raw(inst.pk, "enc_char_field", "legacy plaintext")
        with self.settings(FIELD_ENCRYPTION_ALLOW_PLAINTEXT=True):
            loaded = models.TestModel.objects.get()
            self.assertEqual(loaded.enc_char_field, "legacy plaintext")
            loaded.save()
        stored = _read_raw(inst.pk, "enc_char_field")
        self.assertTrue(stored.startswith("gAAAAA"))
        self.assertEqual(models.TestModel.objects.get().enc_char_field, "legacy plaintext")

    def test_token_from_unknown_key_raises_even_when_plaintext_allowed(self):
        with self.settings(FIELD_ENCRYPTION_KEY=self.key1):
            self._create()
        with self.settings(FIELD_ENCRYPTION_KEY=self.key2, FIELD_ENCRYPTION_ALLOW_PLAINTEXT=True):
            with self.assertRaises(fields.DecryptionError):
                models.TestModel.objects.get()

    def test_failed_load_cannot_double_encrypt(self):
        # The old behavior returned ciphertext, so a save encrypted it a second time.
        with self.settings(FIELD_ENCRYPTION_KEY=self.key1):
            inst = self._create()
            original = _read_raw(inst.pk, "enc_char_field")
        with self.settings(FIELD_ENCRYPTION_KEY=self.key2, FIELD_ENCRYPTION_ALLOW_PLAINTEXT=True):
            with self.assertRaises(fields.DecryptionError):
                models.TestModel.objects.get()
        self.assertEqual(_read_raw(inst.pk, "enc_char_field"), original)
        with self.settings(FIELD_ENCRYPTION_KEY=[self.key2, self.key1]):
            self.assertEqual(models.TestModel.objects.get().enc_char_field, "secret")


class TestToPythonDoesNotDecrypt(TestCase):
    def test_form_input_token_is_not_decrypted(self):
        token = fields.encrypt_str("hidden").decode("utf-8")
        field = models.TestModel._meta.get_field("enc_char_field")
        self.assertEqual(field.to_python(token), token)


class TestLooksLikeFernetToken(TestCase):
    def test_real_tokens(self):
        for text in ["", "a", "x" * 100]:
            token = fields.encrypt_str(text).decode("utf-8")
            self.assertTrue(fields._looks_like_fernet_token(token), text)

    def test_non_tokens(self):
        for value in ["", "legacy plaintext", "gAAAAA", "émoji ✓", "aGVsbG8=", "12345"]:
            self.assertFalse(fields._looks_like_fernet_token(value), value)
