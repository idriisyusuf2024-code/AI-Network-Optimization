"""Small in-house field-level encryption for secrets that must live in the
database (per-sector SSH credential overrides — see `Sector.ssh_username`/
`ssh_password`) rather than only in env vars. Uses Fernet (symmetric,
authenticated encryption) from the `cryptography` package, already a
transitive dependency of paramiko/django-otp — confirmed importable in
the running container before writing this, no new package needed.

Deliberately not a general-purpose "encrypted field" library: this is the
one place in the codebase that needs it, kept small and understood rather
than pulling in a third-party field-encryption package we haven't
otherwise vetted.
"""

from __future__ import annotations

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import models


def _fernet():
    from cryptography.fernet import Fernet

    key = settings.FIELD_ENCRYPTION_KEY
    if not key:
        raise ImproperlyConfigured(
            "FIELD_ENCRYPTION_KEY must be set to store an encrypted field value "
            '(generate one with: python -c "from cryptography.fernet import Fernet; '
            'print(Fernet.generate_key().decode())")'
        )
    return Fernet(key.encode() if isinstance(key, str) else key)


class EncryptedCharField(models.TextField):
    """Stores ciphertext in the database, transparently encrypts on write
    and decrypts on read through the ORM. `TextField` (not a fixed-length
    `CharField`) since a Fernet token is longer than its plaintext.

    Only raises `ImproperlyConfigured` when an actual non-empty value is
    written without `FIELD_ENCRYPTION_KEY` configured — an empty value
    never touches Fernet at all, so deployments that don't use per-sector
    credential overrides are completely unaffected.
    """

    def get_prep_value(self, value):
        if not value:
            return value
        return _fernet().encrypt(value.encode()).decode()

    def from_db_value(self, value, expression, connection):
        if not value:
            return value
        from cryptography.fernet import InvalidToken

        try:
            return _fernet().decrypt(value.encode()).decode()
        except InvalidToken:
            # Key rotated/mismatched, or pre-existing plaintext. Surfacing
            # the raw stored value (rather than raising) keeps every read
            # of the Sector table from breaking — a garbled credential
            # just fails SSH auth later, the same honest-failure outcome
            # as any other wrong credential.
            return value
