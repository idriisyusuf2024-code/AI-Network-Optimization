import factory
from django.contrib.gis.geos import Point
from factory.django import DjangoModelFactory

from apps.towers.models import FrequencyBand, Sector, SiteStatus, TowerSite


class TowerSiteFactory(DjangoModelFactory):
    class Meta:
        model = TowerSite
        django_get_or_create = ("code",)

    name = factory.Sequence(lambda n: f"Tower Site {n}")
    code = factory.Sequence(lambda n: f"TWR-{n:03d}")
    location = factory.LazyFunction(lambda: Point(-97.7431, 30.2672))  # Austin, TX
    status = SiteStatus.ACTIVE


class SectorFactory(DjangoModelFactory):
    class Meta:
        model = Sector
        django_get_or_create = ("tower_site", "name")

    tower_site = factory.SubFactory(TowerSiteFactory)
    name = factory.Sequence(lambda n: f"Sector {n}")
    azimuth_degrees = 120
    beamwidth_degrees = 90
    frequency_band = FrequencyBand.BAND_5GHZ
    center_frequency_mhz = 5500
    channel_width_mhz = 20
    tx_power_dbm = 24.0
    antenna_gain_dbi = 20.0
    status = SiteStatus.ACTIVE
