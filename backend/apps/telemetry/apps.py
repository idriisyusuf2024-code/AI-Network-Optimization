from django.apps import AppConfig
from django.db.models.signals import post_migrate


class TelemetryConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.telemetry"
    label = "telemetry"
    verbose_name = "Telemetry"

    def ready(self):
        post_migrate.connect(_seed_periodic_tasks, sender=self)


def _seed_periodic_tasks(sender, **kwargs):
    """Register the collection + partition-maintenance Celery Beat
    schedules automatically after every `migrate`, so a fresh environment
    needs zero manual Celery Beat setup — same zero-touch pattern
    `accounts.apps` uses to seed RBAC role Groups.
    """
    from django.conf import settings
    from django_celery_beat.models import IntervalSchedule, PeriodicTask

    poll_schedule, _ = IntervalSchedule.objects.get_or_create(
        every=settings.AIRCONTROL_TELEMETRY_POLL_INTERVAL_SECONDS,
        period=IntervalSchedule.SECONDS,
    )
    PeriodicTask.objects.update_or_create(
        name="telemetry.collect_via_aircontrol",
        defaults={
            "task": "apps.telemetry.tasks.collect_via_aircontrol_task",
            "interval": poll_schedule,
            "enabled": True,
        },
    )

    snmp_ssh_poll_schedule, _ = IntervalSchedule.objects.get_or_create(
        every=settings.SNMP_SSH_TELEMETRY_POLL_INTERVAL_SECONDS,
        period=IntervalSchedule.SECONDS,
    )
    PeriodicTask.objects.update_or_create(
        name="telemetry.collect_via_snmp_ssh",
        defaults={
            "task": "apps.telemetry.tasks.collect_via_snmp_ssh_task",
            "interval": snmp_ssh_poll_schedule,
            "enabled": True,
        },
    )

    daily_schedule, _ = IntervalSchedule.objects.get_or_create(every=1, period=IntervalSchedule.DAYS)
    PeriodicTask.objects.update_or_create(
        name="telemetry.ensure_partitions",
        defaults={
            "task": "apps.telemetry.tasks.ensure_partitions_task",
            "interval": daily_schedule,
            "enabled": True,
        },
    )
