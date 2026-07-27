from django.apps import AppConfig
from django.db.models.signals import post_migrate


class OptimizationConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.optimization"
    label = "optimization"
    verbose_name = "Optimization"

    def ready(self):
        post_migrate.connect(_seed_periodic_tasks, sender=self)


def _seed_periodic_tasks(sender, **kwargs):
    """Register the recommendation-generation schedule automatically after
    every `migrate` — same zero-touch pattern every prior phase uses.
    """
    from django_celery_beat.models import IntervalSchedule, PeriodicTask

    every_6_hours, _ = IntervalSchedule.objects.get_or_create(every=6, period=IntervalSchedule.HOURS)
    PeriodicTask.objects.update_or_create(
        name="optimization.generate_recommendations",
        defaults={
            "task": "apps.optimization.tasks.generate_recommendations_task",
            "interval": every_6_hours,
            "enabled": True,
        },
    )
