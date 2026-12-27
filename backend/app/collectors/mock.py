import logging
import random
from typing import Any

log = logging.getLogger("netmap.collectors.mock")


class MockCollector:
    """Generator data simulasi realistis untuk pengujian tanpa kredensial perangkat asli.

    Hasilkan:
      - 2 router MikroTik (router-1, router-2)
      - 1 node Proxmox (proxmox-1) dengan vmbr0 + VLAN 10/20/30
      - 6 VM/LXC dengan trafik fluktuatif
    """

    def __init__(self) -> None:
        self._counter_seed = {
            "rx": random.randint(100_000_000, 500_000_000),
            "tx": random.randint(100_000_000, 500_000_000),
        }

    async def collect(self) -> dict[str, Any]:
        # ---- MikroTik ----
        routers = [
            {
                "id": "router-1",
                "name": "Router Pusat",
                "ip": "192.168.1.1",
                "model": "CCR1009",
                "status": "online",
                "type": "router",
            },
            {
                "id": "router-2",
                "name": "Router Cabang",
                "ip": "192.168.1.2",
                "model": "hEX",
                "status": "online",
                "type": "router",
            },
        ]

        interfaces = [
            {"device": "router-1", "name": "ether1", "mac": "00:11:22:33:44:01", "status": "up",
             "rx_bytes": self._inc("rx"), "tx_bytes": self._inc("tx"), "type": "ethernet"},
            {"device": "router-1", "name": "ether2", "mac": "00:11:22:33:44:02", "status": "up",
             "rx_bytes": self._inc("rx"), "tx_bytes": self._inc("tx"), "type": "ethernet"},
            {"device": "router-1", "name": "sfp1", "mac": "00:11:22:33:44:03", "status": "up",
             "rx_bytes": self._inc("rx"), "tx_bytes": self._inc("tx"), "type": "sfp"},
            {"device": "router-2", "name": "ether1", "mac": "00:11:22:33:44:04", "status": "up",
             "rx_bytes": self._inc("rx"), "tx_bytes": self._inc("tx"), "type": "ethernet"},
        ]

        arp = [
            {"ip": "192.168.1.10", "mac": "AA:BB:CC:DD:EE:01", "interface": "ether2"},
            {"ip": "192.168.1.20", "mac": "AA:BB:CC:DD:EE:02", "interface": "ether2"},
        ]

        neighbors = [
            {"device": "router-1", "neighbor_id": "router-2", "platform": "RouterOS", "ip": "192.168.1.2", "interface": "ether1"},
            {"device": "router-2", "neighbor_id": "router-1", "platform": "RouterOS", "ip": "192.168.1.1", "interface": "ether1"},
        ]

        mikrotik = {
            "devices": routers,
            "interfaces": interfaces,
            "arp": arp,
            "neighbors": neighbors,
            "error": None,
        }

        # ---- Proxmox ----
        hosts = [
            {
                "id": "proxmox-1",
                "name": "pve-1",
                "ip": "192.168.1.10",
                "cpu": round(random.uniform(15, 45), 1),
                "ram_total": 64 * 1024**3,
                "ram_used": int(24 * 1024**3 * random.uniform(0.5, 0.9)),
                "ram_percent": round(random.uniform(30, 70), 1),
                "status": "online",
                "vms_count": 3,
                "lxc_count": 3,
            }
        ]

        bridges = [
            {
                "id": "bridge-pve-1-vmbr0",
                "name": "vmbr0",
                "host": "pve-1",
                "uplink": "eth0",
                "vlans": [10, 20, 30],
                "cidr": "192.168.1.10/24",
            }
        ]

        vms = [
            {
                "id": "qemu-101",
                "vmid": "101",
                "name": "web-01",
                "type": "qemu",
                "host": "pve-1",
                "ip": "192.168.10.10",
                "mac": "AA:BB:CC:DD:EE:10",
                "status": "running",
                "net": [{"interface": "net0", "config": "virtio=AA:BB:CC:DD:EE:10,bridge=vmbr0,tag=10"}],
            },
            {
                "id": "qemu-102",
                "vmid": "102",
                "name": "db-01",
                "type": "qemu",
                "host": "pve-1",
                "ip": "192.168.20.20",
                "mac": "AA:BB:CC:DD:EE:20",
                "status": "running",
                "net": [{"interface": "net0", "config": "virtio=AA:BB:CC:DD:EE:20,bridge=vmbr0,tag=20"}],
            },
            {
                "id": "qemu-103",
                "vmid": "103",
                "name": "backup-01",
                "type": "qemu",
                "host": "pve-1",
                "ip": "",
                "mac": "AA:BB:CC:DD:EE:30",
                "status": "stopped",
                "net": [{"interface": "net0", "config": "virtio=AA:BB:CC:DD:EE:30,bridge=vmbr0,tag=10"}],
            },
        ]

        lxc = [
            {
                "id": "lxc-201",
                "vmid": "201",
                "name": "app-01",
                "type": "lxc",
                "host": "pve-1",
                "ip": "192.168.30.10",
                "mac": "AA:BB:CC:DD:EE:40",
                "status": "running",
            },
            {
                "id": "lxc-202",
                "vmid": "202",
                "name": "mon-01",
                "type": "lxc",
                "host": "pve-1",
                "ip": "192.168.10.20",
                "mac": "AA:BB:CC:DD:EE:50",
                "status": "running",
            },
            {
                "id": "lxc-203",
                "vmid": "203",
                "name": "dev-01",
                "type": "lxc",
                "host": "pve-1",
                "ip": "192.168.20.30",
                "mac": "AA:BB:CC:DD:EE:60",
                "status": "stopped",
            },
        ]

        proxmox = {
            "hosts": hosts,
            "bridges": bridges,
            "vms": vms,
            "lxc": lxc,
            "error": None,
        }

        return {"proxmox": proxmox, "mikrotik": mikrotik}

    def _inc(self, kind: str) -> int:
        self._counter_seed[kind] += random.randint(500_000, 2_500_000)
        return self._counter_seed[kind]
