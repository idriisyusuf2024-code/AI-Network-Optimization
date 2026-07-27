from django.core.management.base import BaseCommand

from apps.analytics.tasks import (
    run_congestion_capacity_forecasts_task,
    run_customer_experience_scoring_task,
    run_device_analytics_task,
)


class Command(BaseCommand):
    help = (
        "Run all analytics recomputation synchronously right now: device "
        "analytics (health score, anomaly detection, interference/hidden-node, "
        "hardware failure risk), congestion/capacity forecasts, and customer "
        "experience scoring."
    )

    def handle(self, *args, **options):
        device_result = run_device_analytics_task()
        self.stdout.write(self.style.SUCCESS(f"Device analytics: {device_result}"))

        sector_result = run_congestion_capacity_forecasts_task()
        self.stdout.write(self.style.SUCCESS(f"Congestion/capacity forecasts: {sector_result}"))

        subscriber_result = run_customer_experience_scoring_task()
        self.stdout.write(self.style.SUCCESS(f"Customer experience scoring: {subscriber_result}"))
