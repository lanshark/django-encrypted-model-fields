"""Search key handling and digests (features/encrypted-fields/adr/0007-exact-match-search-index.md)."""

import base64
import hashlib
import hmac
import io

import cryptography.fernet
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.test import SimpleTestCase, override_settings

from encrypted_model_fields import fields

KEY_A_BYTES = bytes(range(32))
KEY_B_BYTES = bytes(range(32, 64))
KEY_A = base64.urlsafe_b64encode(KEY_A_BYTES).decode("ascii")
KEY_B = base64.urlsafe_b64encode(KEY_B_BYTES).decode("ascii")


def expected_digest(key: bytes, context: str, text: str) -> str:
    """Compute a digest independently of the package, as ADR 0007 specifies."""
    subkey = hmac.new(key, b"encrypted_model_fields.search:" + context.encode("utf-8"), hashlib.sha256).digest()
    return hmac.new(subkey, text.encode("utf-8"), hashlib.sha256).hexdigest()


class SearchKeySettingTests(SimpleTestCase):
    def test_single_key(self):
        with override_settings(FIELD_ENCRYPTION_SEARCH_KEY=KEY_A):
            self.assertEqual(fields._get_search_keys(), [KEY_A_BYTES])

    def test_bytes_key(self):
        with override_settings(FIELD_ENCRYPTION_SEARCH_KEY=KEY_A.encode("ascii")):
            self.assertEqual(fields._get_search_keys(), [KEY_A_BYTES])

    def test_list_and_tuple_keep_order(self):
        for configured in ([KEY_B, KEY_A], (KEY_B, KEY_A)):
            with (
                self.subTest(type=type(configured).__name__),
                override_settings(FIELD_ENCRYPTION_SEARCH_KEY=configured),
            ):
                self.assertEqual(fields._get_search_keys(), [KEY_B_BYTES, KEY_A_BYTES])

    def test_missing_or_empty_setting_raises(self):
        for configured in (None, "", [], ()):
            with (
                self.subTest(configured=configured),
                override_settings(FIELD_ENCRYPTION_SEARCH_KEY=configured),
                self.assertRaisesMessage(ImproperlyConfigured, "FIELD_ENCRYPTION_SEARCH_KEY must be defined"),
            ):
                fields._get_search_keys()

    def test_setting_not_defined_raises(self):
        # testapp/settings.py does not define FIELD_ENCRYPTION_SEARCH_KEY.
        fields._reset_search_keys(setting="FIELD_ENCRYPTION_SEARCH_KEY")
        with self.assertRaisesMessage(ImproperlyConfigured, "FIELD_ENCRYPTION_SEARCH_KEY must be defined"):
            fields._get_search_keys()

    def test_invalid_base64_raises_without_the_key(self):
        bad = "not base64!" + KEY_A
        with (
            override_settings(FIELD_ENCRYPTION_SEARCH_KEY=[KEY_A, bad]),
            self.assertRaisesMessage(ImproperlyConfigured, "key 2 is not valid urlsafe base64") as cm,
        ):
            fields._get_search_keys()
        self.assertNotIn(bad, str(cm.exception))

    def test_non_ascii_and_non_string_keys_raise(self):
        for configured in ("é" * 44, 12345):
            with (
                self.subTest(configured=configured),
                override_settings(FIELD_ENCRYPTION_SEARCH_KEY=configured),
                self.assertRaises(ImproperlyConfigured),
            ):
                fields._get_search_keys()

    def test_short_key_raises_without_the_key(self):
        short = base64.urlsafe_b64encode(bytes(31)).decode("ascii")
        with (
            override_settings(FIELD_ENCRYPTION_SEARCH_KEY=short),
            self.assertRaisesMessage(ImproperlyConfigured, "key 1 is too short") as cm,
        ):
            fields._get_search_keys()
        self.assertNotIn(short, str(cm.exception))

    def test_cache_resets_when_setting_changes(self):
        with override_settings(FIELD_ENCRYPTION_SEARCH_KEY=KEY_A):
            digest_a = fields._search_digest("x", "app.model.field")
            with override_settings(FIELD_ENCRYPTION_SEARCH_KEY=KEY_B):
                self.assertEqual(fields._get_search_keys(), [KEY_B_BYTES])
                self.assertNotEqual(fields._search_digest("x", "app.model.field"), digest_a)
            self.assertEqual(fields._search_digest("x", "app.model.field"), digest_a)

    def test_fernet_key_is_independent(self):
        # Changing FIELD_ENCRYPTION_KEY does not change search digests.
        with override_settings(FIELD_ENCRYPTION_SEARCH_KEY=KEY_A):
            digest = fields._search_digest("x", "app.model.field")
            with override_settings(FIELD_ENCRYPTION_KEY=cryptography.fernet.Fernet.generate_key()):
                self.assertEqual(fields._search_digest("x", "app.model.field"), digest)


@override_settings(FIELD_ENCRYPTION_SEARCH_KEY=[KEY_A, KEY_B])
class SearchDigestTests(SimpleTestCase):
    def test_known_answer(self):
        self.assertEqual(
            fields._search_digest("alice@example.com", "testapp.customer.email"),
            expected_digest(KEY_A_BYTES, "testapp.customer.email", "alice@example.com"),
        )

    def test_digest_is_64_hex_characters(self):
        digest = fields._search_digest("x", "c")
        self.assertEqual(len(digest), 64)
        int(digest, 16)

    def test_deterministic(self):
        self.assertEqual(fields._search_digest("x", "c"), fields._search_digest("x", "c"))

    def test_context_changes_digest(self):
        self.assertNotEqual(
            fields._search_digest("x", "testapp.a.email"), fields._search_digest("x", "testapp.b.email")
        )

    def test_text_changes_digest(self):
        self.assertNotEqual(fields._search_digest("x", "c"), fields._search_digest("X", "c"))

    def test_unicode_text_and_context(self):
        self.assertEqual(
            fields._search_digest("Zoë 日本", "app.modèle.champ"),
            expected_digest(KEY_A_BYTES, "app.modèle.champ", "Zoë 日本"),
        )

    def test_digests_cover_every_key_first_key_first(self):
        self.assertEqual(
            fields._search_digests("x", "c"),
            [expected_digest(KEY_A_BYTES, "c", "x"), expected_digest(KEY_B_BYTES, "c", "x")],
        )
        self.assertEqual(fields._search_digests("x", "c")[0], fields._search_digest("x", "c"))


class GenerateSearchKeyCommandTests(SimpleTestCase):
    def test_search_option_prints_a_valid_search_key(self):
        out = io.StringIO()
        call_command("generate_encryption_key", "--search", stdout=out)
        key = out.getvalue().strip()
        with override_settings(FIELD_ENCRYPTION_SEARCH_KEY=key):
            self.assertEqual(len(fields._get_search_keys()[0]), 32)

    def test_search_keys_are_random(self):
        keys = set()
        for _ in range(3):
            out = io.StringIO()
            call_command("generate_encryption_key", "--search", stdout=out)
            keys.add(out.getvalue())
        self.assertEqual(len(keys), 3)

    def test_default_still_prints_a_fernet_key(self):
        out = io.StringIO()
        call_command("generate_encryption_key", stdout=out)
        cryptography.fernet.Fernet(out.getvalue().strip())
