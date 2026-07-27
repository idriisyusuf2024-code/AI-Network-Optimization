import factory
from factory.django import DjangoModelFactory

from apps.customers.models import Subscriber, SubscriberStatus
from apps.towers.tests.factories import SectorFactory


class SubscriberFactory(DjangoModelFactory):
    class Meta:
        model = Subscriber
        django_get_or_create = ("account_number",)

    account_number = factory.Sequence(lambda n: f"ACC-{n:06d}")
    full_name = factory.Sequence(lambda n: f"Subscriber {n}")
    email = factory.LazyAttribute(lambda o: f"{o.account_number.lower()}@example.com")
    sector = factory.SubFactory(SectorFactory)
    status = SubscriberStatus.ACTIVE
