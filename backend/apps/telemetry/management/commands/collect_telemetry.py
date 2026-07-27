from django.core.management.base import BaseCommand

from apps.telemetry.services.ingestion import collect_and_record_all_via_aircontrol


class Command(BaseCommand):
    help = "Collect telemetry for all AirControl-known devices right now."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Report what would be collected without writing to the database.",
        )

    def handle(self, *args, **options):
        result = collect_and_record_all_via_aircontrol(dry_run=options["dry_run"])
        self.stdout.write(self.style.SUCCESS(f"Telemetry collection result: {result}"))
