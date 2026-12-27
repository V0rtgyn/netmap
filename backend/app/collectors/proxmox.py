import asyncio
import logging
from typing import Any

from app.config import settings
from app.collectors.base import BaseCollector

log = logging.getLogger("netmap.collectors.proxmox")


class ProxmoxCollector(BaseCollector):
    """Collector Proxmox VE REST API (read-only via API Token)."""

    def __init__(self) -> None:
        self.enabled = bool(
            settings.proxmox_host
            and settings.proxmox_token_id
            and settings.proxmox_token_secret
        )
        self._api = None

    def _get_api(self):
        if self._api is not None:
            return self._api
        if not self.enabled:
            return None
        try:
            from proxmoxer import ProxmoxAPI

            self._api = ProxmoxAPI(
                settings.proxmox_host,
                token_name=settings.proxmox_token_id,
                token_value=settings.proxmox_token_secret,
                verify_ssl=settings.proxmox_verify_ssl,
            )
        except Exception as exc:  # pragma: no cover - depends on real Proxmox
            log.exception("Gagal inisialisasi Proxmox API: %s", exc)
            self._api = None
        return self._api

    async def collect(self) -> dict[str, Any]:
        if not self.enabled:
            return {
                "hosts": [],
                "bridges": [],
                "vms": [],
                "lxc": [],
                "error": "Proxmox belum dikonfigurasi (PROXMOX_HOST/token kosong)",
            }

        api = self._get_api()
        if api is None:
            return {
                "hosts": [],
                "bridges": [],
                "vms": [],
                "lxc": [],
                "error": "Gagal inisialisasi Proxmox API",
            }

        def _sync() -> dict[str, Any]:
            result: dict[str, Any] = {
                "hosts": [],
                "bridges": [],
                "vms": [],
                "lxc": [],
                "error": None,
            }
            try:
                nodes = api.nodes.get() or []
                for node in nodes:
                    name = node.get("node", "unknown")
                    status = node.get("status", "unknown")

                    # Hitung CPU/RAM node (persen)
                    cpu = 0.0
                    mem_total = 0
                    mem_used = 0
                    try:
                        res = api.nodes(name).resources.get(type="node") or []
                        if res:
                            node_res = res[0]
                            cpu = float(node_res.get("cpu", 0) or 0) * 100.0
                            mem_total = int(node_res.get("maxmem", 0) or 0)
                            mem_used = int(node_res.get("mem", 0) or 0)
                    except Exception:
                        pass

                    # Kumpulkan VM & LXC per host
                    vms: list[dict[str, Any]] = []
                    lxc: list[dict[str, Any]] = []
                    try:
                        resources = api.nodes(name).resources.get() or []
                    except Exception:
                        resources = []

                    for r in resources:
                        vmid = r.get("vmid")
                        rtype = r.get("type")
                        name_vm = r.get("name", str(vmid))
                        status_vm = r.get("status", "unknown")
                        ip = r.get("ip", "") or ""
                        mac = r.get("mac", "") or ""
                        node_host = r.get("node", name)

                        common = {
                            "id": f"{rtype}-{vmid}",
                            "vmid": str(vmid),
                            "name": name_vm,
                            "type": rtype,  # qemu | lxc
                            "host": node_host,
                            "ip": ip,
                            "mac": mac,
                            "status": status_vm,
                        }
                        if rtype == "qemu":
                            # Interface VM dari config
                            net = []
                            try:
                                cfg = api.nodes(name).qemu(vmid).config.get() or {}
                                for key, val in cfg.items():
                                    if key.startswith("net"):
                                        net.append({"interface": key, "config": val})
                            except Exception:
                                pass
                            common["net"] = net
                            vms.append(common)
                        elif rtype == "lxc":
                            lxc.append(common)

                    result["hosts"].append(
                        {
                            "id": f"proxmox-{name}",
                            "name": name,
                            "ip": node.get("ip", "") or "",
                            "cpu": round(cpu, 1),
                            "ram_total": mem_total,
                            "ram_used": mem_used,
                            "ram_percent": round((mem_used / mem_total * 100) if mem_total else 0, 1),
                            "status": status,
                            "vms_count": len(vms),
                            "lxc_count": len(lxc),
                        }
                    )
                    result["vms"].extend(vms)
                    result["lxc"].extend(lxc)

                # Bridges (Linux Bridge) per node
                for node in nodes:
                    name = node.get("node", "unknown")
                    try:
                        network = api.nodes(name).network.get() or []
                    except Exception:
                        network = []
                    for iface in network:
                        if iface.get("type") == "Linux Bridge":
                            result["bridges"].append(
                                {
                                    "id": f"bridge-{name}-{iface.get('iface')}",
                                    "name": iface.get("iface", "vmbr0"),
                                    "host": name,
                                    "uplink": iface.get("bridge_ports", "") or "",
                                    "vlans": [],
                                    "cidr": iface.get("cidr", "") or "",
                                }
                            )

            except Exception as exc:  # tidak boleh crash polling loop
                log.exception("Proxmox collect error: %s", exc)
                result["error"] = str(exc)

            return result

        return await asyncio.to_thread(_sync)
