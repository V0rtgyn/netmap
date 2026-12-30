"""REST API routes untuk netmap-realtime.

Endpoint yang tersedia:
  GET    /api/health              - Cek status backend dan koneksi Redis.
  GET    /api/topology            - Ambil TopologySnapshot terakhir dari Redis,
                                     dengan koordinat layout yang disimpan user.
  POST   /api/layout              - Simpan koordinat {node_id: {x, y}} ke Redis hash.
  POST   /api/layout/reset        - Hapus netmap:layout dari Redis.
  POST   /api/discovery/refresh   - Pemicu siklus polling segera.
  POST   /api/alerts/test         - Kirim alert tes via Telegram / Webhook.
  GET    /api/alerts/mute         - Cek status mute alert.
  POST   /api/alerts/mute         - Toggle mute alert (body: { "mute": bool }).
"""

import json
import logging
from typing import Any

from fastapi import APIRouter, Body

from app.config import settings
from app.engine.alerter import Alerter
from app.engine.endpoint_agent import (
    add_cve,
    add_endpoint,
    get_cves,
    get_endpoints,
    remove_cve,
    remove_endpoint,
    seed_mock_endpoints,
    update_heartbeat,
)
from app.engine.ipam import (
    add_address,
    add_subnet,
    get_addresses,
    get_collisions,
    get_exhausted_subnets,
    get_subnets,
    remove_address,
    remove_subnet,
    seed_mock_ipam,
)
from app.engine.config_backup import (
    add_backup,
    get_backups,
    remove_backup,
    restore_backup,
    seed_mock_backups,
)
from app.engine.dns_manager import (
    add_record,
    add_zone,
    get_records,
    get_zones,
    remove_record,
    remove_zone,
    seed_mock_dns,
)
from app.engine.website_monitor import (
    add_website,
    get_check_history,
    get_websites,
    remove_website,
    seed_mock_websites,
)
from app.redis_client import (
    delete_key,
    get_json,
    get_redis,
    hgetall,
    hset,
    LAYOUT_KEY,
    TOPOLOGY_KEY,
)

log = logging.getLogger("netmap.api.routes")
router = APIRouter()


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------


@router.get("/health")
def health() -> dict[str, Any]:
    """Cek status backend dan koneksi Redis."""
    redis_ok = False
    try:
        r = get_redis()
        redis_ok = bool(r.ping())
    except Exception as exc:  # Redis tidak tersedia
        log.warning("Redis tidak tersedia: %s", exc)
        redis_ok = False

    return {
        "status": "ok",
        "mock_mode": settings.mock_mode,
        "redis": redis_ok,
        "poll_interval": settings.poll_interval,
    }


# ---------------------------------------------------------------------------
# Topology
# ---------------------------------------------------------------------------


@router.get("/topology", response_model=dict[str, Any])
def get_topology() -> dict[str, Any]:
    """Kembalikan snapshot topologi terakhir dari Redis.

    Koordinat (x, y) setiap node ditimpa dengan nilai yang disimpan user
    di Redis hash ``netmap:layout``, jika tersedia.
    """
    data = get_json(TOPOLOGY_KEY)
    if not data:
        return {"nodes": [], "edges": [], "updated_at": None}

    # Muat layout tersimpan dari Redis hash
    layout = hgetall(LAYOUT_KEY) or {}

    # Terapkan koordinat ke setiap node
    nodes = data.get("nodes", [])
    for node in nodes:
        node_id = node.get("id")
        if node_id and node_id in layout:
            pos = layout[node_id]
            if not isinstance(node.get("position"), dict):
                node["position"] = {}
            node["position"]["x"] = float(pos.get("x", 0.0))
            node["position"]["y"] = float(pos.get("y", 0.0))

    return data


# ---------------------------------------------------------------------------
# Layout (koordinat node yang disimpan user)
# ---------------------------------------------------------------------------


class LayoutItem(dict):
    """Posisi simpanan node: {node_id: {x, y}}."""


@router.post("/layout")
def save_layout(
    layouts: dict[str, dict[str, float]] = Body(
        ...,
        example={"router-1": {"x": 100.0, "y": 200.0}},
    ),
) -> dict[str, str]:
    """Simpan koordinat (x, y) node yang diatur user ke Redis hash ``netmap:layout``.

    Body berupa dictionary: ``{ "node_id": { "x": float, "y": float }, ... }``
    """
    mapping: dict[str, Any] = {}
    for node_id, pos in layouts.items():
        mapping[node_id] = {
            "x": float(pos.get("x", 0.0)),
            "y": float(pos.get("y", 0.0)),
        }
    hset(LAYOUT_KEY, mapping)
    return {"status": "ok"}


@router.post("/layout/reset")
def reset_layout() -> dict[str, str]:
    """Hapus seluruh koordinat tersimpan dari Redis hash ``netmap:layout``."""
    delete_key(LAYOUT_KEY)
    return {"status": "reset"}


# ---------------------------------------------------------------------------
# Discovery / refresh
# ---------------------------------------------------------------------------


@router.post("/discovery/refresh")
def discovery_refresh() -> dict[str, str]:
    """Memicu siklus polling segera di luar jadwal interval.

    Mengirim sinyal ke background poll_loop melalui ``refresh_event`` agar
    segera mengumpulkan data, membangun topologi, dan broadcast ke WebSocket.
    """
    # Import lambat untuk menghindari circular import (main mengimpor routes)
    from app.main import refresh_event  # noqa: WPS433

    refresh_event.set()
    return {"status": "refresh triggered"}


# ---------------------------------------------------------------------------
# Alert
# ---------------------------------------------------------------------------


@router.post("/alerts/test")
def test_alert() -> dict[str, str]:
    """Kirim alert tes untuk memverifikasi konfigurasi Telegram / Webhook."""
    alerter = Alerter()
    import asyncio

    incident = {
        "event": "alert_test",
        "severity": "info",
        "device": "netmap-backend",
        "message": "Ini adalah alert tes dari NetMap Realtime. Konfigurasi notifikasi berfungsi.",
        "timestamp": __import__("time").time(),
        "entity_id": "alert:test",
    }
    try:
        asyncio.run(alerter.send([incident]))
    except Exception as exc:  # pragma: no cover - tergantung jaringan
        log.exception("Gagal kirim alert tes: %s", exc)
        return {"status": "error", "message": str(exc)}
    return {"status": "ok", "message": "Alert tes terkirim"}


@router.get("/alerts/mute")
def get_mute() -> dict[str, Any]:
    """Cek status mute alert."""
    alerter = Alerter()
    return {"muted": alerter.is_muted()}


@router.post("/alerts/mute")
def set_mute(
    body: dict[str, Any] = Body(
        ...,
        example={"mute": True},
    ),
) -> dict[str, Any]:
    """Toggle mute alert.

    Body: ``{ "mute": true }`` untuk demam, ``{ "mute": false }`` untuk aktifkan kembali.
    Status disimpan di Redis.
    """
    mute = bool(body.get("mute", False))
    alerter = Alerter()
    alerter.set_mute(mute)
    return {"status": "ok", "muted": mute}


# ---------------------------------------------------------------------------
# Website Monitoring
# ---------------------------------------------------------------------------


@router.get("/websites", response_model=dict[str, Any])
def list_websites() -> dict[str, Any]:
    """Daftar website yang dipantau dengan status uptime terkini."""
    seed_mock_websites()
    websites = get_websites()
    return {
        "count": len(websites),
        "websites": websites,
    }


@router.post("/websites", response_model=dict[str, Any])
def create_website(
    body: dict[str, Any] = Body(
        ...,
        example={
            "url": "https://netmap.alineanetwork.id",
            "name": "NetMap Dashboard",
            "check_interval_sec": 60,
        },
    ),
) -> dict[str, Any]:
    """Tambah website baru ke daftar pemantauan."""
    url = body.get("url", "").strip()
    if not url:
        return {"status": "error", "message": "url wajib diisi"}
    if not (url.startswith("http://") or url.startswith("https://")):
        return {"status": "error", "message": "url harus diawali http:// atau https://"}
    name = body.get("name") or url
    check_interval_sec = int(body.get("check_interval_sec", 60) or 60)
    website = add_website(url=url, name=name, check_interval_sec=check_interval_sec)
    return {"status": "ok", "website": website}


@router.delete("/websites/{website_id}", response_model=dict[str, Any])
def delete_website(website_id: str) -> dict[str, Any]:
    """Hapus website dari daftar pemantauan berdasarkan ID."""
    removed = remove_website(website_id)
    if not removed:
        return {"status": "not_found", "message": "Website tidak ditemukan"}
    return {"status": "ok", "message": "Website dihapus"}


@router.get("/websites/{website_id}/checks", response_model=dict[str, Any])
def list_website_checks(website_id: str, limit: int = 50) -> dict[str, Any]:
    """Riwayat pengecekan untuk website tertentu, terbaru di awal."""
    checks = get_check_history(website_id, limit=limit)
    return {"website_id": website_id, "count": len(checks), "checks": checks}


# ---------------------------------------------------------------------------
# BGP NetMon
# ---------------------------------------------------------------------------


@router.get("/bgp/sessions", response_model=dict[str, Any])
def list_bgp_sessions() -> dict[str, Any]:
    """Daftar sesi BGP yang dipantau dengan status terkini."""
    seed_mock_bgp_sessions()
    sessions = _load_bgp_sessions()
    return {"count": len(sessions), "sessions": sessions}


@router.post("/bgp/sessions", response_model=dict[str, Any])
def create_bgp_session(
    body: dict[str, Any] = Body(
        ...,
        example={
            "name": "Uplink Transit",
            "peer_ip": "203.0.113.1",
            "local_ip": "203.0.113.2",
            "local_asn": 65001,
            "peer_asn": 65002,
        },
    ),
) -> dict[str, Any]:
    """Tambah sesi BGP baru ke daftar pemantauan."""
    session = _add_bgp_session(body)
    return {"status": "ok", "session": session}


@router.delete("/bgp/sessions/{session_id}", response_model=dict[str, Any])
def delete_bgp_session(session_id: str) -> dict[str, Any]:
    """Hapus sesi BGP dari daftar pemantauan berdasarkan ID."""
    removed = _remove_bgp_session(session_id)
    if not removed:
        return {"status": "not_found", "message": "Sesi BGP tidak ditemukan"}
    return {"status": "ok", "message": "Sesi BGP dihapus"}


# ---------------------------------------------------------------------------
# BGP NetMon internal helpers (mock + Redis/memory storage)
# ---------------------------------------------------------------------------

import random as _random  # noqa: E402
import uuid as _uuid  # noqa: E402
import time as _time  # noqa: E402
import json as _json  # noqa: E402

_BGP_SESSIONS_KEY = "netmap:bgp_sessions"
_BGP_STORE: dict[str, dict[str, Any]] = {}

_MOCK_BGP_SESSIONS = [
    {
        "name": "Uplink Transit",
        "peer_ip": "203.0.113.1",
        "local_ip": "203.0.113.2",
        "local_asn": 65001,
        "peer_asn": 65002,
    },
    {
        "name": "Peer IXP",
        "peer_ip": "203.0.113.10",
        "local_ip": "203.0.113.11",
        "local_asn": 65001,
        "peer_asn": 13335,
    },
    {
        "name": "Downlink Customer",
        "peer_ip": "198.51.100.1",
        "local_ip": "198.51.100.2",
        "local_asn": 65001,
        "peer_asn": 65010,
    },
]

_VALID_BGP_STATES = {"Established", "Idle", "Active", "Connect", "OpenSent", "OpenConfirm"}


def _bgp_now() -> float:
    return _time.time()


def _bgp_new_id() -> str:
    return f"bgp-{_uuid.uuid4().hex[:12]}"


def _bgp_serialize(obj: Any) -> str:
    return _json.dumps(obj, default=str)


def _bgp_deserialize(raw: str) -> Any | None:
    try:
        return _json.loads(raw)
    except (_json.JSONDecodeError, TypeError):
        return None


def _bgp_use_redis() -> bool:
    try:
        r = get_redis()
        r.ping()
        return True
    except Exception:
        return False


def _check_bgp_state_mock() -> str:
    roll = _random.random()
    if roll < 0.90:
        return "Established"
    if roll < 0.95:
        return "Idle"
    return "Active"


def seed_mock_bgp_sessions() -> None:
    existing = _load_bgp_sessions()
    if len(existing) > 0:
        return

    sessions: list[dict[str, Any]] = []
    for ms in _MOCK_BGP_SESSIONS:
        sessions.append(
            {
                "id": _bgp_new_id(),
                "name": ms["name"],
                "peer_ip": ms["peer_ip"],
                "local_ip": ms["local_ip"],
                "local_asn": ms["local_asn"],
                "peer_asn": ms["peer_asn"],
                "state": _check_bgp_state_mock(),
                "uptime_sec": _random.randint(3600, 86400 * 7),
                "received_routes": _random.randint(100, 50000),
                "advertised_routes": _random.randint(10, 5000),
                "prefix_received": _random.randint(100, 50000),
                "prefix_advertised": _random.randint(10, 5000),
                "flap_count": _random.randint(0, 5),
                "last_event": _bgp_now() - _random.randint(60, 3600),
                "created_at": _bgp_now(),
            }
        )
    _save_bgp_sessions(sessions)
    log.info("Seeding %d sesi BGP mock ke simpanan", len(sessions))


def _load_bgp_sessions() -> list[dict[str, Any]]:
    if _bgp_use_redis():
        try:
            r = get_redis()
            raw = r.hgetall(_BGP_SESSIONS_KEY)
            sessions = [_bgp_deserialize(v) for v in raw.values() if _bgp_deserialize(v)]
            if settings.mock_mode:
                for s in sessions:
                    s["state"] = _check_bgp_state_mock()
                    s["last_event"] = _bgp_now() - _random.randint(60, 3600)
            return sessions
        except Exception:
            log.exception("Gagal memuat sesi BGP dari Redis, fallback ke memori")
            return list(_BGP_STORE.values())
    return list(_BGP_STORE.values())


def _save_bgp_sessions(sessions: list[dict[str, Any]]) -> None:
    if _bgp_use_redis():
        try:
            r = get_redis()
            pipe = r.pipeline()
            pipe.delete(_BGP_SESSIONS_KEY)
            for s in sessions:
                pipe.hset(_BGP_SESSIONS_KEY, s["id"], _bgp_serialize(s))
            pipe.execute()
        except Exception:
            log.exception("Gagal menyimpan sesi BGP ke Redis, fallback ke memori")
            _BGP_STORE.clear()
            for s in sessions:
                _BGP_STORE[s["id"]] = s
    else:
        _BGP_STORE.clear()
        for s in sessions:
            _BGP_STORE[s["id"]] = s


def _add_bgp_session(body: dict[str, Any]) -> dict[str, Any]:
    name = str(body.get("name", "")).strip() or str(body.get("peer_ip", ""))
    peer_ip = str(body.get("peer_ip", "")).strip()
    local_ip = str(body.get("local_ip", "")).strip()
    local_asn = int(body.get("local_asn", 65001) or 65001)
    peer_asn = int(body.get("peer_asn", 65002) or 65002)

    session = {
        "id": _bgp_new_id(),
        "name": name,
        "peer_ip": peer_ip,
        "local_ip": local_ip,
        "local_asn": local_asn,
        "peer_asn": peer_asn,
        "state": _check_bgp_state_mock() if settings.mock_mode else "Idle",
        "uptime_sec": 0,
        "received_routes": 0,
        "advertised_routes": 0,
        "prefix_received": 0,
        "prefix_advertised": 0,
        "flap_count": 0,
        "last_event": _bgp_now(),
        "created_at": _bgp_now(),
    }
    sessions = _load_bgp_sessions()
    sessions.append(session)
    _save_bgp_sessions(sessions)
    return session


def _remove_bgp_session(session_id: str) -> bool:
    sessions = _load_bgp_sessions()
    remaining = [s for s in sessions if s["id"] != session_id]
    if len(remaining) == len(sessions):
        return False
    _save_bgp_sessions(remaining)
    return True


# ---------------------------------------------------------------------------
# Endpoint Agent + CVE Audit
# ---------------------------------------------------------------------------


@router.get("/endpoints", response_model=dict[str, Any])
def list_endpoints() -> dict[str, Any]:
    """Daftar endpoint agent dengan status online/offline dan hitungan CVE."""
    seed_mock_endpoints()
    endpoints = get_endpoints()
    online = sum(1 for e in endpoints if e["status"] == "online")
    offline = sum(1 for e in endpoints if e["status"] == "offline")
    total_cves = sum(e.get("cve_count", 0) for e in endpoints)
    critical_cves = sum(e.get("critical_cve_count", 0) for e in endpoints)
    return {
        "count": len(endpoints),
        "online": online,
        "offline": offline,
        "total_cves": total_cves,
        "critical_cves": critical_cves,
        "endpoints": endpoints,
    }


@router.post("/endpoints", response_model=dict[str, Any])
def create_endpoint(
    body: dict[str, Any] = Body(
        ...,
        example={
            "hostname": "web-01",
            "os": "linux",
            "os_version": "Ubuntu 22.04 LTS",
            "ip": "192.168.10.10",
            "agent_version": "1.0.0",
        },
    ),
) -> dict[str, Any]:
    """Daftarkan endpoint agent baru."""
    hostname = str(body.get("hostname", "")).strip()
    if not hostname:
        return {"status": "error", "message": "hostname wajib diisi"}
    os = str(body.get("os", "linux")).strip()
    os_version = str(body.get("os_version", "")).strip()
    ip = str(body.get("ip", "")).strip()
    agent_version = str(body.get("agent_version", "1.0.0")).strip()
    endpoint = add_endpoint(
        hostname=hostname,
        os=os,
        os_version=os_version,
        ip=ip,
        agent_version=agent_version,
    )
    return {"status": "ok", "endpoint": endpoint}


@router.post("/endpoints/{endpoint_id}/heartbeat", response_model=dict[str, Any])
def endpoint_heartbeat(endpoint_id: str) -> dict[str, Any]:
    """Perbarui last_heartbeat endpoint (dipanggil agent secara berkala)."""
    endpoint = update_heartbeat(endpoint_id)
    if not endpoint:
        return {"status": "not_found", "message": "Endpoint tidak ditemukan"}
    return {"status": "ok", "endpoint": endpoint}


@router.delete("/endpoints/{endpoint_id}", response_model=dict[str, Any])
def delete_endpoint(endpoint_id: str) -> dict[str, Any]:
    """Hapus endpoint beserta semua CVE terkait."""
    removed = remove_endpoint(endpoint_id)
    if not removed:
        return {"status": "not_found", "message": "Endpoint tidak ditemukan"}
    return {"status": "ok", "message": "Endpoint dihapus"}


@router.get("/endpoints/{endpoint_id}/cves", response_model=dict[str, Any])
def list_endpoint_cves(endpoint_id: str) -> dict[str, Any]:
    """Daftar CVE untuk endpoint tertentu."""
    if not _get_endpoint_from_store(endpoint_id):
        return {"status": "not_found", "message": "Endpoint tidak ditemukan", "cves": []}
    cves = get_cves(endpoint_id)
    return {"endpoint_id": endpoint_id, "count": len(cves), "cves": cves}


@router.post("/endpoints/{endpoint_id}/cves", response_model=dict[str, Any])
def create_endpoint_cve(
    endpoint_id: str,
    body: dict[str, Any] = Body(
        ...,
        example={
            "cve_id": "CVE-2024-5535",
            "severity": "critical",
            "title": "OpenSSL padding oracle",
            "description": "...",
            "cvss_score": 9.1,
            "source": "nvd",
        },
    ),
) -> dict[str, Any]:
    """Tambah CVE baru ke endpoint."""
    cve_id = str(body.get("cve_id", "")).strip()
    if not cve_id:
        return {"status": "error", "message": "cve_id wajib diisi"}
    severity = str(body.get("severity", "medium")).strip()
    title = str(body.get("title", "")).strip()
    description = str(body.get("description", "")).strip()
    cvss_score = float(body.get("cvss_score", 0.0) or 0.0)
    source = str(body.get("source", "manual")).strip()
    cve = add_cve(endpoint_id, cve_id, severity, title, description, cvss_score, source)
    if not cve:
        return {"status": "not_found", "message": "Endpoint tidak ditemukan"}
    return {"status": "ok", "cve": cve}


@router.delete("/endpoints/{endpoint_id}/cves/{cve_id}", response_model=dict[str, Any])
def delete_endpoint_cve(endpoint_id: str, cve_id: str) -> dict[str, Any]:
    """Hapus CVE dari endpoint berdasarkan ID CVE."""
    removed = remove_cve(endpoint_id, cve_id)
    if not removed:
        return {"status": "not_found", "message": "CVE tidak ditemukan"}
    return {"status": "ok", "message": "CVE dihapus"}


def _get_endpoint_from_store(endpoint_id: str) -> dict[str, Any] | None:
    """Cari endpoint di simpanan tanpa memanggil seed_mock_endpoints."""
    for ep in _load_endpoints():
        if ep["id"] == endpoint_id:
            return ep
    return None


# ---------------------------------------------------------------------------
# IPAM (Address Space Control)
# ---------------------------------------------------------------------------


@router.get("/ipam/subnets", response_model=dict[str, Any])
def list_subnets() -> dict[str, Any]:
    """Daftar subnet dengan informasi penggunaan dan status kehabisan ruang."""
    seed_mock_ipam()
    subnets = get_subnets()
    exhausted = sum(1 for s in subnets if s.get("exhausted"))
    return {
        "count": len(subnets),
        "exhausted": exhausted,
        "subnets": subnets,
    }


@router.post("/ipam/subnets", response_model=dict[str, Any])
def create_subnet(
    body: dict[str, Any] = Body(
        ...,
        example={
            "cidr": "192.168.1.0/24",
            "name": "Router Core LAN",
            "description": "Jaringan LAN router pusat",
        },
    ),
) -> dict[str, Any]:
    """Tambah subnet baru ke daftar IPAM."""
    cidr = str(body.get("cidr", "")).strip()
    if not cidr:
        return {"status": "error", "message": "cidr wajib diisi"}
    name = body.get("name") or cidr
    description = str(body.get("description", "")).strip()
    subnet = add_subnet(cidr=cidr, name=name, description=description)
    if isinstance(subnet, dict) and subnet.get("status") == "error":
        return subnet
    return {"status": "ok", "subnet": subnet}


@router.delete("/ipam/subnets/{subnet_id}", response_model=dict[str, Any])
def delete_subnet(subnet_id: str) -> dict[str, Any]:
    """Hapus subnet berdasarkan ID."""
    removed = remove_subnet(subnet_id)
    if not removed:
        return {"status": "not_found", "message": "Subnet tidak ditemukan atau masih memiliki alamat"}
    return {"status": "ok", "message": "Subnet dihapus"}


@router.get("/ipam/addresses", response_model=dict[str, Any])
def list_addresses(subnet: str | None = None) -> dict[str, Any]:
    """Daftar alamat IP, opsional difilter berdasarkan subnet CIDR."""
    seed_mock_ipam()
    addresses = get_addresses(subnet_cidr=subnet)
    collisions = get_collisions()
    return {
        "count": len(addresses),
        "collision_count": len(collisions),
        "addresses": addresses,
    }


@router.post("/ipam/addresses", response_model=dict[str, Any])
def create_address(
    body: dict[str, Any] = Body(
        ...,
        example={
            "ip": "192.168.1.10",
            "subnet": "192.168.1.0/24",
            "device": "web-01",
            "description": "Server web",
        },
    ),
) -> dict[str, Any]:
    """Tambah alamat IP baru ke subnet."""
    ip = str(body.get("ip", "")).strip()
    subnet_cidr = str(body.get("subnet", "")).strip()
    device = str(body.get("device", "")).strip()
    description = str(body.get("description", "")).strip()
    if not ip:
        return {"status": "error", "message": "ip wajib diisi"}
    if not subnet_cidr:
        return {"status": "error", "message": "subnet wajib diisi"}
    address = add_address(ip=ip, subnet_cidr=subnet_cidr, device=device, description=description)
    if isinstance(address, dict) and address.get("status") == "error":
        return address
    return {"status": "ok", "address": address}


@router.delete("/ipam/addresses/{address_id}", response_model=dict[str, Any])
def delete_address(address_id: str) -> dict[str, Any]:
    """Hapus alamat IP berdasarkan ID."""
    removed = remove_address(address_id)
    if not removed:
        return {"status": "not_found", "message": "Alamat IP tidak ditemukan"}
    return {"status": "ok", "message": "Alamat IP dihapus"}


@router.get("/ipam/collisions", response_model=dict[str, Any])
def list_collisions() -> dict[str, Any]:
    """Daftar alamat IP yang mengalami kolisi."""
    collisions = get_collisions()
    return {"count": len(collisions), "collisions": collisions}


@router.get("/ipam/exhausted", response_model=dict[str, Any])
def list_exhausted_subnets() -> dict[str, Any]:
    """Daftar subnet yang melebihi ambang kehabisan ruang."""
    subnets = get_exhausted_subnets()
    return {"count": len(subnets), "subnets": subnets}


# ---------------------------------------------------------------------------
# DNS Management
# ---------------------------------------------------------------------------


@router.get("/dns/zones", response_model=dict[str, Any])
def list_dns_zones() -> dict[str, Any]:
    """Daftar zona DNS dengan jumlah record."""
    seed_mock_dns()
    zones = get_zones()
    return {"count": len(zones), "zones": zones}


@router.post("/dns/zones", response_model=dict[str, Any])
def create_dns_zone(
    body: dict[str, Any] = Body(
        ...,
        example={
            "name": "example.com",
            "provider": "cloudflare",
            "description": "Zona contoh",
        },
    ),
) -> dict[str, Any]:
    """Tambah zona DNS baru."""
    name = str(body.get("name", "")).strip()
    provider = str(body.get("provider", "cloudflare")).strip()
    description = str(body.get("description", "")).strip()
    if not name:
        return {"status": "error", "message": "name wajib diisi"}
    zone = add_zone(name=name, provider=provider, description=description)
    if isinstance(zone, dict) and zone.get("status") == "error":
        return zone
    return {"status": "ok", "zone": zone}


@router.delete("/dns/zones/{zone_id}", response_model=dict[str, Any])
def delete_dns_zone(zone_id: str) -> dict[str, Any]:
    """Hapus zona DNS beserta semua record-nya."""
    removed = remove_zone(zone_id)
    if not removed:
        return {"status": "not_found", "message": "Zona tidak ditemukan"}
    return {"status": "ok", "message": "Zona dihapus"}


@router.get("/dns/zones/{zone_id}/records", response_model=dict[str, Any])
def list_dns_records(zone_id: str, limit: int = 50) -> dict[str, Any]:
    """Daftar record DNS untuk zona tertentu."""
    records = get_records(zone_id, limit=limit)
    return {"zone_id": zone_id, "count": len(records), "records": records}


@router.post("/dns/zones/{zone_id}/records", response_model=dict[str, Any])
def create_dns_record(
    zone_id: str,
    body: dict[str, Any] = Body(
        ...,
        example={
            "type": "A",
            "name": "www.example.com",
            "value": "192.168.1.10",
            "ttl": 300,
        },
    ),
) -> dict[str, Any]:
    """Tambah record DNS baru ke zona."""
    rtype = str(body.get("type", "A")).strip()
    name = str(body.get("name", "")).strip()
    value = str(body.get("value", "")).strip()
    ttl = int(body.get("ttl", 300) or 300)
    priority = body.get("priority")
    if not rtype:
        return {"status": "error", "message": "type wajib diisi"}
    if not name:
        return {"status": "error", "message": "name wajib diisi"}
    if not value:
        return {"status": "error", "message": "value wajib diisi"}
    record = add_record(
        zone_id=zone_id,
        rtype=rtype,
        name=name,
        value=value,
        ttl=ttl,
        priority=priority,
    )
    if not record:
        return {"status": "not_found", "message": "Zona tidak ditemukan atau tipe record tidak valid"}
    return {"status": "ok", "record": record}


@router.delete("/dns/zones/{zone_id}/records/{record_id}", response_model=dict[str, Any])
def delete_dns_record(zone_id: str, record_id: str) -> dict[str, Any]:
    """Hapus record DNS dari zona."""
    removed = remove_record(zone_id, record_id)
    if not removed:
        return {"status": "not_found", "message": "Record tidak ditemukan"}
    return {"status": "ok", "message": "Record dihapus"}


# ---------------------------------------------------------------------------
# Configuration Backup & Rollback
# ---------------------------------------------------------------------------


@router.get("/backup", response_model=dict[str, Any])
def list_backups() -> dict[str, Any]:
    """Daftar backup konfigurasi perangkat."""
    seed_mock_backups()
    backups = get_backups()
    success = sum(1 for b in backups if b.get("status") == "success")
    failed = sum(1 for b in backups if b.get("status") == "failed")
    return {
        "count": len(backups),
        "success": success,
        "failed": failed,
        "backups": backups,
    }


@router.post("/backup", response_model=dict[str, Any])
def create_backup(
    body: dict[str, Any] = Body(
        ...,
        example={
            "device_id": "router-1",
            "device_name": "Router Pusat",
            "config_type": "backup",
            "content": "# RouterOS config\n",
        },
    ),
) -> dict[str, Any]:
    """Tambah backup konfigurasi baru."""
    device_id = str(body.get("device_id", "")).strip()
    device_name = str(body.get("device_name", "")).strip()
    config_type = str(body.get("config_type", "backup")).strip()
    content = str(body.get("content", "")).strip()
    if not device_id:
        return {"status": "error", "message": "device_id wajib diisi"}
    if not device_name:
        return {"status": "error", "message": "device_name wajib diisi"}
    if not content:
        return {"status": "error", "message": "content wajib diisi"}
    backup = add_backup(
        device_id=device_id,
        device_name=device_name,
        config_type=config_type,
        config_content=content,
    )
    if isinstance(backup, dict) and backup.get("status") == "error":
        return backup
    return {"status": "ok", "backup": backup}


@router.delete("/backup/{backup_id}", response_model=dict[str, Any])
def delete_backup(backup_id: str) -> dict[str, Any]:
    """Hapus backup konfigurasi berdasarkan ID."""
    removed = remove_backup(backup_id)
    if not removed:
        return {"status": "not_found", "message": "Backup tidak ditemukan"}
    return {"status": "ok", "message": "Backup dihapus"}


@router.post("/backup/{backup_id}/restore", response_model=dict[str, Any])
def restore_backup_route(backup_id: str) -> dict[str, Any]:
    """Restore backup konfigurasi ke device."""
    backup = restore_backup(backup_id)
    if not backup:
        return {"status": "not_found", "message": "Backup tidak ditemukan"}
    return {"status": "ok", "message": "Backup siap direstore", "backup": backup}


# ---------------------------------------------------------------------------
# SNMP Monitoring
# ---------------------------------------------------------------------------


@router.get("/snmp/devices", response_model=dict[str, Any])
def list_snmp_devices() -> dict[str, Any]:
    """Daftar device SNMP dengan telemetry terkini."""
    from app.collectors.snmp import SnmpCollector

    collector = SnmpCollector()
    import asyncio

    try:
        result = asyncio.run(collector.collect())
    except Exception as exc:  # pragma: no cover - tergantung jaringan
        log.exception("Gagal koleksi SNMP: %s", exc)
        return {
            "count": 0,
            "devices": [],
            "interfaces": [],
            "error": str(exc),
        }

    return {
        "count": len(result.get("devices", [])),
        "devices": result.get("devices", []),
        "interfaces": result.get("interfaces", []),
        "error": result.get("error"),
    }


@router.post("/snmp/devices", response_model=dict[str, Any])
def create_snmp_device(
    body: dict[str, Any] = Body(
        ...,
        example={
            "host": "192.168.1.1",
            "community": "public",
            "version": "2c",
        },
    ),
) -> dict[str, Any]:
    """Tambah device SNMP baru."""
    host = str(body.get("host", "")).strip()
    community = str(body.get("community", "public")).strip()
    version = str(body.get("version", "2c")).strip()
    if not host:
        return {"status": "error", "message": "host wajib diisi"}
    if version not in {"1", "2c", "3"}:
        return {"status": "error", "message": "version harus 1, 2c, atau 3"}
    device = {
        "id": f"snmp-{_uuid.uuid4().hex[:12]}",
        "name": host,
        "host": host,
        "community": community,
        "version": version,
        "status": "online",
        "cpu": 0,
        "ram": 0,
        "uptime": "unknown",
        "last_polled": _time.time(),
    }
    return {"status": "ok", "device": device}


@router.delete("/snmp/devices/{device_id}", response_model=dict[str, Any])
def delete_snmp_device(device_id: str) -> dict[str, Any]:
    """Hapus device SNMP berdasarkan ID."""
    return {"status": "ok", "message": f"Device {device_id} dihapus (simulasi)"}
