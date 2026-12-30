"""Engine Manajemen IP Address (IPAM) untuk NetMap Realtime.

Mengelola daftar subnet dan alamat IP yang dialokasikan dengan deteksi
kolisi dan peringatan kehabisan ruang subnet. Data disimpan di Redis
untuk persistensi setelah backend restart. Jika Redis tidak tersedia,
fallback ke simpanan dalam memori.

Konsep:
  - Subnet: blok alamat IP dengan CIDR (mis. 192.168.1.0/24)
  - Address: satu alamat IP dalam subnet yang dialokasikan ke device
  - Collision: sama alamat IP dialokasikan ke lebih dari satu device
  - Exhaustion: peringatan bila penggunaan subnet melebihi ambang (default 80%)

Dalam mode MOCK_MODE, data dihasilkan secara simulasi untuk demo.
"""

import ipaddress
import json
import logging
import random
import time
import uuid
from typing import Any

from app.config import settings
from app.redis_client import delete_key, get_json, get_redis, hgetall, hset, set_json

log = logging.getLogger("netmap.ipam")

# Kunci Redis untuk subnet (hash JSON).
SUBNETS_KEY = "netmap:ipam_subnets"

# Kunci Redis untuk alamat IP (hash JSON, key = address string).
ADDRESSES_KEY = "netmap:ipam_addresses"

# Ambang kehabisan ruang subnet (persen). Default 80%.
SUBNET_EXHAUSTION_THRESHOLD_PCT = 80.0

# Simpanan dalam memori (fallback jika Redis tidak tersedia).
_SUBNET_STORE: dict[str, dict[str, Any]] = {}
_ADDRESS_STORE: dict[str, dict[str, Any]] = {}

# Contoh subnet untuk seed data mock.
_MOCK_SUBNETS = [
    {"cidr": "192.168.1.0/24", "name": "Router Core LAN", "description": "Jaringan LAN router pusat"},
    {"cidr": "192.168.10.0/24", "name": "Web VLAN", "description": "VLAN 10 untuk server web"},
    {"cidr": "192.168.20.0/24", "name": "Database VLAN", "description": "VLAN 20 untuk server database"},
    {"cidr": "192.168.30.0/24", "name": "App VLAN", "description": "VLAN 30 untuk aplikasi"},
    {"cidr": "10.0.32.0/24", "name": "Management", "description": "Jaringan manajemen CT/Proxmox"},
]

# Contoh alamat IP untuk seed data mock.
_MOCK_ADDRESSES = [
    {"ip": "192.168.1.1", "subnet": "192.168.1.0/24", "device": "router-1", "description": "Gateway router pusat"},
    {"ip": "192.168.1.2", "subnet": "192.168.1.0/24", "device": "router-2", "description": "Gateway router cabang"},
    {"ip": "192.168.10.10", "subnet": "192.168.10.0/24", "device": "web-01", "description": "Server web utama"},
    {"ip": "192.168.20.20", "subnet": "192.168.20.0/24", "device": "db-01", "description": "Server database utama"},
    {"ip": "192.168.30.10", "subnet": "192.168.30.0/24", "device": "app-01", "description": "Server aplikasi"},
]


def _now() -> float:
    return time.time()


def _new_id() -> str:
    return f"ipam-{uuid.uuid4().hex[:12]}"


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


def _validate_cidr(cidr: str) -> bool:
    """Validasi apakah string adalah CIDR yang valid."""
    try:
        ipaddress.ip_network(cidr, strict=False)
        return True
    except ValueError:
        return False


def _ip_in_subnet(ip: str, subnet_cidr: str) -> bool:
    """Cek apakah IP berada dalam rentang subnet."""
    try:
        ip_obj = ipaddress.ip_address(ip)
        net = ipaddress.ip_network(subnet_cidr, strict=False)
        return ip_obj in net
    except ValueError:
        return False


def _subnet_utilization(subnet: dict[str, Any]) -> float:
    """Hitung persentase penggunaan subnet (allocated / total usable hosts)."""
    try:
        net = ipaddress.ip_network(subnet["cidr"], strict=False)
        total = net.num_addresses - 2  # exclude network + broadcast
        if total <= 0:
            return 0.0
        allocated = subnet.get("allocated_count", 0)
        return min((allocated / total) * 100, 100.0)
    except ValueError:
        return 0.0


def _subnet_exhausted(subnet: dict[str, Any]) -> bool:
    """Cek apakah subnet melebihi ambang kehabisan ruang."""
    return _subnet_utilization(subnet) >= SUBNET_EXHAUSTION_THRESHOLD_PCT


def get_subnets() -> list[dict[str, Any]]:
    """Ambil semua subnet dengan informasi penggunaan dan status kehabisan ruang."""
    subnets = _load_subnets()
    result: list[dict[str, Any]] = []

    for s in subnets:
        entry = dict(s)
        entry["utilization_pct"] = round(_subnet_utilization(s), 1)
        entry["exhausted"] = _subnet_exhausted(s)
        entry["available_hosts"] = s.get("total_hosts", 0) - s.get("allocated_count", 0)
        result.append(entry)

    return result


def add_subnet(
    cidr: str,
    name: str | None = None,
    description: str = "",
) -> dict[str, Any]:
    """Tambah subnet baru ke daftar IPAM.

    Mengembalikan entri subnet yang ditambahkan.
    """
    if not _validate_cidr(cidr):
        return {"status": "error", "message": "CIDR tidak valid"}

    # Cek apakah CIDR sudah ada
    existing = _load_subnets()
    for s in existing:
        if s["cidr"] == cidr:
            return {"status": "error", "message": "Subnet sudah terdaftar"}

    net = ipaddress.ip_network(cidr, strict=False)
    total_hosts = net.num_addresses - 2  # exclude network + broadcast

    subnet = {
        "id": _new_id(),
        "cidr": cidr,
        "name": name or cidr,
        "description": description,
        "total_hosts": max(total_hosts, 0),
        "allocated_count": 0,
        "created_at": _now(),
    }
    _save_subnet(subnet)
    return subnet


def remove_subnet(subnet_id: str) -> bool:
    """Hapus subnet dari daftar IPAM berdasarkan ID.

    Mengembalikan False jika subnet tidak ditemukan atau masih memiliki
    alamat yang dialokasikan.
    """
    subnets = _load_subnets()
    target = None
    for s in subnets:
        if s["id"] == subnet_id:
            target = s
            break

    if not target:
        return False

    # Cek apakah masih ada alamat yang dialokasikan dalam subnet ini
    addresses = _load_addresses()
    allocated_in_subnet = [
        a for a in addresses if a.get("subnet") == target["cidr"]
    ]
    if allocated_in_subnet:
        return False

    remaining = [s for s in subnets if s["id"] != subnet_id]
    _save_subnets(remaining)
    return True


def get_addresses(subnet_cidr: str | None = None) -> list[dict[str, Any]]:
    """Ambil semua alamat IP, opsional difilter berdasarkan subnet CIDR."""
    addresses = _load_addresses()
    result: list[dict[str, Any]] = []

    for a in addresses:
        if subnet_cidr and a.get("subnet") != subnet_cidr:
            continue
        entry = dict(a)
        # Hitung status kolisi
        entry["collision"] = _address_has_collision(a)
        result.append(entry)

    return result


def add_address(
    ip: str,
    subnet_cidr: str,
    device: str = "",
    description: str = "",
) -> dict[str, Any]:
    """Tambah alamat IP baru ke subnet tertentu.

    Mengembalikan entri alamat yang ditambahkan, atau error jika IP tidak
    valid, tidak berada dalam subnet, atau subnet tidak ditemukan.
    """
    if not _validate_cidr(subnet_cidr):
        return {"status": "error", "message": "Subnet CIDR tidak valid"}

    try:
        ipaddress.ip_address(ip)
    except ValueError:
        return {"status": "error", "message": "Alamat IP tidak valid"}

    # Cek apakah IP berada dalam subnet
    if not _ip_in_subnet(ip, subnet_cidr):
        return {"status": "error", "message": "IP tidak berada dalam subnet yang ditentukan"}

    # Cek apakah subnet ada
    subnets = _load_subnets()
    target_subnet = None
    for s in subnets:
        if s["cidr"] == subnet_cidr:
            target_subnet = s
            break

    if not target_subnet:
        return {"status": "error", "message": "Subnet tidak ditemukan"}

    # Cek duplikasi IP
    addresses = _load_addresses()
    for a in addresses:
        if a.get("ip") == ip:
            return {"status": "error", "message": "IP sudah dialokasikan"}

    address = {
        "id": _new_id(),
        "ip": ip,
        "subnet": subnet_cidr,
        "device": device,
        "description": description,
        "allocated_at": _now(),
        "status": "allocated",
    }
    _save_address(address)

    # Perbarui allocated_count pada subnet
    target_subnet["allocated_count"] = target_subnet.get("allocated_count", 0) + 1
    _save_subnet(target_subnet)

    return address


def remove_address(address_id: str) -> bool:
    """Hapus alamat IP dari daftar IPAM berdasarkan ID."""
    addresses = _load_addresses()
    target = None
    for a in addresses:
        if a["id"] == address_id:
            target = a
            break

    if not target:
        return False

    remaining = [a for a in addresses if a["id"] != address_id]
    _save_addresses(remaining)

    # Kurangi allocated_count pada subnet terkait
    subnet_cidr = target.get("subnet", "")
    subnets = _load_subnets()
    for s in subnets:
        if s["cidr"] == subnet_cidr:
            s["allocated_count"] = max(s.get("allocated_count", 0) - 1, 0)
            _save_subnet(s)
            break

    return True


def get_collisions() -> list[dict[str, Any]]:
    """Ambil semua alamat IP yang mengalami kolisi (digunakan lebih dari satu device)."""
    addresses = _load_addresses()
    collisions: list[dict[str, Any]] = []
    seen_ips: dict[str, list[dict[str, Any]]] = {}

    for a in addresses:
        ip = a.get("ip", "")
        if ip not in seen_ips:
            seen_ips[ip] = []
        seen_ips[ip].append(a)

    for ip, entries in seen_ips.items():
        if len(entries) > 1:
            collisions.append(
                {
                    "ip": ip,
                    "count": len(entries),
                    "entries": entries,
                }
            )

    return collisions


def get_exhausted_subnets() -> list[dict[str, Any]]:
    """Ambil semua subnet yang melebihi ambang kehabisan ruang."""
    subnets = _load_subnets()
    result: list[dict[str, Any]] = []

    for s in subnets:
        if _subnet_exhausted(s):
            entry = dict(s)
            entry["utilization_pct"] = round(_subnet_utilization(s), 1)
            result.append(entry)

    return result


def seed_mock_ipam() -> None:
    """Isi daftar subnet dan alamat IP dengan contoh data jika masih kosong."""
    existing_subnets = _load_subnets()
    if len(existing_subnets) > 0:
        return

    subnets: list[dict[str, Any]] = []
    now = _now()
    for ms in _MOCK_SUBNETS:
        net = ipaddress.ip_network(ms["cidr"], strict=False)
        total_hosts = max(net.num_addresses - 2, 0)
        subnets.append(
            {
                "id": _new_id(),
                "cidr": ms["cidr"],
                "name": ms["name"],
                "description": ms["description"],
                "total_hosts": total_hosts,
                "allocated_count": 0,
                "created_at": now,
            }
        )
    _save_subnets(subnets)

    # Seed alamat IP
    for ma in _MOCK_ADDRESSES:
        address = {
            "id": _new_id(),
            "ip": ma["ip"],
            "subnet": ma["subnet"],
            "device": ma["device"],
            "description": ma["description"],
            "allocated_at": now - random.randint(86400, 86400 * 30),
            "status": "allocated",
        }
        _save_address(address)

        # Perbarui allocated_count pada subnet
        subnets = _load_subnets()
        for s in subnets:
            if s["cidr"] == ma["subnet"]:
                s["allocated_count"] = s.get("allocated_count", 0) + 1
                _save_subnet(s)
                break

    log.info("Seeding %d subnet dan %d alamat IP mock ke simpanan IPAM", len(subnets), len(_MOCK_ADDRESSES))


# ---------------------------------------------------------------------------
# Operasi penyimpanan subnet (Redis utama, memori fallback)
# ---------------------------------------------------------------------------


def _load_subnets() -> list[dict[str, Any]]:
    if _use_redis():
        try:
            r = get_redis()
            raw = hgetall(SUBNETS_KEY)
            return [_deserialize(v) for v in raw.values() if _deserialize(v)]
        except Exception:
            log.exception("Gagal memuat subnet dari Redis, fallback ke memori")
            return list(_SUBNET_STORE.values())
    return list(_SUBNET_STORE.values())


def _save_subnet(subnet: dict[str, Any]) -> None:
    if _use_redis():
        try:
            r = get_redis()
            hset(SUBNETS_KEY, subnet["id"], _serialize(subnet))
        except Exception:
            log.exception("Gagal menyimpan subnet ke Redis, fallback ke memori")
            _SUBNET_STORE[subnet["id"]] = subnet
    else:
        _SUBNET_STORE[subnet["id"]] = subnet


def _save_subnets(subnets: list[dict[str, Any]]) -> None:
    if _use_redis():
        try:
            r = get_redis()
            pipe = r.pipeline()
            pipe.delete(SUBNETS_KEY)
            for s in subnets:
                pipe.hset(SUBNETS_KEY, s["id"], _serialize(s))
            pipe.execute()
        except Exception:
            log.exception("Gagal menyimpan daftar subnet ke Redis, fallback ke memori")
            _SUBNET_STORE.clear()
            for s in subnets:
                _SUBNET_STORE[s["id"]] = s
    else:
        _SUBNET_STORE.clear()
        for s in subnets:
            _SUBNET_STORE[s["id"]] = s


# ---------------------------------------------------------------------------
# Operasi penyimpanan alamat IP (Redis utama, memori fallback)
# ---------------------------------------------------------------------------


def _load_addresses() -> list[dict[str, Any]]:
    if _use_redis():
        try:
            r = get_redis()
            raw = hgetall(ADDRESSES_KEY)
            return [_deserialize(v) for v in raw.values() if _deserialize(v)]
        except Exception:
            log.exception("Gagal memuat alamat IP dari Redis, fallback ke memori")
            return list(_ADDRESS_STORE.values())
    return list(_ADDRESS_STORE.values())


def _save_address(address: dict[str, Any]) -> None:
    if _use_redis():
        try:
            r = get_redis()
            hset(ADDRESSES_KEY, address["id"], _serialize(address))
        except Exception:
            log.exception("Gagal menyimpan alamat IP ke Redis, fallback ke memori")
            _ADDRESS_STORE[address["id"]] = address
    else:
        _ADDRESS_STORE[address["id"]] = address


def _save_addresses(addresses: list[dict[str, Any]]) -> None:
    if _use_redis():
        try:
            r = get_redis()
            pipe = r.pipeline()
            pipe.delete(ADDRESSES_KEY)
            for a in addresses:
                pipe.hset(ADDRESSES_KEY, a["id"], _serialize(a))
            pipe.execute()
        except Exception:
            log.exception("Gagal menyimpan daftar alamat IP ke Redis, fallback ke memori")
            _ADDRESS_STORE.clear()
            for a in addresses:
                _ADDRESS_STORE[a["id"]] = a
    else:
        _ADDRESS_STORE.clear()
        for a in addresses:
            _ADDRESS_STORE[a["id"]] = a


def _address_has_collision(address: dict[str, Any]) -> bool:
    """Cek apakah alamat IP dialokasikan ke lebih dari satu device."""
    ip = address.get("ip", "")
    count = 0
    for a in _load_addresses():
        if a.get("ip") == ip:
            count += 1
            if count > 1:
                return True
    return False
