import base64
import secrets

import cryptography.fernet
from django.core.management.base import BaseCommand

# Bytes in a key for FIELD_ENCRYPTION_SEARCH_KEY (features/encrypted-fields/adr/0007-exact-match-search-index.md).
SEARCH_KEY_BYTES = 32


class Command(BaseCommand):
    help = "Generates a new Fernet encryption key, or with --search a key for FIELD_ENCRYPTION_SEARCH_KEY"

    def add_arguments(self, parser):
        parser.add_argument(
            "--search",
            action="store_true",
            help="Print a key for FIELD_ENCRYPTION_SEARCH_KEY (search indexes) instead of a Fernet key.",
        )

    def handle(self, *args, search=False, **options):
        if search:
            key = base64.urlsafe_b64encode(secrets.token_bytes(SEARCH_KEY_BYTES))
        else:
            key = cryptography.fernet.Fernet.generate_key()
        self.stdout.write(key.decode("utf-8"), ending="\n")
