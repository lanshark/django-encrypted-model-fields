import datetime
import zoneinfo

from django.db import connection
from django.test import TestCase, override_settings

from encrypted_model_fields import fields

from . import models

UTC = datetime.timezone.utc


def _raw(pk: int) -> str:
    table = connection.ops.quote_name(models.TestModel._meta.db_table)
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT enc_datetime_field FROM {table} WHERE id = %s", [pk])
        return cursor.fetchone()[0]


def _write_raw(pk: int, value: str) -> None:
    table = connection.ops.quote_name(models.TestModel._meta.db_table)
    with connection.cursor() as cursor:
        cursor.execute(f"UPDATE {table} SET enc_datetime_field = %s WHERE id = %s", [value, pk])


def _create(dt) -> models.TestModel:
    return models.TestModel.objects.create(enc_char_field="c", enc_text_field="t", enc_datetime_field=dt)


@override_settings(TIME_ZONE="America/New_York", USE_TZ=True)
class TestDateTimeNonUtcTimeZone(TestCase):
    def test_round_trip_utc_value(self):
        dt = datetime.datetime(2020, 6, 1, 12, 0, tzinfo=UTC)
        inst = _create(dt)
        loaded = models.TestModel.objects.get(pk=inst.pk).enc_datetime_field
        self.assertEqual(loaded, dt)

    def test_round_trip_other_offset(self):
        dt = datetime.datetime(2020, 1, 15, 9, 30, 15, 123456, tzinfo=zoneinfo.ZoneInfo("Asia/Tokyo"))
        inst = _create(dt)
        loaded = models.TestModel.objects.get(pk=inst.pk).enc_datetime_field
        self.assertEqual(loaded, dt)
        self.assertEqual(loaded.utcoffset(), datetime.timedelta(hours=9))

    def test_stored_value_includes_offset(self):
        dt = datetime.datetime(2020, 6, 1, 12, 0, tzinfo=UTC)
        inst = _create(dt)
        self.assertEqual(fields.decrypt_str(_raw(inst.pk)), "2020-06-01T12:00:00+00:00")

    def test_legacy_naive_row_is_read_as_utc(self):
        # 0.6.x on SQLite/MySQL stored aware values as naive UTC strings.
        inst = _create(None)
        _write_raw(inst.pk, fields.encrypt_str("2020-06-01 12:00:00").decode("utf-8"))
        loaded = models.TestModel.objects.get(pk=inst.pk).enc_datetime_field
        self.assertEqual(loaded, datetime.datetime(2020, 6, 1, 12, 0, tzinfo=UTC))

    def test_legacy_aware_row_is_read_unchanged(self):
        # 0.6.x on PostgreSQL stored str() of the aware value, offset included.
        inst = _create(None)
        _write_raw(inst.pk, fields.encrypt_str("2020-06-01 12:00:00+02:00").decode("utf-8"))
        loaded = models.TestModel.objects.get(pk=inst.pk).enc_datetime_field
        self.assertEqual(loaded, datetime.datetime(2020, 6, 1, 10, 0, tzinfo=UTC))


@override_settings(TIME_ZONE="America/New_York", USE_TZ=False)
class TestDateTimeWithoutTimeZoneSupport(TestCase):
    def test_naive_round_trip(self):
        dt = datetime.datetime(2020, 6, 1, 12, 0)
        inst = _create(dt)
        loaded = models.TestModel.objects.get(pk=inst.pk).enc_datetime_field
        self.assertEqual(loaded, dt)
        self.assertIsNone(loaded.tzinfo)
