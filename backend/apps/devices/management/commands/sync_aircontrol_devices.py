from django.core.management.base import BaseCommand

from apps.devices.integrations.aircontrol.exceptions import AirControlError, AirControlNotConfiguredError
from apps.devices.integrations.aircontrol.service import AirControlSyncService


class Command(BaseCommand):
    help = "Sync device inventory from AirControl into the local Device table."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Report what would change without writing to the database.",
        )

    def handle(self, *args, **options):
        try:
            result = AirControlSyncService().sync(dry_run=options["dry_run"])
        except AirControlNotConfiguredError:
            self.stdout.write(
                self.style.WARNING(
                    "AIRCONTROL_BASE_URL is not configured — nothing to sync. "
                    "Set AIRCONTROL_BASE_URL and credentials in .env once available."
                )
            )
            return
        except AirControlError as exc:
            self.stderr.write(self.style.ERROR(f"AirControl sync failed: {exc}"))
            raise SystemExit(1) from exc

        self.stdout.write(self.style.SUCCESS(f"AirControl sync result: {result}"))
