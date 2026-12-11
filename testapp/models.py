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

    def __str__(self) -> str:
        return f"TestModel {self.pk}"


class InheritedModel(TestModel):
    """A multi-table child of TestModel, for checking that inherited fields are rotated once."""

    enc_extra_field = fields.EncryptedCharField(max_length=100, null=True)

    def __str__(self) -> str:
        return f"InheritedModel {self.pk}"
