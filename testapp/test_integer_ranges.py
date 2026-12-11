from unittest import mock

from django.core import validators as django_validators
from django.core.exceptions import ValidationError
from django.forms import ModelForm
from django.test import SimpleTestCase

from encrypted_model_fields import fields

from . import models

# The standard limits for each integer type, the same on every database backend.
LIMITS = {
    "enc_integer_field": (-2147483648, 2147483647),
    "enc_positive_integer_field": (0, 2147483647),
    "enc_small_integer_field": (-32768, 32767),
    "enc_positive_small_integer_field": (0, 32767),
    "enc_big_integer_field": (-9223372036854775808, 9223372036854775807),
    "enc_positive_big_integer_field": (0, 9223372036854775807),
}


def _fresh_field(name: str) -> fields.EncryptedNumberMixin:
    """Return an unbound copy of a TestModel field, so its cached validators are rebuilt."""
    return models.TestModel._meta.get_field(name).clone()


class TestIntegerRanges(SimpleTestCase):
    def test_limits_are_accepted(self):
        for name, (low, high) in LIMITS.items():
            field = models.TestModel._meta.get_field(name)
            for value in (low, high):
                with self.subTest(field=name, value=value):
                    field.run_validators(value)

    def test_one_past_the_limits_is_rejected(self):
        for name, (low, high) in LIMITS.items():
            field = models.TestModel._meta.get_field(name)
            for value in (low - 1, high + 1):
                with self.subTest(field=name, value=value), self.assertRaises(ValidationError):
                    field.run_validators(value)

    def test_database_connection_is_not_consulted(self):
        with mock.patch(
            "django.db.connection.ops.integer_field_range",
            side_effect=AssertionError("integer_field_range must not be called"),
        ):
            for name, (low, high) in LIMITS.items():
                with self.subTest(field=name):
                    validators = _fresh_field(name).validators
                    self.assertIn(django_validators.MinValueValidator(low), validators)
                    self.assertIn(django_validators.MaxValueValidator(high), validators)

    def test_custom_validators_are_kept(self):
        field = fields.EncryptedIntegerField(validators=[django_validators.MaxValueValidator(10)])
        self.assertIn(django_validators.MaxValueValidator(10), field.validators)
        with self.assertRaises(ValidationError):
            field.run_validators(11)

    def test_model_form_validates_range(self):
        class TestModelForm(ModelForm):
            class Meta:
                model = models.TestModel
                fields = ("enc_small_integer_field",)

        self.assertTrue(TestModelForm(data={"enc_small_integer_field": 32767}).is_valid())
        self.assertFalse(TestModelForm(data={"enc_small_integer_field": 32768}).is_valid())
