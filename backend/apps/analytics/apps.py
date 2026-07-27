from django.apps import AppConfig
from django.db.models.signals import post_migrate


class AnalyticsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.analytics"
    label = "analytics"
    verbose_name = "AI Analytics"

    def ready(self):
        post_migrate.connect(_seed_periodic_tasks, sender=self)


def _seed_periodic_tasks(sender, **kwargs):
    """Register the analytics recomputation schedules automatically after
    every `migrate` — same zero-touch pattern `accounts`/`telemetry` use.
    """
    from django_celery_beat.models import IntervalSchedule, PeriodicTask

    every_30_min, _ = IntervalSchedule.objects.get_or_create(every=30, period=IntervalSchedule.MINUTES)
    PeriodicTask.objects.update_or_create(
        name="analytics.run_device_analytics",
        defaults={
            "task": "apps.analytics.tasks.run_device_analytics_task",
            "interval": every_30_min,
            "enabled": True,
        },
    )

    every_hour, _ = IntervalSchedule.objects.get_or_create(every=1, period=IntervalSchedule.HOURS)
    PeriodicTask.objects.update_or_create(
        name="analytics.run_congestion_capacity_forecasts",
        defaults={
            "task": "apps.analytics.tasks.run_congestion_capacity_forecasts_task",
            "interval": every_hour,
            "enabled": True,
        },
    )
    PeriodicTask.objects.update_or_create(
        name="analytics.run_customer_experience_scoring",
        defaults={
            "task": "apps.analytics.tasks.run_customer_experience_scoring_task",
            "interval": every_hour,
            "enabled": True,
        },
    )
