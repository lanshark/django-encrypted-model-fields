import subprocess
import sys
import textwrap

import cryptography.fernet
from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, TestCase

from encrypted_model_fields import fields


class TestSettings(TestCase):
    def setUp(self):
        self.key1 = cryptography.fernet.Fernet.generate_key()
        self.key2 = cryptography.fernet.Fernet.generate_key()

    def test_settings(self):
        with self.settings(FIELD_ENCRYPTION_KEY=self.key1):
            fields.get_crypter()

    def test_settings_tuple(self):
        with self.settings(
            FIELD_ENCRYPTION_KEY=(
                self.key1,
                self.key2,
            )
        ):
            fields.get_crypter()

    def test_settings_list(self):
        with self.settings(
            FIELD_ENCRYPTION_KEY=[
                self.key1,
                self.key2,
            ]
        ):
            fields.get_crypter()

    def test_settings_empty(self):
        with self.settings(FIELD_ENCRYPTION_KEY=None):
            self.assertRaises(ImproperlyConfigured, fields.get_crypter)

        with self.settings(FIELD_ENCRYPTION_KEY=""):
            self.assertRaises(ImproperlyConfigured, fields.get_crypter)

        with self.settings(FIELD_ENCRYPTION_KEY=[]):
            self.assertRaises(ImproperlyConfigured, fields.get_crypter)

        with self.settings(FIELD_ENCRYPTION_KEY=tuple()):
            self.assertRaises(ImproperlyConfigured, fields.get_crypter)

    def test_settings_bad(self):
        with self.settings(FIELD_ENCRYPTION_KEY=self.key1[:5]):
            self.assertRaises(ImproperlyConfigured, fields.get_crypter)

        with self.settings(
            FIELD_ENCRYPTION_KEY=(
                self.key1[:5],
                self.key2,
            )
        ):
            self.assertRaises(ImproperlyConfigured, fields.get_crypter)

        with self.settings(
            FIELD_ENCRYPTION_KEY=[
                self.key1[:5],
                self.key2[:5],
            ]
        ):
            self.assertRaises(ImproperlyConfigured, fields.get_crypter)


class TestLazyCrypter(SimpleTestCase):
    def setUp(self):
        self.key1 = cryptography.fernet.Fernet.generate_key()
        self.key2 = cryptography.fernet.Fernet.generate_key()

    def test_override_settings_takes_effect(self):
        with self.settings(FIELD_ENCRYPTION_KEY=self.key1):
            token = fields.encrypt_str("secret")
        self.assertEqual(cryptography.fernet.Fernet(self.key1).decrypt(token), b"secret")

        with self.settings(FIELD_ENCRYPTION_KEY=self.key2):
            token = fields.encrypt_str("secret")
        self.assertEqual(cryptography.fernet.Fernet(self.key2).decrypt(token), b"secret")

    def test_crypter_is_cached(self):
        with self.settings(FIELD_ENCRYPTION_KEY=self.key1):
            self.assertIs(fields.CRYPTER, fields.CRYPTER)

    def test_crypter_attribute_is_readable(self):
        self.assertIsInstance(fields.CRYPTER, cryptography.fernet.MultiFernet)

    def test_unknown_module_attribute_raises(self):
        with self.assertRaises(AttributeError):
            fields.NOT_AN_ATTRIBUTE  # noqa: B018

    def test_import_and_generate_key_without_configured_key(self):
        # Runs in a fresh interpreter so the module is imported with no key configured.
        script = textwrap.dedent(
            """
            import io

            import cryptography.fernet
            import django
            from django.conf import settings
            from django.core.exceptions import ImproperlyConfigured
            from django.core.management import call_command

            settings.configure(INSTALLED_APPS=["encrypted_model_fields"])
            django.setup()

            from encrypted_model_fields import fields  # must not raise

            out = io.StringIO()
            call_command("generate_encryption_key", stdout=out)
            cryptography.fernet.Fernet(out.getvalue().strip())  # output is a valid key

            try:
                fields.encrypt_str("x")
            except ImproperlyConfigured:
                print("ok")
            """
        )
        result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "ok")
