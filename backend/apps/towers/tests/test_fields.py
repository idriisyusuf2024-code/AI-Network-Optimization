import pytest
from django.core.exceptions import ImproperlyConfigured
from django.db import connection

from apps.towers.tests.factories import SectorFactory

pytestmark = pytest.mark.django_db


def test_ssh_credentials_round_trip_through_the_orm(settings):
    settings.FIELD_ENCRYPTION_KEY = "5YyWfp3oa5oMSqczZl5_P9pdnaRV_gVJ1rrHNifbens="
    sector = SectorFactory(ssh_username="admin", ssh_password="real-secret")

    reloaded = sector.__class__.objects.get(pk=sector.pk)

    assert reloaded.ssh_username == "admin"
    assert reloaded.ssh_password == "real-secret"


def test_ssh_password_is_not_stored_as_plaintext(settings):
    settings.FIELD_ENCRYPTION_KEY = "5YyWfp3oa5oMSqczZl5_P9pdnaRV_gVJ1rrHNifbens="
    sector = SectorFactory(ssh_password="real-secret")

    with connection.cursor() as cursor:
        cursor.execute("SELECT ssh_password FROM towers_sector WHERE id = %s", [sector.pk])
        raw_value = cursor.fetchone()[0]

    assert raw_value != "real-secret"
    assert "real-secret" not in raw_value


def test_blank_credentials_never_touch_encryption(settings):
    settings.FIELD_ENCRYPTION_KEY = ""  # deliberately unset — must not matter for blank values
    sector = SectorFactory(ssh_username="", ssh_password="")

    reloaded = sector.__class__.objects.get(pk=sector.pk)

    assert reloaded.ssh_username == ""
    assert reloaded.ssh_password == ""


def test_saving_a_real_value_without_encryption_key_raises(settings):
    settings.FIELD_ENCRYPTION_KEY = ""

    with pytest.raises(ImproperlyConfigured):
        SectorFactory(ssh_password="real-secret")
