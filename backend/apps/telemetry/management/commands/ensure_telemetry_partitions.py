from django.core.management.base import BaseCommand

from apps.telemetry.services.partitions import ensure_future_partitions


class Command(BaseCommand):
    help = "Create any missing monthly partitions for TelemetryReading ahead of the current date."

    def add_arguments(self, parser):
        parser.add_argument(
            "--months-ahead",
            type=int,
            default=3,
            help="Number of months (including the current one) to ensure partitions exist for.",
        )

    def handle(self, *args, **options):
        created = ensure_future_partitions(months_ahead=options["months_ahead"])
        if created:
            self.stdout.write(self.style.SUCCESS(f"Created partitions: {created}"))
        else:
            self.stdout.write(self.style.SUCCESS("All required partitions already exist."))
