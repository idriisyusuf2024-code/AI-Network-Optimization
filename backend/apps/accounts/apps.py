from django.apps import AppConfig
from django.db.models.signals import post_migrate


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.accounts"
    label = "accounts"
    verbose_name = "Accounts & Access Control"

    def ready(self):
        from apps.accounts import signals  # noqa: F401

        post_migrate.connect(_seed_role_groups, sender=self)


def _seed_role_groups(sender, **kwargs):
    """Ensure a Django Group exists for every RBAC role so permissions can
    be assigned per-role through the standard auth Group/Permission tables.
    Runs automatically after every `migrate`.
    """
    from django.contrib.auth.models import Group

    from apps.accounts.models import RoleChoices

    for value, _label in RoleChoices.choices:
        Group.objects.get_or_create(name=value)
