from django.contrib.auth.models import Group
from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.accounts.models import User


@receiver(post_save, sender=User)
def sync_user_role_group(sender, instance: User, **kwargs):
    """Keep the user's Django Group membership in sync with their `role`
    so `user.has_perm(...)` reflects whatever permissions an admin has
    assigned to that role's Group.
    """
    group, _ = Group.objects.get_or_create(name=instance.role)
    instance.groups.set([group])
