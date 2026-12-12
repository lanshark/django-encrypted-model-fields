import inspect
import subprocess
import sys
import textwrap

from django.db import models as django_models
from django.test import SimpleTestCase

import encrypted_model_fields
from encrypted_model_fields import fields

# The stable public API (docs/adr/0005-public-api-and-versioning.md). Removing a name
# here is a breaking change and needs a major release.
PUBLIC = {
    "DecryptionError",
    "decrypt_str",
    "encrypt_str",
    "EncryptedBigIntegerField",
    "EncryptedBinaryField",
    "EncryptedBooleanField",
    "EncryptedCharField",
    "EncryptedDateField",
    "EncryptedDateTimeField",
    "EncryptedDecimalField",
    "EncryptedEmailField",
    "EncryptedFloatField",
    "EncryptedIntegerField",
    "EncryptedJSONField",
    "EncryptedPositiveBigIntegerField",
    "EncryptedPositiveIntegerField",
    "EncryptedPositiveSmallIntegerField",
    "EncryptedSearchIndex",
    "EncryptedSmallIntegerField",
    "EncryptedTextField",
    "EncryptedTimeField",
    "EncryptedURLField",
    "EncryptedUUIDField",
}
COMPATIBILITY = {"get_crypter", "parse_key"}


class TestPublicApi(SimpleTestCase):
    def test_all_lists_the_public_and_compatibility_names(self):
        self.assertEqual(set(fields.__all__), PUBLIC | COMPATIBILITY)

    def test_names_exist(self):
        for name in fields.__all__:
            with self.subTest(name=name):
                self.assertTrue(hasattr(fields, name))

    def test_every_field_class_is_public(self):
        field_classes = {
            name
            for name, value in vars(fields).items()
            if inspect.isclass(value)
            and issubclass(value, django_models.Field)
            and issubclass(value, fields.EncryptedMixin)
            and value.__module__ == fields.__name__
            and not name.endswith("Mixin")
        }
        self.assertEqual(field_classes, {name for name in PUBLIC if name.endswith("Field")})

    def test_internals_are_not_listed(self):
        for name in fields.__all__:
            with self.subTest(name=name):
                self.assertFalse(name.startswith("_"))
                self.assertNotIn(name, {"EncryptedMixin", "EncryptedNumberMixin", "CRYPTER"})

    def test_version(self):
        self.assertIsInstance(encrypted_model_fields.__version__, str)

    def test_star_import_does_not_need_a_key(self):
        code = textwrap.dedent(
            """
            import django
            from django.conf import settings

            settings.configure(INSTALLED_APPS=["encrypted_model_fields"])
            django.setup()
            from encrypted_model_fields.fields import *  # noqa: F403

            print(EncryptedCharField.__name__)  # noqa: F405
            """
        )
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "EncryptedCharField")
