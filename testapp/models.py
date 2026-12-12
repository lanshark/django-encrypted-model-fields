import django.db.models
from django.core.serializers.json import DjangoJSONEncoder

from encrypted_model_fields import fields


class TestModel(django.db.models.Model):
    enc_char_field = fields.EncryptedCharField(max_length=100)
    enc_text_field = fields.EncryptedTextField()
    enc_date_field = fields.EncryptedDateField(null=True)
    enc_date_now_field = fields.EncryptedDateField(auto_now=True, null=True)
    enc_date_now_add_field = fields.EncryptedDateField(auto_now_add=True, null=True)
    enc_datetime_field = fields.EncryptedDateTimeField(null=True)
    enc_boolean_field = fields.EncryptedBooleanField(default=True)
    enc_integer_field = fields.EncryptedIntegerField(null=True)
    enc_positive_integer_field = fields.EncryptedPositiveIntegerField(null=True)
    enc_small_integer_field = fields.EncryptedSmallIntegerField(null=True)
    enc_positive_small_integer_field = fields.EncryptedPositiveSmallIntegerField(null=True)
    enc_big_integer_field = fields.EncryptedBigIntegerField(null=True)
    enc_positive_big_integer_field = fields.EncryptedPositiveBigIntegerField(null=True)
    enc_decimal_field = fields.EncryptedDecimalField(max_digits=5, decimal_places=2, null=True)
    enc_float_field = fields.EncryptedFloatField(null=True)
    enc_uuid_field = fields.EncryptedUUIDField(null=True)
    enc_url_field = fields.EncryptedURLField(null=True)
    enc_time_field = fields.EncryptedTimeField(null=True)
    enc_json_field = fields.EncryptedJSONField(null=True)
    enc_json_encoder_field = fields.EncryptedJSONField(encoder=DjangoJSONEncoder, null=True)
    enc_binary_field = fields.EncryptedBinaryField(null=True)

    def __str__(self) -> str:
        return f"TestModel {self.pk}"


class InheritedModel(TestModel):
    """A multi-table child of TestModel, for checking that inherited fields are rotated once."""

    enc_extra_field = fields.EncryptedCharField(max_length=100, null=True)

    def __str__(self) -> str:
        return f"InheritedModel {self.pk}"


class SearchModel(django.db.models.Model):
    """Encrypted fields with search indexes (features/encrypted-fields/adr/0007-exact-match-search-index.md)."""

    # The index is declared before its source, to check that null is copied anyway.
    email_index = fields.EncryptedSearchIndex(source="email", unique=True)
    email = fields.EncryptedEmailField(null=True)
    code = fields.EncryptedCharField(max_length=20)
    code_index = fields.EncryptedSearchIndex(source="code", context="testapp.fixed-context")
    number = fields.EncryptedIntegerField(null=True)
    number_index = fields.EncryptedSearchIndex(source="number")
    amount = fields.EncryptedDecimalField(max_digits=5, decimal_places=2, null=True)
    amount_index = fields.EncryptedSearchIndex(source="amount")
    moment = fields.EncryptedDateTimeField(null=True)
    moment_index = fields.EncryptedSearchIndex(source="moment")
    day = fields.EncryptedDateField(null=True)
    day_index = fields.EncryptedSearchIndex(source="day")
    token = fields.EncryptedUUIDField(null=True)
    token_index = fields.EncryptedSearchIndex(source="token")

    def __str__(self) -> str:
        return f"SearchModel {self.pk}"
