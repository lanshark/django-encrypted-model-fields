"""exact and in lookups through an EncryptedSearchIndex.

See features/encrypted-fields/adr/0007-exact-match-search-index.md.
"""

import base64
import datetime
import unittest
import uuid
import zoneinfo
from decimal import Decimal

import django
from django.contrib import admin
from django.core.exceptions import FieldError, ValidationError
from django.db.models import F, Q
from django.test import RequestFactory, TestCase, override_settings

from . import models

KEY_A = base64.urlsafe_b64encode(bytes(range(32))).decode("ascii")
KEY_B = base64.urlsafe_b64encode(bytes(range(32, 64))).decode("ascii")

Search = models.SearchModel


class ExactLookupTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = Search.objects.create(email="alice@example.com", code="A1", number=30)
        cls.bob = Search.objects.create(email="bob@example.com", code="B2", number=31)
        cls.nobody = Search.objects.create(code="C3")

    def test_exact_finds_the_row(self):
        self.assertEqual(list(Search.objects.filter(email="alice@example.com")), [self.alice])
        self.assertEqual(Search.objects.get(email__exact="bob@example.com"), self.bob)

    def test_exact_without_a_match(self):
        self.assertFalse(Search.objects.filter(email="carol@example.com").exists())
        self.assertFalse(Search.objects.filter(email="ALICE@example.com").exists())

    def test_query_uses_the_index_column(self):
        sql = str(Search.objects.filter(email="alice@example.com").query)
        self.assertIn('"email_index" =', sql.replace("`", '"'))
        self.assertNotIn('."email" =', sql.replace("`", '"'))

    def test_fixed_context(self):
        self.assertEqual(Search.objects.get(code="B2"), self.bob)

    def test_exact_none_is_isnull_on_the_source(self):
        self.assertEqual(list(Search.objects.filter(email=None)), [self.nobody])

    def test_exclude_keeps_rows_with_null(self):
        self.assertEqual(set(Search.objects.exclude(email="alice@example.com")), {self.bob, self.nobody})

    def test_q_objects(self):
        found = Search.objects.filter(Q(email="alice@example.com") | Q(code="B2"))
        self.assertEqual(set(found), {self.alice, self.bob})

    def test_get_or_create_and_update_or_create(self):
        obj, created = Search.objects.get_or_create(email="alice@example.com", defaults={"code": "X"})
        self.assertFalse(created)
        self.assertEqual(obj, self.alice)
        obj, created = Search.objects.get_or_create(email="carol@example.com", defaults={"code": "D4"})
        self.assertTrue(created)
        self.assertEqual(Search.objects.get(email="carol@example.com"), obj)
        obj, created = Search.objects.update_or_create(email="bob@example.com", defaults={"code": "B9"})
        self.assertFalse(created)
        self.assertEqual(Search.objects.get(code="B9"), self.bob)

    def test_search_after_the_source_changes(self):
        self.alice.email = "alice@new.example.com"
        self.alice.save()
        self.assertFalse(Search.objects.filter(email="alice@example.com").exists())
        self.assertEqual(Search.objects.get(email="alice@new.example.com"), self.alice)


class InLookupTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.rows = [Search.objects.create(code=f"C{i}", number=i) for i in range(5)]

    def test_in_finds_every_value(self):
        self.assertEqual(set(Search.objects.filter(number__in=[1, 3, 99])), {self.rows[1], self.rows[3]})

    def test_in_drops_none(self):
        self.assertEqual(list(Search.objects.filter(number__in=[None, 2])), [self.rows[2]])

    def test_empty_or_all_none_matches_nothing(self):
        self.assertFalse(Search.objects.filter(number__in=[]).exists())
        self.assertFalse(Search.objects.filter(number__in=[None]).exists())

    def test_in_prepares_values(self):
        self.assertEqual(set(Search.objects.filter(number__in=["0", 4, "4"])), {self.rows[0], self.rows[4]})


class PreparedValueTests(TestCase):
    def test_lookup_values_are_prepared_like_saved_values(self):
        moment = datetime.datetime(2026, 12, 12, 15, 30, tzinfo=datetime.timezone.utc)
        token = uuid.UUID("12345678-1234-5678-1234-567812345678")
        obj = Search.objects.create(
            code="A1", number=30, amount=Decimal("1.5"), moment=moment, day=datetime.date(2026, 12, 12), token=token
        )
        cases = {
            "number": "30",
            "amount": Decimal("1.50"),
            "moment": moment.astimezone(zoneinfo.ZoneInfo("Asia/Tokyo")),
            "day": "2026-12-12",
            "token": str(token),
        }
        for name, value in cases.items():
            with self.subTest(field=name):
                self.assertEqual(Search.objects.get(**{name: value}), obj)

    def test_amount_is_rounded_like_a_saved_value(self):
        obj = Search.objects.create(code="A1", amount=Decimal("1.50"))
        self.assertEqual(Search.objects.get(amount="1.5"), obj)

    def test_invalid_value_raises_when_the_query_is_built(self):
        with self.assertRaises((ValidationError, ValueError)):
            Search.objects.filter(number="not a number")


class KeyRotationLookupTests(TestCase):
    def test_lookups_match_digests_from_any_key(self):
        with override_settings(FIELD_ENCRYPTION_SEARCH_KEY=KEY_A):
            obj = Search.objects.create(email="alice@example.com", code="A1")
        with override_settings(FIELD_ENCRYPTION_SEARCH_KEY=[KEY_B, KEY_A]):
            self.assertEqual(Search.objects.get(email="alice@example.com"), obj)
            self.assertEqual(list(Search.objects.filter(email__in=["alice@example.com", "x@example.com"])), [obj])
        with override_settings(FIELD_ENCRYPTION_SEARCH_KEY=KEY_B):
            self.assertFalse(Search.objects.filter(email="alice@example.com").exists())


class UnsupportedLookupTests(TestCase):
    def test_other_lookups_still_raise(self):
        for lookup in ("iexact", "contains", "startswith", "gt", "range"):
            with (
                self.subTest(lookup=lookup),
                self.assertRaisesMessage(FieldError, "only the 'exact', 'in', and 'isnull' lookups are supported"),
            ):
                Search.objects.filter(**{f"email__{lookup}": "x"})

    def test_expressions_are_rejected(self):
        with self.assertRaisesMessage(FieldError, "can only be compared with Python values"):
            list(Search.objects.filter(email=F("code")))
        with self.assertRaisesMessage(FieldError, "can only be compared with a list of Python values"):
            list(Search.objects.filter(email__in=Search.objects.values("code")))

    def test_fields_without_an_index_are_unchanged(self):
        with self.assertRaisesMessage(FieldError, "only the 'isnull' lookup is supported"):
            models.TestModel.objects.filter(enc_char_field="x")

    def test_index_column_can_be_queried_with_a_digest(self):
        obj = Search.objects.create(email="alice@example.com", code="A1")
        self.assertEqual(Search.objects.get(email_index=obj.email_index), obj)


class AdminSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = Search.objects.create(email="alice@example.com", code="A1", number=30)
        Search.objects.create(email="bob@example.com", code="B2", number=31)

    def search(self, search_fields, term):
        model_admin = admin.ModelAdmin(Search, admin.site)
        model_admin.search_fields = search_fields
        request = RequestFactory().get("/", {"q": term})
        queryset, _ = model_admin.get_search_results(request, Search.objects.all(), term)
        return list(queryset)

    def test_exact_search_on_a_text_field(self):
        self.assertEqual(self.search(["email__exact"], "alice@example.com"), [self.alice])
        self.assertEqual(self.search(["email__exact"], "carol@example.com"), [])

    @unittest.skipIf(django.VERSION < (6, 1), "Before Django 6.1 the admin casts non-text fields to text.")
    def test_exact_search_on_a_non_text_field(self):
        self.assertEqual(self.search(["email__exact", "number__exact"], "alice@example.com"), [self.alice])
        self.assertEqual(self.search(["email__exact", "number__exact"], "30"), [self.alice])

    @unittest.skipIf(django.VERSION >= (6, 1), "Django 6.1 uses the exact lookup for non-text fields.")
    def test_exact_search_on_a_non_text_field_before_django_6_1_finds_nothing(self):
        # The admin compares CAST(number AS text), the encrypted value, so the index is not
        # used and nothing matches. The README documents this.
        self.assertEqual(self.search(["number__exact"], "30"), [])

    def test_equals_prefix_is_iexact_and_raises(self):
        with self.assertRaises(FieldError):
            self.search(["=email"], "alice@example.com")
