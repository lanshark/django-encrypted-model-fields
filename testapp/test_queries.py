import datetime

from django.core.exceptions import FieldError
from django.db import models as django_models
from django.test import SimpleTestCase, TestCase
from django.test.utils import isolate_apps

from encrypted_model_fields import fields

from . import models


class TestLookupsRejected(TestCase):
    def setUp(self):
        models.TestModel.objects.create(enc_char_field="abc", enc_text_field="t", enc_date_field=None)

    def test_exact_lookup_raises(self):
        with self.assertRaisesMessage(FieldError, "testapp.TestModel.enc_char_field is encrypted"):
            models.TestModel.objects.filter(enc_char_field="abc").count()

    def test_other_lookups_raise(self):
        for lookup in ["iexact", "contains", "icontains", "startswith", "in", "gt", "regex"]:
            with self.subTest(lookup=lookup), self.assertRaises(FieldError):
                value = ["abc"] if lookup == "in" else "abc"
                models.TestModel.objects.filter(**{f"enc_char_field__{lookup}": value}).count()

    def test_exclude_raises(self):
        with self.assertRaises(FieldError):
            models.TestModel.objects.exclude(enc_char_field="abc").count()

    def test_transform_raises(self):
        with self.assertRaises(FieldError):
            models.TestModel.objects.filter(enc_date_field__year=2020).count()

    def test_exact_none_raises(self):
        # Django turns `field=None` into isnull only after looking up `exact`; use __isnull.
        with self.assertRaises(FieldError):
            models.TestModel.objects.filter(enc_date_field=None).count()

    def test_isnull_works(self):
        models.TestModel.objects.create(
            enc_char_field="d", enc_text_field="t", enc_date_field=datetime.date(2020, 1, 1)
        )
        self.assertEqual(models.TestModel.objects.filter(enc_date_field__isnull=True).count(), 1)
        self.assertEqual(models.TestModel.objects.filter(enc_date_field__isnull=False).count(), 1)
        self.assertEqual(models.TestModel.objects.exclude(enc_date_field__isnull=True).count(), 1)

    def test_pk_queries_still_work(self):
        inst = models.TestModel.objects.get()
        self.assertEqual(models.TestModel.objects.get(pk=inst.pk).enc_char_field, "abc")
        inst.enc_char_field = "changed"
        inst.save()
        inst.refresh_from_db()
        self.assertEqual(inst.enc_char_field, "changed")
        inst.delete()
        self.assertFalse(models.TestModel.objects.exists())


class TestSystemChecks(SimpleTestCase):
    def _check_ids(self, field) -> list[str]:
        return [message.id for message in field.check()]

    @isolate_apps("testapp")
    def test_unique_warns(self):
        class UniqueModel(django_models.Model):
            value = fields.EncryptedCharField(max_length=10, unique=True)

        self.assertIn("encrypted_model_fields.W001", self._check_ids(UniqueModel._meta.get_field("value")))

    @isolate_apps("testapp")
    def test_db_index_warns(self):
        class IndexedModel(django_models.Model):
            value = fields.EncryptedCharField(max_length=10, db_index=True)

        self.assertIn("encrypted_model_fields.W002", self._check_ids(IndexedModel._meta.get_field("value")))

    @isolate_apps("testapp")
    def test_primary_key_warns_once(self):
        class KeyedModel(django_models.Model):
            value = fields.EncryptedCharField(max_length=10, primary_key=True)

        ids = self._check_ids(KeyedModel._meta.get_field("value"))
        self.assertIn("encrypted_model_fields.W003", ids)
        self.assertNotIn("encrypted_model_fields.W001", ids)

    def test_test_model_has_no_warnings(self):
        for field in models.TestModel._meta.get_fields():
            ids = [message.id for message in field.check()]
            self.assertFalse([i for i in ids if i.startswith("encrypted_model_fields.")], field.name)
