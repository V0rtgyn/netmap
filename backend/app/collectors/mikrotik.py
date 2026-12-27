import logging
from pathlib import Path
from typing import Any

import httpx
import yaml

from app.config import settings
from app.collectors.base import BaseCollector

log = logging.getLogger("netmap.collectors.mikrotik")


class MikroTikCollector(BaseCollector):
    """Collector MikroTik RouterOS v7 via REST API (read-only).

    Endpoint REST RouterOS v7: /rest/interface, /rest/ip/arp, /rest/ip/neighbor,
    /rest/interface/bridge/host. Autentikasi dengan API Token (Authorization: Bearer).
    """

    def __init__(self) -> None:
        self.devices: list[dict[str, Any]] = []
        self._load_devices()

    def _load_devices(self) -> None:
        path = Path(settings.devices_yaml_path)
        if not path.exists():
            log.warning("devices.yaml tidak ditemukan di %s", path)
            return
        try:
            with path.open("r", encoding="utf-8") as fh:
                data = yaml.safe_load(fh) or {}
            self.devices = data.get("mikrotik", []) or []
        except Exception as exc:  # pragma: no cover
            log.exception("Gagal membaca devices.yaml: %s", exc)
            self.devices = []

    async def _fetch(self, client: httpx.AsyncClient, device: dict[str, Any], path: str) -> list[dict[str, Any]]:
        host = device["host"]
        port = int(device.get("port", 80))
        scheme = "https" if device.get("verify_ssl", False) else "http"
        base = f"{scheme}://{host}:{port}"
        url = f"{base}/rest/{path.strip('/')}"

        headers: dict[str, str] = {}
        api_token = device.get("api_token")
        username = device.get("username")
        password = device.get("password")
        if api_token:
            headers["Authorization"] = api_token if api_token.startswith("Bearer ") else f"Bearer {api_token}"
        elif username:
            # RouterOS REST mendukung Basic auth
            import base64

            token = base64.b64encode(f"{username}:{password or ''}".encode()).decode()
            headers["Authorization"] = f"Basic {token}"

        try:
            verify = bool(device.get("verify_ssl", False))
            resp = await client.get(url, headers=headers, timeout=5.0, verify=verify)
            if resp.status_code != 200:
                return []
            data = resp.json() or []
            return data if isinstance(data, list) else [data]
        except Exception as exc:
            log.warning("MikroTik %s (%s) error: %s", device.get("id", host), path, exc)
            return []

    async def collect(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "devices": [],
            "interfaces": [],
            "arp": [],
            "neighbors": [],
            "error": None,
        }

        if not self.devices:
            result["error"] = "Tidak ada perangkat MikroTik di devices.yaml"
            return result

        limits = httpx.Limits(max_keepalive_connections=10, max_connections=20)
        async with httpx.AsyncClient(limits=limits) as client:
            for device in self.devices:
                did = device.get("id", device.get("host", "unknown"))
                name = device.get("name", did)
                host = device.get("host", "")

                # Cek status perangkat (ambil /rest/system/identity atau interface)
                device_status = "offline"
                model = "RouterOS"
                try:
                    ident = await self._fetch(client, device, "/rest/system/identity")
                    if ident:
                        device_status = "online"
                        model = ident[0].get("name", model)
                except Exception:
                    pass

                result["devices"].append(
                    {
                        "id": did,
                        "name": name,
                        "ip": host,
                        "model": model,
                        "status": device_status,
                        "type": "router",
                    }
                )

                if device_status != "online":
                    continue

                interfaces = await self._fetch(client, device, "/rest/interface")
                for iface in interfaces:
                    name_if = iface.get("name", "")
                    if not name_if:
                        continue
                    running = iface.get("running") is True
                    disabled = iface.get("disabled") is True
                    status = "disabled" if disabled else ("up" if running else "down")
                    result["interfaces"].append(
                        {
                            "device": did,
                            "name": name_if,
                            "mac": iface.get("mac-address", "") or "",
                            "status": status,
                            "rx_bytes": int(iface.get("rx-byte", 0) or 0),
                            "tx_bytes": int(iface.get("tx-byte", 0) or 0),
                            "type": iface.get("type", ""),
                        }
                    )

                arp = await self._fetch(client, device, "/rest/ip/arp")
                for entry in arp:
                    result["arp"].append(
                        {
                            "ip": entry.get("address", "") or "",
                            "mac": entry.get("mac-address", "") or "",
                            "interface": entry.get("interface", "") or "",
                        }
                    )

                # Neighbor discovery (LLDP/MNDP)
                neighbors = await self._fetch(client, device, "/rest/ip/neighbor")
                for entry in neighbors:
                    result["neighbors"].append(
                        {
                            "device": did,
                            "neighbor_id": entry.get("identity", "") or entry.get("mac-address", "") or "",
                            "platform": entry.get("platform", "") or "",
                            "ip": entry.get("ip-address", "") or "",
                            "interface": entry.get("interface", "") or "",
                        }
                    )

        return result
