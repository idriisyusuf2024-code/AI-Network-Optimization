from django.core.management import CommandError
from django.core.management.base import BaseCommand

from apps.devices.models import Device
from apps.telemetry.services.ingestion import poll_device


class Command(BaseCommand):
    help = "Collect telemetry for one device right now via SNMP/SSH (devices AirControl doesn't cover)."

    def add_arguments(self, parser):
        parser.add_argument("--id", type=int, required=True, help="Device primary key.")
        parser.add_argument(
            "--method",
            choices=["snmp", "ssh"],
            default=None,
            help="Restrict to one collector; omit to try SNMP then fall back to SSH.",
        )

    def handle(self, *args, **options):
        try:
            device = Device.objects.get(pk=options["id"])
        except Device.DoesNotExist as exc:
            raise CommandError(f"No device with id {options['id']}") from exc

        reading = poll_device(device, method=options["method"])
        if reading is None:
            self.stdout.write(
                self.style.WARNING(
                    f"Device {device.pk} ({device.name}) did not respond "
                    f"via {options['method'] or 'SNMP/SSH'} — check ip_address, "
                    "credentials, and firewall access."
                )
            )
            return

        self.stdout.write(
            self.style.SUCCESS(
                f"Recorded reading {reading.pk} for device {device.pk} ({device.name}) "
                f"via {reading.source}: rssi={reading.rssi_dbm} ccq={reading.ccq_percent} "
                f"uptime={reading.uptime_seconds}s"
            )
        )
