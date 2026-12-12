"""Types that users of the package see, checked by mypy (see docs/adr/0006-ship-type-hints.md).

Not run by pytest: mypy checks each assert_type() against what it infers.
"""

import datetime
import decimal
import uuid
from typing import Any

import cryptography.fernet
from django.contrib import admin
from typing_extensions import assert_type

from encrypted_model_fields import fields
from encrypted_model_fields.admin import MaskedFieldsAdminMixin, mask

from . import models


def field_values(obj: models.TestModel, search: models.SearchModel) -> None:
    assert_type(obj.enc_char_field, str)
    assert_type(obj.enc_text_field, str)
    assert_type(obj.enc_date_field, datetime.date | None)
    assert_type(obj.enc_datetime_field, datetime.datetime | None)
    assert_type(obj.enc_boolean_field, bool)
    assert_type(obj.enc_integer_field, int | None)
    assert_type(obj.enc_big_integer_field, int | None)
    assert_type(obj.enc_decimal_field, decimal.Decimal | None)
    assert_type(obj.enc_float_field, float | None)
    assert_type(obj.enc_uuid_field, uuid.UUID | None)
    assert_type(obj.enc_url_field, str | None)
    assert_type(obj.enc_time_field, datetime.time | None)
    assert_type(obj.enc_json_field, Any | None)
    assert_type(obj.enc_binary_field, bytes | None)
    assert_type(search.email, str | None)
    assert_type(search.email_index, str | None)


def public_functions() -> None:
    assert_type(fields.encrypt_str("x"), bytes)
    assert_type(fields.decrypt_str("x"), str)
    assert_type(fields.get_crypter(), cryptography.fernet.MultiFernet)
    assert_type(fields.parse_key(b"key"), cryptography.fernet.Fernet)
    assert_type(mask("123-45-6789"), Any)
    assert_type(mask(None, visible=0), Any)


class CustomerAdmin(MaskedFieldsAdminMixin, admin.ModelAdmin[models.SearchModel]):
    list_display = ["email", "number"]
    masked_fields = {"email": 4}

    def can_view_unmasked(self, request: Any, field_name: str) -> bool:
        return request.user.is_superuser and field_name == "email"
