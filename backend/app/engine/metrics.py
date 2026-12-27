import logging
import time
from typing import Any

from app.models import Topology

log = logging.getLogger("netmap.engine.metrics")


class MetricsCalculator:
    """Menghitung rx_bps/tx_bps dari delta counter byte antar polling.

    Menyimpan counter terakhir di memori (prev_counters yang dikirim caller).
    """

    def __init__(self) -> None:
        self.last_counters: dict[str, dict[str, int]] = {}
        self._last_ts: float | None = None

    def calculate(self, topology: Topology, prev_counters: dict[str, dict[str, int]]) -> Topology:
        now = time.time()
        interval = 3.0
        if self._last_ts is not None:
            interval = max(now - self._last_ts, 0.5)
        self._last_ts = now

        # Index edge untuk penulihan data throughput
        edge_by_endpoints: dict[tuple[str, str], Any] = {}
        for edge in topology.edges:
            edge_by_endpoints[(edge.source, edge.target)] = edge

        new_counters: dict[str, dict[str, int]] = {}

        # Kumpulkan counter byte dari node router (interfaces)
        for node in topology.nodes:
            if node.type != "router":
                continue
            device_id = node.id
            # Ambil interface dari data? Karena GraphBuilder hanya simpan count,
            # kita reconstruct counter dari node.data jika tersedia, atau gunakan dummy.
            # Untuk real collector, counter disimpan di node.data.interfaces.
            interfaces = node.data.get("interfaces") or []
            for iface in interfaces:
                name = iface.get("name", "")
                rx = int(iface.get("rx_bytes", 0) or 0)
                tx = int(iface.get("tx_bytes", 0) or 0)
                key = f"{device_id}:{name}"
                new_counters[key] = {"rx": rx, "tx": tx}
                prev = prev_counters.get(key, {"rx": rx, "tx": tx})
                dt = interval
                rx_bps = (rx - prev["rx"]) / dt if dt > 0 else 0
                tx_bps = (tx - prev["tx"]) / dt if dt > 0 else 0
                rx_mbps = max(rx_bps, 0) / 1_000_000
                tx_mbps = max(tx_bps, 0) / 1_000_000
                # Tulis ke edge yang terhubung ke router ini (jika ada)
                for (s, t), edge in edge_by_endpoints.items():
                    if s == device_id or t == device_id:
                        edge.data.update(
                            {
                                "rx_mbps": round(rx_mbps, 2),
                                "tx_mbps": round(tx_mbps, 2),
                                "interface": name,
                                "updated_at": topology.updated_at,
                            }
                        )
                        break

        # Deteksi status link dari node.data.status (up/down/degraded)
        for edge in topology.edges:
            util = edge.data.get("rx_mbps", 0) + edge.data.get("tx_mbps", 0)
            status = edge.data.get("link_status", "up")
            if util > 750:  # >750 Mbps contoh ambang degraded (disesuaikan)
                status = "degraded"
            edge.data["link_status"] = status
            edge.data["utilization_percent"] = round(min(util / 1000 * 100, 100), 1)

        self.last_counters = new_counters
        return topology
