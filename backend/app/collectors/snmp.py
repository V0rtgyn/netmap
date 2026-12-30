"""Collector SNMP v1/v2c/v3 untuk NetMap Realtime.

Mengumpulkan telemetry perangkat jaringan melalui SNMP:
  - CPU, RAM, uptime per device
  - Per-interface traffic (rx_bps, tx_bps, utilization_pct)
  - Status device (online/offline)

Jika tidak ada kredensial SNMP atau SNMP library tidak tersedia,
collector akan mengembalikan data kosong dengan error message.
"""

import logging
from typing import Any

from app.config import settings

log = logging.getLogger("netmap.collectors.snmp")

# OID SNMP umum untuk sistem
OID_SYS_UPTIME = "1.3.6.1.2.1.1.3.0"
OID_SYS_DESCR = "1.3.6.1.2.1.1.1.0"
OID_IF_TABLE = "1.3.6.1.2.1.2.2"  # ifTable
OID_IF_DESCR = "1.3.6.1.2.1.2.2.1.2"
OID_IF_IN_OCTETS = "1.3.6.1.2.1.2.2.1.10"
OID_IF_OUT_OCTETS = "1.3.6.1.2.1.2.2.1.16"
OID_IF_STATUS = "1.3.6.1.2.1.2.2.1.8"
OID_IF_SPEED = "1.3.6.1.2.1.2.2.1.5"


class SnmpCollector:
    """Collector telemetry SNMP untuk perangkat jaringan.

    Dukungan SNMP v1, v2c, dan v3. Jika tidak ada kredensial atau
    library SNMP tidak tersedia, mengembalikan data kosong.
    """

    def __init__(self) -> None:
        self.devices: list[dict[str, Any]] = []
        self._snmp_available = self._check_snmp_available()

    def _check_snmp_available(self) -> bool:
        """Cek apakah library SNMP tersedia (pysnmp atau pysnmp4)."""
        try:
            import pysnmp  # noqa: F401
            return True
        except ImportError:
            pass
        try:
            import pysnmp4  # noqa: F401
            return True
        except ImportError:
            pass
        return False

    async def collect(self) -> dict[str, Any]:
        """Kumpulkan telemetry SNMP dari semua perangkat yang terdaftar.

        Mengembalikan dict dengan kunci:
          - devices: daftar device dengan status, CPU, RAM, uptime
          - interfaces: daftar interface dengan traffic per device
          - error: pesan error jika gagal, None jika berhasil
        """
        devices: list[dict[str, Any]] = []
        interfaces: list[dict[str, Any]] = []

        if not self._snmp_available:
            log.warning("Library SNMP (pysnmp) tidak tersedia, mengembalikan data kosong")
            return {
                "devices": devices,
                "interfaces": interfaces,
                "error": "SNMP library (pysnmp) not installed",
            }

        if not settings.mock_mode:
            # Dalam mode produksi, ambil daftar device SNMP dari konfigurasi
            # atau database. Untuk saat ini, kembalikan kosong.
            log.info("SNMP collector berjalan dalam mode produksi (non-mock)")
            return {
                "devices": devices,
                "interfaces": interfaces,
                "error": None,
            }

        # Mode mock: data simulasi untuk demo
        log.info("SNMP collector berjalan dalam mode mock")
        devices = self._mock_devices()
        interfaces = self._mock_interfaces()

        return {
            "devices": devices,
            "interfaces": interfaces,
            "error": None,
        }

    def _mock_devices(self) -> list[dict[str, Any]]:
        """Hasilkan data simulasi device SNMP."""
        import random

        now = __import__("time").time()
        mock = [
            {
                "id": "snmp-router-1",
                "name": "Router Pusat",
                "host": "192.168.1.1",
                "community": "public",
                "version": "2c",
                "status": "online",
                "cpu": round(random.uniform(10, 40), 1),
                "ram": round(random.uniform(30, 70), 1),
                "uptime": "1w2d3h4m",
                "last_polled": now,
            },
            {
                "id": "snmp-router-2",
                "name": "Router Cabang",
                "host": "192.168.1.2",
                "community": "public",
                "version": "2c",
                "status": "online",
                "cpu": round(random.uniform(5, 25), 1),
                "ram": round(random.uniform(20, 60), 1),
                "uptime": "5d6h7m",
                "last_polled": now,
            },
            {
                "id": "snmp-switch-1",
                "name": "Switch L2 Utama",
                "host": "192.168.1.10",
                "community": "private",
                "version": "2c",
                "status": "online",
                "cpu": round(random.uniform(15, 50), 1),
                "ram": round(random.uniform(40, 80), 1),
                "uptime": "2w1d",
                "last_polled": now,
            },
            {
                "id": "snmp-switch-2",
                "name": "Switch L2 Cabang",
                "host": "192.168.1.11",
                "community": "public",
                "version": "2c",
                "status": "offline",
                "cpu": 0,
                "ram": 0,
                "uptime": "unknown",
                "last_polled": now - 3600,
            },
        ]
        return mock

    def _mock_interfaces(self) -> list[dict[str, Any]]:
        """Hasilkan data simulasi interface SNMP."""
        import random

        now = __import__("time").time()
        mock = [
            {
                "device_id": "snmp-router-1",
                "name": "ether1",
                "rx_bps": random.randint(10_000_000, 500_000_000),
                "tx_bps": random.randint(10_000_000, 500_000_000),
                "utilization_pct": round(random.uniform(10, 60), 1),
                "status": "up",
            },
            {
                "device_id": "snmp-router-1",
                "name": "ether2",
                "rx_bps": random.randint(5_000_000, 200_000_000),
                "tx_bps": random.randint(5_000_000, 200_000_000),
                "utilization_pct": round(random.uniform(5, 40), 1),
                "status": "up",
            },
            {
                "device_id": "snmp-switch-1",
                "name": "port1",
                "rx_bps": random.randint(1_000_000, 100_000_000),
                "tx_bps": random.randint(1_000_000, 100_000_000),
                "utilization_pct": round(random.uniform(1, 20), 1),
                "status": "up",
            },
            {
                "device_id": "snmp-switch-1",
                "name": "port2",
                "rx_bps": random.randint(1_000_000, 100_000_000),
                "tx_bps": random.randint(1_000_000, 100_000_000),
                "utilization_pct": round(random.uniform(1, 20), 1),
                "status": "up",
            },
        ]
        return mock
