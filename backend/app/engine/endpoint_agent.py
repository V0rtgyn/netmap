"""Engine pemantauan Endpoint Agent dengan audit CVE untuk NetMap Realtime.

Mengelola daftar endpoint agent (Multi-OS: Linux, Windows, macOS, dll.) yang
melaporkan heartbeat secara berkala, beserta daftar CVE yang terdeteksi pada
tiap endpoint. Data disimpan di Redis untuk persistensi setelah backend
restart. Jika Redis tidak tersedia, fallback ke simpanan dalam memori.

Status agent ditentukan dari last_heartbeat:
  - online  : heartbeat dalam jangka AGENT_ONLINE_THRESHOLD_SEC (default 300s)
  - offline : melebihi ambang di atas

Dalam mode MOCK_MODE, data agen dihasilkan secara simulasi untuk demo.
"""

import json
import logging
import random
import time
import uuid
from typing import Any

from app.config import settings
from app.redis_client import delete_key, get_json, get_redis, set_json

log = logging.getLogger("netmap.endpoint_agent")

# Kunci Redis untuk daftar endpoint agent (hash JSON).
ENDPOINTS_KEY = "netmap:endpoints"

# Kunci Redis untuk daftar CVE per endpoint (hash JSON, key = endpoint_id).
ENDPOINT_CVES_KEY_TEMPLATE = "netmap:endpoint_cves:{endpoint_id}"

# Ambang waktu (detik) agar agent dianggap online sejak terakhir berdetak jantung.
AGENT_ONLINE_THRESHOLD_SEC = 300

# Jumlah maksimal CVE yang disimpan per endpoint.
MAX_CVES_PER_ENDPOINT = 200

# TTL data CVE di Redis (detik). Default 30 hari.
CVE_TTL_SEC = 30 * 24 * 60 * 60  # 2.592.000 detik

_VALID_STATUSES = {"online", "offline"}
_VALID_OS = {"linux", "windows", "macos", "unix", "other"}

# Simpanan dalam memori (fallback jika Redis tidak tersedia).
_ENDPOINT_STORE: dict[str, dict[str, Any]] = {}
_CVE_STORE: dict[str, list[dict[str, Any]]] = {}

# Contoh agen untuk seed data mock.
_MOCK_ENDPOINTS = [
    {"hostname": "web-01", "os": "linux", "os_version": "Ubuntu 22.04 LTS", "ip": "192.168.10.10"},
    {"hostname": "db-01", "os": "linux", "os_version": "RHEL 8.7", "ip": "192.168.20.20"},
    {"hostname": "app-01", "os": "linux", "os_version": "Debian 12", "ip": "192.168.30.10"},
    {"hostname": "mon-01", "os": "linux", "os_version": "Alpine 3.19", "ip": "192.168.10.20"},
    {"hostname": "admin-ws", "os": "windows", "os_version": "Windows 11 23H2", "ip": "192.168.50.10"},
    {"hostname": "mgmt-mac", "os": "macos", "os_version": "macOS Sonoma 14.5", "ip": "192.168.50.20"},
]

# Contoh CVE untuk seed data mock (per agen tertentu).
_MOCK_CVES = [
    {
        "cve_id": "CVE-2024-5535",
        "severity": "critical",
        "title": "OpenSSL padding oracle on decrypt",
        "description": "Vulnerabilitas padding oracle pada OpenSSL yang dapat menyebabkan dekripsi tidak terotentikasi.",
        "cvss_score": 9.1,
        "source": "nvd",
    },
    {
        "cve_id": "CVE-2024-6387",
        "severity": "critical",
        "title": "regreSSHion - OpenSSH signal handler race condition",
        "description": "Race condition pada signal handler OpenSSH server yang bisa mengakibatkan eksekusi kode jarak jauh.",
        "cvss_score": 9.8,
        "source": "nvd",
    },
    {
        "cve_id": "CVE-2024-1234",
        "severity": "high",
        "title": "Linux kernel privilege escalation",
        "description": "Kerusakan keamanan kernel Linux yang memungkinkan eskalasi hak istimewa lokal.",
        "cvss_score": 7.8,
        "source": "nvd",
    },
]


def _now() -> float:
    return time.time()


def _new_id() -> str:
    return f"ep-{uuid.uuid4().hex[:12]}"


def _serialize(obj: Any) -> str:
    return json.dumps(obj, default=str)


def _deserialize(raw: str) -> Any | None:
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return None


def _use_redis() -> bool:
    try:
        r = get_redis()
        r.ping()
        return True
    except Exception:
        return False


def _compute_status(last_heartbeat: float | None) -> str:
    if last_heartbeat is None:
        return "offline"
    if (_now() - float(last_heartbeat)) <= AGENT_ONLINE_THRESHOLD_SEC:
        return "online"
    return "offline"


def _normalize_agent(agent: dict[str, Any]) -> dict[str, Any]:
    """Normalisasi entri agent agar memiliki field standar dan status."""
    entry: dict[str, Any] = {
        "id": agent.get("id") or _new_id(),
        "hostname": agent.get("hostname", "unknown"),
        "os": agent.get("os", "other").lower(),
        "os_version": agent.get("os_version", ""),
        "ip": agent.get("ip", ""),
        "agent_version": agent.get("agent_version", "1.0.0"),
        "last_heartbeat": float(agent.get("last_heartbeat") or _now()),
        "status": _compute_status(agent.get("last_heartbeat")),
        "created_at": float(agent.get("created_at") or _now()),
    }
    if entry["os"] not in _VALID_OS:
        entry["os"] = "other"
    return entry


def get_endpoints() -> list[dict[str, Any]]:
    """Ambil semua endpoint agent dengan status terkini (online/offline)."""
    endpoints = _load_endpoints()
    result: list[dict[str, Any]] = []
    for ep in endpoints:
        entry = dict(ep)
        entry["status"] = _compute_status(entry.get("last_heartbeat"))
        cves = _load_cves(entry["id"])
        entry["cve_count"] = len(cves)
        entry["critical_cve_count"] = sum(
            1 for c in cves if c.get("severity") == "critical"
        )
        entry["high_cve_count"] = sum(1 for c in cves if c.get("severity") == "high")
        result.append(entry)
    return result


def add_endpoint(
    hostname: str,
    os: str,
    os_version: str = "",
    ip: str = "",
    agent_version: str = "1.0.0",
) -> dict[str, Any]:
    """Daftarkan endpoint agent baru."""
    endpoint = _normalize_agent(
        {
            "id": _new_id(),
            "hostname": hostname,
            "os": os,
            "os_version": os_version,
            "ip": ip,
            "agent_version": agent_version,
            "last_heartbeat": _now(),
            "created_at": _now(),
        }
    )
    _save_endpoint(endpoint)
    return endpoint


def update_heartbeat(endpoint_id: str) -> dict[str, Any] | None:
    """Perbarui last_heartbeat agent dan kembalikan entri terbaru."""
    endpoint = _get_endpoint(endpoint_id)
    if not endpoint:
        return None
    endpoint["last_heartbeat"] = _now()
    endpoint["status"] = _compute_status(endpoint["last_heartbeat"])
    _save_endpoint(endpoint)
    return endpoint


def remove_endpoint(endpoint_id: str) -> bool:
    """Hapus endpoint beserta semua CVE terkait."""
    endpoints = _load_endpoints()
    remaining = [e for e in endpoints if e["id"] != endpoint_id]
    if len(remaining) == len(endpoints):
        return False
    _save_endpoints(remaining)
    _clear_cves(endpoint_id)
    return True


def _get_endpoint(endpoint_id: str) -> dict[str, Any] | None:
    for ep in _load_endpoints():
        if ep["id"] == endpoint_id:
            return ep
    return None


def get_cves(endpoint_id: str) -> list[dict[str, Any]]:
    """Ambil daftar CVE untuk endpoint tertentu."""
    return _load_cves(endpoint_id)


def add_cve(
    endpoint_id: str,
    cve_id: str,
    severity: str,
    title: str,
    description: str = "",
    cvss_score: float = 0.0,
    source: str = "manual",
) -> dict[str, Any] | None:
    """Tambah CVE baru ke endpoint. Mengembalikan None jika endpoint tidak ditemukan."""
    if not _get_endpoint(endpoint_id):
        return None
    cve = {
        "id": _new_id(),
        "endpoint_id": endpoint_id,
        "cve_id": cve_id,
        "severity": severity.lower()
        if severity.lower() in {"critical", "high", "medium", "low", "info"}
        else "medium",
        "title": title,
        "description": description,
        "cvss_score": float(cvss_score) if cvss_score else 0.0,
        "source": source,
        "created_at": _now(),
    }
    _save_cve(endpoint_id, cve)
    return cve


def remove_cve(endpoint_id: str, cve_id: str) -> bool:
    """Hapus CVE dari endpoint berdasarkan ID CVE."""
    cves = _load_cves(endpoint_id)
    remaining = [c for c in cves if c.get("cve_id") != cve_id and c.get("id") != cve_id]
    if len(remaining) == len(cves):
        return False
    _save_cves(endpoint_id, remaining)
    return True


def seed_mock_endpoints() -> None:
    """Isi daftar endpoint dengan contoh data jika masih kosong."""
    existing = _load_endpoints()
    if len(existing) > 0:
        return

    endpoints: list[dict[str, Any]] = []
    now = _now()
    for i, me in enumerate(_MOCK_ENDPOINTS):
        # Beberapa agen online, sebagian offline untuk variasi demo
        is_online = i % 3 != 2
        last_hb = now - (random.randint(10, 120) if is_online else AGENT_ONLINE_THRESHOLD_SEC + 600)
        endpoints.append(
            {
                "id": _new_id(),
                "hostname": me["hostname"],
                "os": me["os"],
                "os_version": me["os_version"],
                "ip": me["ip"],
                "agent_version": "1.0.0",
                "last_heartbeat": last_hb,
                "status": "online" if is_online else "offline",
                "created_at": now - random.randint(86400, 86400 * 30),
            }
        )
    _save_endpoints(endpoints)

    # Seed CVE untuk beberapa agen
    _seed_mock_cves()
    log.info("Seeding %d endpoint agent mock ke simpanan", len(endpoints))


def _seed_mock_cves() -> None:
    endpoints = _load_endpoints()
    if not endpoints:
        return
    for idx, ep in enumerate(endpoints[:3]):  # CVE hanya pada 3 agen pertama
        for mc in _MOCK_CVES[: idx + 1]:
            add_cve(
                ep["id"],
                mc["cve_id"],
                mc["severity"],
                mc["title"],
                mc["description"],
                mc["cvss_score"],
                mc["source"],
            )


# ---------------------------------------------------------------------------
# Operasi penyimpanan endpoint (Redis utama, memori fallback)
# ---------------------------------------------------------------------------


def _load_endpoints() -> list[dict[str, Any]]:
    if _use_redis():
        try:
            r = get_redis()
            raw = r.hgetall(ENDPOINTS_KEY)
            return [_deserialize(v) for v in raw.values() if _deserialize(v)]
        except Exception:
            log.exception("Gagal memuat endpoint dari Redis, fallback ke memori")
            return list(_ENDPOINT_STORE.values())
    return list(_ENDPOINT_STORE.values())


def _save_endpoint(endpoint: dict[str, Any]) -> None:
    if _use_redis():
        try:
            r = get_redis()
            r.hset(ENDPOINTS_KEY, endpoint["id"], _serialize(endpoint))
        except Exception:
            log.exception("Gagal menyimpan endpoint ke Redis, fallback ke memori")
            _ENDPOINT_STORE[endpoint["id"]] = endpoint
    else:
        _ENDPOINT_STORE[endpoint["id"]] = endpoint


def _save_endpoints(endpoints: list[dict[str, Any]]) -> None:
    if _use_redis():
        try:
            r = get_redis()
            pipe = r.pipeline()
            pipe.delete(ENDPOINTS_KEY)
            for ep in endpoints:
                pipe.hset(ENDPOINTS_KEY, ep["id"], _serialize(ep))
            pipe.execute()
        except Exception:
            log.exception("Gagal menyimpan daftar endpoint ke Redis, fallback ke memori")
            _ENDPOINT_STORE.clear()
            for ep in endpoints:
                _ENDPOINT_STORE[ep["id"]] = ep
    else:
        _ENDPOINT_STORE.clear()
        for ep in endpoints:
            _ENDPOINT_STORE[ep["id"]] = ep


# ---------------------------------------------------------------------------
# Operasi penyimpanan CVE (Redis utama, memori fallback)
# ---------------------------------------------------------------------------


def _load_cves(endpoint_id: str) -> list[dict[str, Any]]:
    key = ENDPOINT_CVES_KEY_TEMPLATE.format(endpoint_id=endpoint_id)
    if _use_redis():
        try:
            r = get_redis()
            raw = r.hgetall(key)
            cves = [_deserialize(v) for v in raw.values() if _deserialize(v)]
            return sorted(cves, key=lambda c: c.get("created_at", 0), reverse=True)
        except Exception:
            log.exception("Gagal memuat CVE dari Redis, fallback ke memori")
            return list(_CVE_STORE.get(endpoint_id, []))
    return list(_CVE_STORE.get(endpoint_id, []))


def _save_cve(endpoint_id: str, cve: dict[str, Any]) -> None:
    key = ENDPOINT_CVES_KEY_TEMPLATE.format(endpoint_id=endpoint_id)
    if _use_redis():
        try:
            r = get_redis()
            r.hset(key, cve["id"], _serialize(cve))
            r.expire(key, CVE_TTL_SEC)
        except Exception:
            log.exception("Gagal menyimpan CVE ke Redis, fallback ke memori")
            _CVE_STORE.setdefault(endpoint_id, []).append(cve)
            _CVE_STORE[endpoint_id] = _CVE_STORE[endpoint_id][:MAX_CVES_PER_ENDPOINT]
    else:
        _CVE_STORE.setdefault(endpoint_id, []).append(cve)
        _CVE_STORE[endpoint_id] = _CVE_STORE[endpoint_id][:MAX_CVES_PER_ENDPOINT]


def _save_cves(endpoint_id: str, cves: list[dict[str, Any]]) -> None:
    key = ENDPOINT_CVES_KEY_TEMPLATE.format(endpoint_id=endpoint_id)
    if _use_redis():
        try:
            r = get_redis()
            pipe = r.pipeline()
            pipe.delete(key)
            for c in cves:
                pipe.hset(key, c["id"], _serialize(c))
            pipe.expire(key, CVE_TTL_SEC)
            pipe.execute()
        except Exception:
            log.exception("Gagal menyimpan daftar CVE ke Redis, fallback ke memori")
            _CVE_STORE[endpoint_id] = cves[:MAX_CVES_PER_ENDPOINT]
    else:
        _CVE_STORE[endpoint_id] = cves[:MAX_CVES_PER_ENDPOINT]


def _clear_cves(endpoint_id: str) -> None:
    key = ENDPOINT_CVES_KEY_TEMPLATE.format(endpoint_id=endpoint_id)
    if _use_redis():
        try:
            r = get_redis()
            r.delete(key)
        except Exception:
            log.exception("Gagal menghapus CVE dari Redis")
            _CVE_STORE.pop(endpoint_id, None)
    else:
        _CVE_STORE.pop(endpoint_id, None)
