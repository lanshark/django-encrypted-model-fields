"""Admin masking (features/admin-masking/adr/0001-opt-in-admin-masking.md)."""

import datetime
import decimal
import sys

from django import forms
from django.contrib import admin
from django.contrib.auth.models import User
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import reverse

from encrypted_model_fields.admin import MaskedFieldsAdminMixin, mask
from testapp.admin import MaskedSearchModelAdmin, masking_site

from . import models

EMAIL = "alice.secret@example.com"
CODE = "ZX-81-SPECTRUM"
# SearchModel's other fields are required in forms.
OTHER_FIELDS = {
    "number": "7",
    "amount": "1.50",
    "moment_0": "2026-12-12",
    "moment_1": "10:00:00",
    "day": "2026-12-12",
    "token": "12345678-1234-5678-1234-567812345678",
}


class MaskTests(SimpleTestCase):
    def test_masks_all_but_the_last_characters(self):
        self.assertEqual(mask("123-45-6789"), "****6789")
        self.assertEqual(mask("123-45-6789", visible=2), "****89")

    def test_the_mask_does_not_show_the_length(self):
        self.assertEqual(mask("12345"), mask("1234567890")[:4] + "2345")
        self.assertEqual(len(mask("x" * 50)), 8)

    def test_short_values_and_zero_visible_are_masked_completely(self):
        self.assertEqual(mask("6789"), "****")
        self.assertEqual(mask("89"), "****")
        self.assertEqual(mask("123-45-6789", visible=0), "****")

    def test_empty_values_are_unchanged(self):
        self.assertIsNone(mask(None))
        self.assertEqual(mask(""), "")

    def test_non_text_values(self):
        self.assertEqual(mask(123456789), "****6789")
        self.assertEqual(mask(datetime.date(2026, 12, 12)), "****2-12")
        self.assertEqual(mask(decimal.Decimal("1234.50")), "****4.50")

    def test_invalid_visible(self):
        for visible in (-1, 1.5, "4", True):
            with self.subTest(visible=visible), self.assertRaises(ValueError):
                mask("value", visible=visible)


class AdminPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_superuser("admin", "admin@example.test", "unused-test-password")
        cls.obj = models.SearchModel.objects.create(email=EMAIL, code=CODE, number=42)

    def setUp(self):
        self.client.force_login(self.user)

    def get(self, name, *args):
        response = self.client.get(reverse(f"masking:testapp_searchmodel_{name}", args=args))
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    def test_change_list_masks_values(self):
        page = self.get("changelist")
        self.assertIn("****.com", page)
        self.assertIn('class="field-code">****<', page)
        self.assertIn(">42<", page)
        self.assertNotIn(EMAIL, page)
        self.assertNotIn(CODE, page)
        self.assertIn(">Email<", page.replace("\n", ""))

    def test_change_form_shows_masked_read_only_values(self):
        page = self.get("change", self.obj.pk)
        self.assertIn("****.com", page)
        self.assertNotIn(EMAIL, page)
        self.assertNotIn(CODE, page)
        self.assertNotIn('name="email"', page)
        self.assertNotIn('name="code"', page)
        self.assertIn('name="number"', page)
        # Masked fields keep their place in model field order.
        self.assertLess(page.index("field-email"), page.index("field-code"))
        self.assertLess(page.index("field-code"), page.index("field-number"))

    def test_saving_the_change_form_keeps_masked_values(self):
        url = reverse("masking:testapp_searchmodel_change", args=[self.obj.pk])
        response = self.client.post(url, {**OTHER_FIELDS, "email": "changed@example.com", "code": "changed"})
        self.assertEqual(response.status_code, 302)
        self.obj.refresh_from_db()
        self.assertEqual((self.obj.email, self.obj.code, self.obj.number), (EMAIL, CODE, 7))

    def test_add_form_is_not_masked(self):
        page = self.get("add")
        self.assertIn('name="email"', page)
        self.assertIn('name="code"', page)
        response = self.client.post(
            reverse("masking:testapp_searchmodel_add"), {**OTHER_FIELDS, "email": "new@example.com", "code": "NEW-1"}
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(models.SearchModel.objects.filter(email="new@example.com", code="NEW-1").exists())

    def test_can_view_unmasked(self):
        original = MaskedSearchModelAdmin.can_view_unmasked
        MaskedSearchModelAdmin.can_view_unmasked = lambda self, request, name: name == "email"
        try:
            listing = self.get("changelist")
            form = self.get("change", self.obj.pk)
        finally:
            MaskedSearchModelAdmin.can_view_unmasked = original
        self.assertIn(EMAIL, listing)
        self.assertNotIn(CODE, listing)
        self.assertIn(f'value="{EMAIL}"', form)
        self.assertNotIn('name="code"', form)


class FieldLayoutTests(SimpleTestCase):
    def setUp(self):
        self.request = RequestFactory().get("/")
        self.obj = models.SearchModel(pk=1, email=EMAIL, code=CODE, number=42)

    def admin(self, **attrs):
        cls = type("LayoutAdmin", (MaskedFieldsAdminMixin, admin.ModelAdmin), {"masked_fields": {"email": 4}, **attrs})
        return cls(models.SearchModel, admin.AdminSite())

    def test_declared_fields_and_fieldsets_use_the_mask(self):
        model_admin = self.admin(fields=[("email", "code"), "number"])
        display = model_admin._masked_display("email")
        self.assertEqual(model_admin.get_fields(self.request, self.obj), [(display, "code"), "number"])
        model_admin = self.admin(fieldsets=[("Contact", {"fields": ["email", "number"], "classes": ["wide"]})])
        display = model_admin._masked_display("email")
        self.assertEqual(
            model_admin.get_fieldsets(self.request, self.obj),
            [("Contact", {"fields": [display, "number"], "classes": ["wide"]})],
        )
        self.assertEqual(display(self.obj), "****.com")

    def test_existing_read_only_and_exclude_are_kept(self):
        model_admin = self.admin(readonly_fields=["email", "number"], exclude=["day"])
        display = model_admin._masked_display("email")
        self.assertEqual(list(model_admin.get_readonly_fields(self.request, self.obj)), [display, "number"])
        self.assertEqual(model_admin.get_exclude(self.request, self.obj), ["day", "email"])
        self.assertEqual(model_admin.get_exclude(self.request, None), ["day"])  # The add form isn't masked.
        self.assertIsNone(self.admin().get_exclude(self.request, None))

    def test_a_custom_forms_meta_exclude_is_kept(self):
        class SearchForm(forms.ModelForm):
            class Meta:
                model = models.SearchModel
                exclude = ["day"]  # noqa: DJ006 - this test is about Meta.exclude.

        self.assertEqual(self.admin(form=SearchForm).get_exclude(self.request, self.obj), ["day", "email"])

    def test_display_shows_empty_values_as_empty(self):
        display = self.admin()._masked_display("email")
        self.assertIsNone(display(models.SearchModel(email=None)))
        self.assertIsNone(display(models.SearchModel(email="")))

    def test_list_display_links(self):
        model_admin = self.admin(list_display=["email", "number"], list_display_links=["email"])
        display = model_admin._masked_display("email")
        links = model_admin.get_list_display_links(self.request, model_admin.get_list_display(self.request))
        self.assertEqual(links, [display])


class CheckTests(SimpleTestCase):
    def errors(self, **attrs):
        cls = type("CheckedAdmin", (MaskedFieldsAdminMixin, admin.ModelAdmin), attrs)
        return [e for e in cls(models.SearchModel, admin.AdminSite()).check() if e.id == "encrypted_model_fields.E004"]

    def test_valid_configuration(self):
        self.assertEqual(self.errors(masked_fields={"email": 4, "code": 0}), [])
        self.assertEqual([e for e in masking_site._registry[models.SearchModel].check()], [])

    def test_invalid_configurations(self):
        cases = {
            "unknown": {"masked_fields": {"missing": 4}},
            "relation": {"masked_fields": {"id": 4}, "list_display": ["email"]},
            "negative": {"masked_fields": {"email": -1}},
            "not a dict": {"masked_fields": ["email"]},
            "list_editable": {
                "masked_fields": {"number": 2},
                "list_display": ["email", "number"],
                "list_editable": ["number"],
            },
            "list_filter": {"masked_fields": {"number": 2}, "list_filter": ["number"]},
        }
        for case, attrs in cases.items():
            with self.subTest(case):
                self.assertEqual(len(self.errors(**attrs)), 0 if case == "relation" else 1)


class ImportTests(SimpleTestCase):
    def test_package_does_not_import_the_admin_module(self):
        import encrypted_model_fields  # noqa: F401

        source = open(encrypted_model_fields.__file__).read()
        self.assertNotIn("admin", source)
        self.assertIn("encrypted_model_fields.admin", sys.modules)  # imported by the test app only
