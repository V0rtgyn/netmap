"""Engine Manajemen DNS untuk NetMap Realtime.

Mengelola zona dan record DNS untuk provider Cloudflare dan PowerDNS
dari satu antarmuka. Data disimpan di Redis untuk persistensi setelah
backend restart. Jika Redis tidak tersedia, fallback ke simpanan
dalam memori.

Konsep:
  - Zone: zona DNS dengan nama domain dan provider (cloudflare/powerdns)
  - Record: satu entri record DNS (A, AAAA, CNAME, MX, TXT, NS, PTR, SRV, CAA)

Dalam mode MOCK_MODE, data dihasilkan secara simulasi untuk demo.
"""

import json
import logging
import time
import uuid
from typing import Any

from app.config import settings
from app.redis_client import delete_key, get_json, get_redis, hgetall, hset, set_json

log = logging.getLogger("netmap.dns_manager")

# Kunci Redis untuk zona DNS (hash JSON).
DNS_ZONES_KEY = "netmap:dns_zones"

# Template kunci Redis untuk record per zona (hash JSON).
DNS_RECORDS_KEY_TEMPLATE = "netmap:dns_records:{zone_id}"

# Tipe record DNS yang didukung.
_VALID_RECORD_TYPES = {"A", "AAAA", "CNAME", "MX", "TXT", "NS", "PTR", "SRV", "CAA"}

# Provider DNS yang didukung.
_VALID_PROVIDERS = {"cloudflare", "powerdns"}

# Simpanan dalam memori (fallback jika Redis tidak tersedia).
_ZONE_STORE: dict[str, dict[str, Any]] = {}
_RECORD_STORE: dict[str, list[dict[str, Any]]] = {}

# Contoh zona untuk seed data mock.
_MOCK_ZONES = [
    {
        "name": "netmap.alineanetwork.id",
        "provider": "cloudflare",
        "description": "Zona utama NetMap dashboard",
    },
    {
        "name": "api.tristan.center",
        "provider": "powerdns",
        "description": "Zona API Tristan Center",
    },
]

# Contoh record untuk seed data mock.
_MOCK_RECORDS = [
    {"type": "A", "name": "netmap.alineanetwork.id", "value": "104.21.55.229", "ttl": 300},
    {"type": "AAAA", "name": "netmap.alineanetwork.id", "value": "2606:4700:3037::ac43:ae25", "ttl": 300},
    {"type": "CNAME", "name": "www.netmap.alineanetwork.id", "value": "netmap.alineanetwork.id", "ttl": 300},
    {"type": "MX", "name": "api.tristan.center", "value": "mail.tristan.center", "ttl": 3600, "priority": 10},
    {"type": "TXT", "name": "api.tristan.center", "value": "v=spf1 include:_spf.google.com ~all", "ttl": 3600},
]


def _now() -> float:
    return time.time()


def _new_id() -> str:
    return f"dns-{uuid.uuid4().hex[:12]}"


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


def _validate_provider(provider: str) -> bool:
    return provider.lower() in _VALID_PROVIDERS


def _validate_record_type(rtype: str) -> bool:
    return rtype.upper() in _VALID_RECORD_TYPES


def _records_key(zone_id: str) -> str:
    return DNS_RECORDS_KEY_TEMPLATE.format(zone_id=zone_id)


def get_zones() -> list[dict[str, Any]]:
    """Ambil semua zona DNS dengan jumlah record terkini."""
    zones = _load_zones()
    result: list[dict[str, Any]] = []

    for z in zones:
        entry = dict(z)
        records = _load_records(entry["id"])
        entry["record_count"] = len(records)
        result.append(entry)

    return result


def add_zone(
    name: str,
    provider: str,
    description: str = "",
) -> dict[str, Any]:
    """Tambah zona DNS baru.

    Mengembalikan entri zona yang ditambahkan, atau error jika provider
    tidak valid atau zona sudah ada.
    """
    provider = provider.lower()
    if not _validate_provider(provider):
        return {"status": "error", "message": f"Provider tidak valid. Pilih: {', '.join(_VALID_PROVIDERS)}"}

    # Cek duplikasi nama zona
    existing = _load_zones()
    for z in existing:
        if z.get("name", "").lower() == name.lower():
            return {"status": "error", "message": "Zona sudah terdaftar"}

    zone = {
        "id": _new_id(),
        "name": name,
        "provider": provider,
        "description": description,
        "created_at": _now(),
    }
    _save_zone(zone)
    return zone


def remove_zone(zone_id: str) -> bool:
    """Hapus zona DNS beserta semua record-nya berdasarkan ID."""
    zones = _load_zones()
    target = None
    for z in zones:
        if z["id"] == zone_id:
            target = z
            break

    if not target:
        return False

    remaining = [z for z in zones if z["id"] != zone_id]
    _save_zones(remaining)

    # Hapus semua record terkait zona
    _clear_records(zone_id)
    return True


def get_records(zone_id: str, limit: int = 50) -> list[dict[str, Any]]:
    """Ambil semua record DNS untuk zona tertentu, terbaru di awal."""
    return _load_records(zone_id)[:limit]


def add_record(
    zone_id: str,
    rtype: str,
    name: str,
    value: str,
    ttl: int = 300,
    priority: int | None = None,
) -> dict[str, Any] | None:
    """Tambah record DNS baru ke zona.

    Mengembalikan entri record yang ditambahkan, atau None jika zona
    tidak ditemukan atau tipe record tidak valid.
    """
    rtype = rtype.upper()
    if not _validate_record_type(rtype):
        return None

    # Cek apakah zona ada
    zones = _load_zones()
    target_zone = None
    for z in zones:
        if z["id"] == zone_id:
            target_zone = z
            break

    if not target_zone:
        return None

    record = {
        "id": _new_id(),
        "zone_id": zone_id,
        "type": rtype,
        "name": name,
        "value": value,
        "ttl": int(ttl),
        "created_at": _now(),
    }
    if priority is not None and rtype in {"MX", "SRV"}:
        record["priority"] = int(priority)

    _save_record(zone_id, record)
    return record


def remove_record(zone_id: str, record_id: str) -> bool:
    """Hapus record DNS dari zona berdasarkan ID."""
    records = _load_records(zone_id)
    remaining = [r for r in records if r["id"] != record_id]
    if len(remaining) == len(records):
        return False
    _save_records(zone_id, remaining)
    return True


def seed_mock_dns() -> None:
    """Isi dazona dan record DNS dengan contoh data jika masih kosong."""
    existing = _load_zones()
    if len(existing) > 0:
        return

    zones: list[dict[str, Any]] = []
    now = _now()
    for mz in _MOCK_ZONES:
        zones.append(
            {
                "id": _new_id(),
                "name": mz["name"],
                "provider": mz["provider"],
                "description": mz["description"],
                "created_at": now,
            }
        )
    _save_zones(zones)

    # Seed record untuk zona pertama (cloudflare)
    cloudflare_zone = zones[0]
    powerdns_zone = zones[1] if len(zones) > 1 else None

    for mr in _MOCK_RECORDS[:3]:  # 3 record untuk cloudflare
        record = {
            "id": _new_id(),
            "zone_id": cloudflare_zone["id"],
            "type": mr["type"],
            "name": mr["name"],
            "value": mr["value"],
            "ttl": mr["ttl"],
            "created_at": now,
        }
        _save_record(cloudflare_zone["id"], record)

    if powerdns_zone:
        for mr in _MOCK_RECORDS[3:]:  # 2 record untuk powerdns
            record = {
                "id": _new_id(),
                "zone_id": powerdns_zone["id"],
                "type": mr["type"],
                "name": mr["name"],
                "value": mr["value"],
                "ttl": mr["ttl"],
                "created_at": now,
            }
            if "priority" in mr:
                record["priority"] = mr["priority"]
            _save_record(powerdns_zone["id"], record)

    log.info("Seeding %d zona DNS dan %d record mock ke simpanan", len(zones), len(_MOCK_RECORDS))


# ---------------------------------------------------------------------------
# Operasi penyimpanan zona (Redis utama, memori fallback)
# ---------------------------------------------------------------------------


def _load_zones() -> list[dict[str, Any]]:
    if _use_redis():
        try:
            r = get_redis()
            raw = hgetall(DNS_ZONES_KEY)
            return [_deserialize(v) for v in raw.values() if _deserialize(v)]
        except Exception:
            log.exception("Gagal memuat zona DNS dari Redis, fallback ke memori")
            return list(_ZONE_STORE.values())
    return list(_ZONE_STORE.values())


def _save_zone(zone: dict[str, Any]) -> None:
    if _use_redis():
        try:
            r = get_redis()
            hset(DNS_ZONES_KEY, zone["id"], _serialize(zone))
        except Exception:
            log.exception("Gagal menyimpan zona DNS ke Redis, fallback ke memori")
            _ZONE_STORE[zone["id"]] = zone
    else:
        _ZONE_STORE[zone["id"]] = zone


def _save_zones(zones: list[dict[str, Any]]) -> None:
    if _use_redis():
        try:
            r = get_redis()
            pipe = r.pipeline()
            pipe.delete(DNS_ZONES_KEY)
            for z in zones:
                pipe.hset(DNS_ZONES_KEY, z["id"], _serialize(z))
            pipe.execute()
        except Exception:
            log.exception("Gagal menyimpan daftar zona DNS ke Redis, fallback ke memori")
            _ZONE_STORE.clear()
            for z in zones:
                _ZONE_STORE[z["id"]] = z
    else:
        _ZONE_STORE.clear()
        for z in zones:
            _ZONE_STORE[z["id"]] = z


# ---------------------------------------------------------------------------
# Operasi penyimpanan record (Redis utama, memori fallback)
# ---------------------------------------------------------------------------


def _load_records(zone_id: str) -> list[dict[str, Any]]:
    key = _records_key(zone_id)
    if _use_redis():
        try:
            r = get_redis()
            raw = hgetall(key)
            records = [_deserialize(v) for v in raw.values() if _deserialize(v)]
            return sorted(records, key=lambda r: r.get("created_at", 0), reverse=True)
        except Exception:
            log.exception("Gagal memuat record DNS dari Redis, fallback ke memori")
            return list(_RECORD_STORE.get(zone_id, []))
    return list(_RECORD_STORE.get(zone_id, []))


def _save_record(zone_id: str, record: dict[str, Any]) -> None:
    key = _records_key(zone_id)
    if _use_redis():
        try:
            r = get_redis()
            hset(key, record["id"], _serialize(record))
        except Exception:
            log.exception("Gagal menyimpan record DNS ke Redis, fallback ke memori")
            _RECORD_STORE.setdefault(zone_id, []).append(record)
    else:
        _RECORD_STORE.setdefault(zone_id, []).append(record)


def _save_records(zone_id: str, records: list[dict[str, Any]]) -> None:
    key = _records_key(zone_id)
    if _use_redis():
        try:
            r = get_redis()
            pipe = r.pipeline()
            pipe.delete(key)
            for r in records:
                pipe.hset(key, r["id"], _serialize(r))
            pipe.execute()
        except Exception:
            log.exception("Gagal menyimpan daftar record DNS ke Redis, fallback ke memori")
            _RECORD_STORE[zone_id] = records
    else:
        _RECORD_STORE[zone_id] = records


def _clear_records(zone_id: str) -> None:
    key = _records_key(zone_id)
    if _use_redis():
        try:
            r = get_redis()
            r.delete(key)
        except Exception:
            log.exception("Gagal menghapus record DNS dari Redis")
            _RECORD_STORE.pop(zone_id, None)
    else:
        _RECORD_STORE.pop(zone_id, None)
