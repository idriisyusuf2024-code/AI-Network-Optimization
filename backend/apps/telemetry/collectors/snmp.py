from __future__ import annotations

import asyncio
import logging

from django.conf import settings
from pysnmp.hlapi.asyncio import (
    CommunityData,
    ContextData,
    ObjectIdentity,
    ObjectType,
    SnmpEngine,
    UdpTransportTarget,
    getCmd,
)

from apps.telemetry.collectors.base import CollectedReading, TelemetryCollector
from apps.telemetry.models import TelemetrySource

logger = logging.getLogger(__name__)

# --- Confident: MIB-II, mandatory on every SNMP agent -----------------------
OID_SYS_UPTIME = "1.3.6.1.2.1.1.3.0"  # hundredths of a second

# --- Reasonably confident: UCD-SNMP-MIB, standard on net-snmp-based agents.
# AirOS devices are Linux-based and commonly expose this, but it hasn't been
# confirmed against a real unit — verify once you have SNMP access.
OID_CPU_LOAD_1MIN_INT = "1.3.6.1.4.1.2021.10.1.5.1"  # laLoadInt.1, load average * 100
OID_MEM_TOTAL_REAL_KB = "1.3.6.1.4.1.2021.4.5.0"  # memTotalReal
OID_MEM_AVAIL_REAL_KB = "1.3.6.1.4.1.2021.4.6.0"  # memAvailReal

# --- UNVERIFIED PLACEHOLDERS ------------------------------------------------
# Ubiquiti's IANA enterprise number (41112) is a public, confirmed fact, but
# the specific sub-OIDs airMax radios use for RSSI/CCQ/noise floor are NOT
# publicly documented well enough to hardcode with confidence. These values
# are placeholders only — walk a real device's MIB tree
# (`snmpwalk -v2c -c <community> <ip> 1.3.6.1.4.1.41112`) and replace them
# before relying on this collector for anything beyond uptime/CPU/memory.
UBNT_ENTERPRISE_OID_ROOT = "1.3.6.1.4.1.41112"
OID_UBNT_RSSI_UNVERIFIED = f"{UBNT_ENTERPRISE_OID_ROOT}.1.4.7.1.1.4.1"
OID_UBNT_CCQ_UNVERIFIED = f"{UBNT_ENTERPRISE_OID_ROOT}.1.4.7.1.1.5.1"
OID_UBNT_NOISE_FLOOR_UNVERIFIED = f"{UBNT_ENTERPRISE_OID_ROOT}.1.4.7.1.1.6.1"


class SNMPTelemetryCollector(TelemetryCollector):
    """Fallback collector for devices AirControl doesn't cover. Uses
    `pysnmp`'s asyncio API (the only API this package version ships —
    there's no synchronous compatibility layer), run to completion via
    `asyncio.run` per call to keep the same synchronous `collect()`
    interface every other collector uses.
    """

    source = TelemetrySource.SNMP

    def __init__(self, community: str | None = None, port: int | None = None, timeout: int | None = None):
        self.community = community or settings.SNMP_DEFAULT_COMMUNITY
        self.port = port or settings.SNMP_PORT
        self.timeout = timeout or settings.SNMP_TIMEOUT_SECONDS

    def collect(self, device) -> CollectedReading | None:
        if not device.ip_address:
            return None
        try:
            return asyncio.run(self._collect_async(device))
        except Exception:
            logger.exception("SNMP collection failed for device %s (%s)", device.pk, device.ip_address)
            return None

    async def _collect_async(self, device) -> CollectedReading | None:
        engine = SnmpEngine()
        transport = UdpTransportTarget((device.ip_address, self.port), timeout=self.timeout, retries=1)
        auth = CommunityData(self.community, mpModel=1)  # SNMPv2c
        context = ContextData()

        oids = [
            OID_SYS_UPTIME,
            OID_CPU_LOAD_1MIN_INT,
            OID_MEM_TOTAL_REAL_KB,
            OID_MEM_AVAIL_REAL_KB,
            OID_UBNT_RSSI_UNVERIFIED,
            OID_UBNT_CCQ_UNVERIFIED,
            OID_UBNT_NOISE_FLOOR_UNVERIFIED,
        ]
        error_indication, error_status, _error_index, var_binds = await getCmd(
            engine, auth, transport, context, *(ObjectType(ObjectIdentity(oid)) for oid in oids)
        )

        if error_indication:
            logger.warning("SNMP error for device %s: %s", device.pk, error_indication)
            return None
        if error_status:
            logger.warning("SNMP error status for device %s: %s", device.pk, error_status.prettyPrint())
            return None

        values = {}
        for oid, var_bind in zip(oids, var_binds, strict=True):
            _name, value = var_bind
            values[oid] = None if value.isNoValue else value

        raw_payload = {oid: str(value) for oid, value in values.items() if value is not None}

        uptime_hundredths = values.get(OID_SYS_UPTIME)
        uptime_seconds = int(uptime_hundredths) // 100 if uptime_hundredths is not None else None

        mem_total = values.get(OID_MEM_TOTAL_REAL_KB)
        mem_avail = values.get(OID_MEM_AVAIL_REAL_KB)
        memory_percent = None
        if mem_total not in (None, 0) and mem_avail is not None:
            memory_percent = round(100 * (1 - (int(mem_avail) / int(mem_total))), 2)

        cpu_load_int = values.get(OID_CPU_LOAD_1MIN_INT)
        cpu_percent = min(int(cpu_load_int) / 100, 100.0) if cpu_load_int is not None else None

        rssi = values.get(OID_UBNT_RSSI_UNVERIFIED)
        ccq = values.get(OID_UBNT_CCQ_UNVERIFIED)
        noise_floor = values.get(OID_UBNT_NOISE_FLOOR_UNVERIFIED)

        return CollectedReading(
            status="online",
            uptime_seconds=uptime_seconds,
            cpu_percent=cpu_percent,
            memory_percent=memory_percent,
            rssi_dbm=int(rssi) if rssi is not None else None,
            ccq_percent=float(ccq) if ccq is not None else None,
            noise_floor_dbm=int(noise_floor) if noise_floor is not None else None,
            raw_payload=raw_payload,
        )
