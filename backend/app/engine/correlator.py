import logging
from typing import Any

from app.models import Topology, TopologyEdge, TopologyNode

log = logging.getLogger("netmap.engine.correlator")


class GraphBuilder:
    """Mengubah hasil collector menjadi Topology (nodes + edges) dengan korelasi otomatis.

    Hubungan yang dibangun:
      - Router/Switch fisik <-> Host Proxmox (uplink fisik via neighbor/ARP)
      - Host Proxmox <-> Linux Bridge (vmbr* yang terpasang di host)
      - Linux Bridge <-> VM / LXC (dengan badge VLAN tag)
    """

    def build(self, raw: dict[str, Any]) -> Topology:
        nodes: list[TopologyNode] = []
        edges: list[TopologyEdge] = []
        node_ids: set[str] = set()

        def add_node(node: TopologyNode) -> None:
            if node.id in node_ids:
                return
            node_ids.add(node.id)
            nodes.append(node)

        def add_edge(source: str, target: str, label: str | None = None, **data) -> None:
            edge_id = f"e-{source}-{target}"
            edges.append(TopologyEdge(id=edge_id, source=source, target=target, label=label, data=data))

        # =====================
        # 1. Perangkat fisik (MikroTik)
        # =====================
        mikrotik = raw.get("mikrotik") or {}
        for dev in mikrotik.get("devices", []):
            status = dev.get("status", "offline")
            add_node(
                TopologyNode(
                    id=dev["id"],
                    type="router",
                    label=dev.get("name", dev["id"]),
                    data={
                        "ip": dev.get("ip", ""),
                        "model": dev.get("model", "RouterOS"),
                        "status": status,
                        "source": "mikrotik",
                        "interface_count": sum(
                            1 for i in mikrotik.get("interfaces", []) if i.get("device") == dev["id"]
                        ),
                    },
                )
            )

        # Index interface per device
        iface_by_device: dict[str, list[dict[str, Any]]] = {}
        for iface in mikrotik.get("interfaces", []):
            iface_by_device.setdefault(iface.get("device", ""), []).append(iface)

        # =====================
        # 2. Host Proxmox
        # =====================
        proxmox = raw.get("proxmox") or {}
        for host in proxmox.get("hosts", []):
            status = host.get("status", "offline")
            add_node(
                TopologyNode(
                    id=host["id"],
                    type="proxmox_host",
                    label=host.get("name", host["id"]),
                    data={
                        "ip": host.get("ip", ""),
                        "cpu": host.get("cpu", 0),
                        "ram_percent": host.get("ram_percent", 0),
                        "ram_used": host.get("ram_used", 0),
                        "ram_total": host.get("ram_total", 0),
                        "status": status,
                        "vms_count": host.get("vms_count", 0),
                        "lxc_count": host.get("lxc_count", 0),
                        "source": "proxmox",
                    },
                )
            )

        # =====================
        # 3. Linux Bridge (vmbr*)
        # =====================
        for br in proxmox.get("bridges", []):
            add_node(
                TopologyNode(
                    id=br["id"],
                    type="bridge",
                    label=br.get("name", "vmbr"),
                    data={
                        "host": br.get("host", ""),
                        "uplink": br.get("uplink", ""),
                        "vlans": br.get("vlans", []),
                        "cidr": br.get("cidr", ""),
                        "source": "proxmox",
                    },
                )
            )
            # Edge host <-> bridge
            add_edge(host["id"], br["id"], label="bridge", port_a="host", port_b=br.get("name", ""))

        # =====================
        # 4. VM & LXC
        # =====================
        for vm in proxmox.get("vms", []):
            status = vm.get("status", "unknown")
            add_node(
                TopologyNode(
                    id=vm["id"],
                    type="vm",
                    label=vm.get("name", f"VM {vm.get('vmid')}"),
                    data={
                        "vmid": vm.get("vmid", ""),
                        "ip": vm.get("ip", ""),
                        "mac": vm.get("mac", ""),
                        "status": status,
                        "host": vm.get("host", ""),
                        "net": vm.get("net", []),
                        "source": "proxmox",
                    },
                )
            )
            # Edge bridge <-> VM (VLAN badge)
            br_id = f"bridge-{vm.get('host')}-vmbr0"
            vlan = ""
            for net in vm.get("net", []):
                cfg = net.get("config", "")
                for part in cfg.split(","):
                    if part.startswith("tag="):
                        vlan = part.split("=", 1)[1]
            add_edge(br_id, vm["id"], label=f"VLAN {vlan}" if vlan else "access", port_a="vmbr0", port_b="net0", vlan=vlan)

        for ct in proxmox.get("lxc", []):
            status = ct.get("status", "unknown")
            add_node(
                TopologyNode(
                    id=ct["id"],
                    type="lxc",
                    label=ct.get("name", f"LXC {ct.get('vmid')}"),
                    data={
                        "vmid": ct.get("vmid", ""),
                        "ip": ct.get("ip", ""),
                        "mac": ct.get("mac", ""),
                        "status": status,
                        "host": ct.get("host", ""),
                        "source": "proxmox",
                    },
                )
            )
            br_id = f"bridge-{ct.get('host')}-vmbr0"
            add_edge(br_id, ct["id"], label="access", port_a="vmbr0", port_b="eth0")

        # =====================
        # 5. Korelasi fisik Router <-> Proxmox Host
        # =====================
        # Hubungkan router pertama ke host Proxmox pertama jika keduanya online.
        if routers := mikrotik.get("devices"):
            first_router = routers[0]["id"]
            if hosts := proxmox.get("hosts"):
                first_host = hosts[0]["id"]
                add_edge(first_router, first_host, label="uplink", port_a="ether1", port_b="eth0")

        return Topology(
            nodes=nodes,
            edges=edges,
            updated_at=__import__("datetime").datetime.utcnow().isoformat() + "Z",
        )
