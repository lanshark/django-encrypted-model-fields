"""Runtime side of the type hints (docs/adr/0006-ship-type-hints.md).

mypy checks testapp/typing_checks.py; these tests check that the typing support does
not change the classes at runtime.
"""

import pathlib

import django.db.models
from django.test import SimpleTestCase

import encrypted_model_fields
from encrypted_model_fields import fields


class RuntimeClassTests(SimpleTestCase):
    def test_field_bases_are_the_plain_django_classes(self):
        self.assertEqual(fields.EncryptedCharField.__bases__, (fields.EncryptedMixin, django.db.models.CharField))
        self.assertEqual(
            fields.EncryptedIntegerField.__bases__, (fields.EncryptedNumberMixin, django.db.models.IntegerField)
        )
        self.assertEqual(fields.EncryptedMixin.__bases__, (object,))
        self.assertEqual(fields.EncryptedSearchIndex.__bases__, (django.db.models.CharField,))

    def test_subscripting_returns_the_class(self):
        # So annotations such as EncryptedCharField[str, str] work at runtime.
        self.assertIs(fields.EncryptedCharField[str, str], fields.EncryptedCharField)
        self.assertIs(fields.EncryptedMixin[str, str], fields.EncryptedMixin)
        self.assertIs(fields.EncryptedSearchIndex[str, str], fields.EncryptedSearchIndex)

    def test_package_has_py_typed(self):
        self.assertTrue((pathlib.Path(encrypted_model_fields.__file__).parent / "py.typed").is_file())
