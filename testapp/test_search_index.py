"""EncryptedSearchIndex: computed value, storage, and checks.

See features/encrypted-fields/adr/0007-exact-match-search-index.md.
"""

import datetime
import io
import uuid
import zoneinfo
from decimal import Decimal

from django.core import serializers
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.db import models as django_models
from django.test import SimpleTestCase, TestCase, override_settings
from django.test.utils import isolate_apps

from encrypted_model_fields import fields

from . import models


def digest(text: str, context: str) -> str:
    return fields._search_digest(text, context)


class SearchIndexFieldTests(TestCase):
    def field(self, name: str) -> fields.EncryptedSearchIndex:
        return models.SearchModel._meta.get_field(name)

    def test_defaults(self):
        field = self.field("number_index")
        self.assertEqual(field.max_length, 64)
        self.assertTrue(field.db_index)
        self.assertFalse(field.editable)
        self.assertTrue(field.blank)
        self.assertEqual(field.get_internal_type(), "CharField")

    def test_null_is_copied_from_the_source(self):
        # email_index is declared before email.
        self.assertTrue(self.field("email_index").null)
        self.assertFalse(self.field("code_index").null)

    def test_default_context(self):
        self.assertEqual(self.field("email_index").search_context, "testapp.searchmodel.email")
        self.assertEqual(self.field("code_index").search_context, "testapp.fixed-context")

    def test_deconstruct(self):
        _, path, args, kwargs = self.field("email_index").deconstruct()
        self.assertEqual(path, "encrypted_model_fields.fields.EncryptedSearchIndex")
        self.assertEqual(args, [])
        self.assertEqual(kwargs, {"source": "email", "null": True, "unique": True})
        _, _, _, kwargs = self.field("code_index").deconstruct()
        self.assertEqual(kwargs, {"source": "code", "context": "testapp.fixed-context", "null": False})

    def test_deconstruct_keeps_values_that_differ_from_the_defaults(self):
        field = fields.EncryptedSearchIndex(source="x", null=True, db_index=False, editable=True, blank=False)
        _, _, _, kwargs = field.deconstruct()
        self.assertEqual(kwargs, {"source": "x", "null": True, "db_index": False, "editable": True, "blank": False})
        rebuilt = fields.EncryptedSearchIndex(**kwargs)
        self.assertFalse(rebuilt.db_index)
        self.assertTrue(rebuilt.editable)
        self.assertFalse(rebuilt.blank)

    def test_migrations_are_up_to_date(self):
        out = io.StringIO()
        call_command("makemigrations", "testapp", "--check", "--dry-run", stdout=out)
        self.assertIn("No changes detected", out.getvalue())


class SearchIndexValueTests(SimpleTestCase):
    def test_value_is_the_digest_of_the_source(self):
        obj = models.SearchModel(email="alice@example.com", code="A1")
        self.assertEqual(obj.email_index, digest("alice@example.com", "testapp.searchmodel.email"))
        self.assertEqual(obj.code_index, digest("A1", "testapp.fixed-context"))

    def test_value_follows_the_source(self):
        obj = models.SearchModel(email="alice@example.com")
        obj.email = "bob@example.com"
        self.assertEqual(obj.email_index, digest("bob@example.com", "testapp.searchmodel.email"))

    def test_null_source_gives_null(self):
        obj = models.SearchModel(code="A1")
        self.assertIsNone(obj.email_index)
        self.assertIsNone(obj.number_index)

    def test_assigned_value_is_ignored(self):
        obj = models.SearchModel(email="alice@example.com", email_index="not a digest")
        obj.email_index = "still not a digest"
        self.assertEqual(obj.email_index, digest("alice@example.com", "testapp.searchmodel.email"))

    def test_invalid_source_value_gives_null(self):
        obj = models.SearchModel(code="A1", number="not a number")
        self.assertIsNone(obj.number_index)

    def test_values_are_prepared_like_saved_values(self):
        cases = [
            ("number", "30", 30),
            ("amount", Decimal("1.5"), Decimal("1.50")),
            ("amount", "1.5", Decimal("1.50")),
            ("day", "2026-12-12", datetime.date(2026, 12, 12)),
            (
                "token",
                "12345678-1234-5678-1234-567812345678",
                uuid.UUID("12345678-1234-5678-1234-567812345678"),
            ),
        ]
        for name, given, canonical in cases:
            with self.subTest(field=name, value=given):
                self.assertEqual(
                    getattr(models.SearchModel(**{name: given}), f"{name}_index"),
                    getattr(models.SearchModel(**{name: canonical}), f"{name}_index"),
                )

    def test_same_moment_in_any_time_zone_gives_the_same_digest(self):
        utc = datetime.datetime(2026, 12, 12, 15, 30, tzinfo=datetime.timezone.utc)
        new_york = utc.astimezone(zoneinfo.ZoneInfo("America/New_York"))
        tokyo = utc.astimezone(zoneinfo.ZoneInfo("Asia/Tokyo"))
        digests = {models.SearchModel(moment=value).moment_index for value in (utc, new_york, tokyo)}
        self.assertEqual(len(digests), 1)
        self.assertEqual(digests.pop(), digest(utc.isoformat(), "testapp.searchmodel.moment"))

    @override_settings(TIME_ZONE="America/New_York")
    def test_naive_datetime_uses_the_default_time_zone(self):
        naive = datetime.datetime(2026, 12, 12, 10, 30)
        aware = datetime.datetime(2026, 12, 12, 15, 30, tzinfo=datetime.timezone.utc)
        self.assertEqual(models.SearchModel(moment=naive).moment_index, models.SearchModel(moment=aware).moment_index)

    def test_missing_search_key_raises(self):
        with (
            override_settings(FIELD_ENCRYPTION_SEARCH_KEY=None),
            self.assertRaisesMessage(ImproperlyConfigured, "FIELD_ENCRYPTION_SEARCH_KEY"),
        ):
            models.SearchModel(email="alice@example.com").email_index  # noqa: B018


class SearchIndexStorageTests(TestCase):
    def stored(self, obj, name: str):
        return models.SearchModel.objects.filter(pk=obj.pk).values_list(name, flat=True).get()

    def test_save_stores_the_digest(self):
        obj = models.SearchModel.objects.create(email="alice@example.com", code="A1", number=7)
        self.assertEqual(self.stored(obj, "email_index"), obj.email_index)
        self.assertEqual(self.stored(obj, "number_index"), digest("7", "testapp.searchmodel.number"))
        self.assertIsNone(self.stored(obj, "amount_index"))

    def test_loaded_instance_is_not_deferred_and_save_updates_the_index(self):
        models.SearchModel.objects.create(email="alice@example.com", code="A1")
        obj = models.SearchModel.objects.get()
        self.assertEqual(obj.get_deferred_fields(), set())
        obj.email = "bob@example.com"
        obj.save()
        self.assertEqual(self.stored(obj, "email_index"), digest("bob@example.com", "testapp.searchmodel.email"))

    def test_bulk_create_stores_digests(self):
        objs = models.SearchModel.objects.bulk_create(
            [models.SearchModel(email=f"user{i}@example.com", code=f"C{i}") for i in range(3)]
        )
        for obj in models.SearchModel.objects.all():
            self.assertEqual(self.stored(obj, "code_index"), digest(obj.code, "testapp.fixed-context"))
        self.assertEqual(len(objs), 3)

    def test_fixture_round_trip_recomputes_the_index(self):
        models.SearchModel.objects.create(email="alice@example.com", code="A1")
        data = serializers.serialize("json", models.SearchModel.objects.all())
        models.SearchModel.objects.all().delete()
        for deserialized in serializers.deserialize("json", data):
            deserialized.save()
        obj = models.SearchModel.objects.get()
        self.assertEqual(self.stored(obj, "email_index"), digest("alice@example.com", "testapp.searchmodel.email"))

    def test_unique_index_rejects_duplicates_in_validation(self):
        models.SearchModel.objects.create(email="alice@example.com", code="A1")
        duplicate = models.SearchModel(email="alice@example.com", code="A2")
        with self.assertRaises(ValidationError) as cm:
            duplicate.full_clean()
        self.assertIn("email_index", cm.exception.message_dict)

    def test_unique_index_rejects_duplicates_in_the_database(self):
        models.SearchModel.objects.create(email="alice@example.com", code="A1")
        with self.assertRaises(IntegrityError), transaction.atomic():
            models.SearchModel.objects.create(email="alice@example.com", code="A2")

    def test_unique_index_allows_several_nulls(self):
        models.SearchModel.objects.create(code="A1")
        models.SearchModel.objects.create(code="A2")
        self.assertEqual(models.SearchModel.objects.filter(email_index__isnull=True).count(), 2)

    def test_invalid_source_is_reported_by_the_source_field(self):
        obj = models.SearchModel(code="A1", number="not a number")
        with self.assertRaises(ValidationError) as cm:
            obj.full_clean()
        self.assertIn("number", cm.exception.message_dict)
        self.assertNotIn("number_index", cm.exception.message_dict)

    def test_rotate_command_leaves_indexes_alone(self):
        obj = models.SearchModel.objects.create(email="alice@example.com", code="A1")
        before = self.stored(obj, "email_index")
        call_command("rotate_encryption_keys", "testapp.SearchModel", stdout=io.StringIO(), stderr=io.StringIO())
        self.assertEqual(self.stored(obj, "email_index"), before)


class SearchIndexCheckTests(SimpleTestCase):
    def check_ids(self, field) -> list[str]:
        return [message.id for message in field.check()]

    def test_search_model_has_no_errors(self):
        for field in models.SearchModel._meta.fields:
            ids = [i for i in self.check_ids(field) if i.startswith("encrypted_model_fields.")]
            self.assertEqual(ids, [], field.name)

    @isolate_apps("testapp")
    def test_missing_source(self):
        class MissingSource(django_models.Model):
            value_index = fields.EncryptedSearchIndex(source="value")

        self.assertIn("encrypted_model_fields.E001", self.check_ids(MissingSource._meta.get_field("value_index")))

    @isolate_apps("testapp")
    def test_source_that_is_not_encrypted(self):
        class PlainSource(django_models.Model):
            value = django_models.CharField(max_length=10)
            value_index = fields.EncryptedSearchIndex(source="value")

        self.assertIn("encrypted_model_fields.E001", self.check_ids(PlainSource._meta.get_field("value_index")))

    @isolate_apps("testapp")
    def test_unsupported_source_types(self):
        class Unsupported(django_models.Model):
            flag = fields.EncryptedBooleanField()
            flag_index = fields.EncryptedSearchIndex(source="flag")
            ratio = fields.EncryptedFloatField()
            ratio_index = fields.EncryptedSearchIndex(source="ratio")
            data = fields.EncryptedJSONField()
            data_index = fields.EncryptedSearchIndex(source="data")

        for name in ("flag_index", "ratio_index", "data_index"):
            with self.subTest(field=name):
                self.assertIn("encrypted_model_fields.E002", self.check_ids(Unsupported._meta.get_field(name)))

    def test_missing_or_invalid_search_key(self):
        field = models.SearchModel._meta.get_field("email_index")
        for configured in (None, "too short"):
            with self.subTest(configured=configured), override_settings(FIELD_ENCRYPTION_SEARCH_KEY=configured):
                self.assertIn("encrypted_model_fields.E003", self.check_ids(field))

    @isolate_apps("testapp")
    def test_unique_warning_points_to_a_search_index(self):
        class UniqueModel(django_models.Model):
            value = fields.EncryptedCharField(max_length=10, unique=True)

        (warning,) = [m for m in UniqueModel._meta.get_field("value").check() if m.id == "encrypted_model_fields.W001"]
        self.assertIn("EncryptedSearchIndex", warning.hint)
