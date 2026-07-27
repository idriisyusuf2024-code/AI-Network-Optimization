from django.apps import AppConfig
from django.db.models.signals import post_migrate


class AutomationConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.automation"
    label = "automation"
    verbose_name = "Automation"

    def ready(self):
        post_migrate.connect(_seed_periodic_tasks, sender=self)


def _seed_periodic_tasks(sender, **kwargs):
    """Register the scheduled-job execution sweep automatically after
    every `migrate` — same zero-touch pattern every prior phase uses.
    """
    from django_celery_beat.models import IntervalSchedule, PeriodicTask

    every_5_min, _ = IntervalSchedule.objects.get_or_create(every=5, period=IntervalSchedule.MINUTES)
    PeriodicTask.objects.update_or_create(
        name="automation.execute_scheduled_jobs",
        defaults={
            "task": "apps.automation.tasks.execute_scheduled_jobs_task",
            "interval": every_5_min,
            "enabled": True,
        },
    )
