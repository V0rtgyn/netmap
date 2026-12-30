"""Engine Configuration Backup & Rollback untuk NetMap Realtime.

Mengelola cadangan konfigurasi perangkat jaringan (MikroTik RouterOS,
.dan jenis lain) dengan version history. Data disimpan di Redis untuk
persistensi setelah backend restart. Jika Redis tidak tersedia,
fallback ke simpanan dalam memori.

Konsep:
  - Backup: satu cadangan konfigurasi perangkat (backup atau export)
  - Restore: mengembalikan konfigurasi dari cadangan ke known-good state

Dalam mode MOCK_MODE, data dihasilkan secara simulasi untuk demo.
"""

import json
import logging
import time
import uuid
from typing import Any

from app.config import settings
from app.redis_client import delete_key, get_json, get_redis, hgetall, hset, set_json

log = logging.getLogger("netmap.config_backup")

# Kunci Redis untuk backup konfigurasi (hash JSON).
BACKUPS_KEY = "netmap:config_backups"

# Tipe konfigurasi yang didukung.
_VALID_CONFIG_TYPES = {"backup", "export"}

# Status backup yang didukung.
_VALID_STATUSES = {"success", "failed"}

# Simpanan dalam memori (fallback jika Redis tidak tersedia).
_BACKUP_STORE: dict[str, dict[str, Any]] = {}

# Contoh backup untuk seed data mock.
_MOCK_BACKUPS = [
    {
        "device_id": "router-1",
        "device_name": "router-1",
        "config_type": "backup",
        "content": "# RouterOS backup\n/interface bridge add name=bridge1\n/ip address add address=192.168.1.1/24 interface=bridge1\n",
        "status": "success",
    },
    {
        "device_id": "router-2",
        "device_name": "router-2",
        "config_type": "export",
        "content": "# RouterOS export\n/interface ethernet set [ find default-name=ether1 ] speed=100Mbps\n",
        "status": "success",
    },
    {
        "device_id": "web-01",
        "device_name": "web-01",
        "config_type": "backup",
        "content": "# Nginx config\nserver { listen 80; server_name web-01; }\n",
        "status": "success",
    },
    {
        "device_id": "db-01",
        "device_name": "db-01",
        "config_type": "export",
        "content": "# MySQL config\n[mysqld]\nport=3306\n",
        "status": "failed",
    },
    {
        "device_id": "app-01",
        "device_name": "app-01",
        "config_type": "backup",
        "content": "# App config\nAPP_ENV=production\nDB_HOST=db-01\n",
        "status": "success",
    },
    {
        "device_id": "proxmox-1",
        "device_name": "proxmox-1",
        "config_type": "export",
        "content": "# Proxmox config\nstorage: local\n",
        "status": "success",
    },
]


def _now() -> float:
    return time.time()


def _new_id() -> str:
    return f"cb-{uuid.uuid4().hex[:12]}"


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


def _validate_config_type(config_type: str) -> bool:
    return config_type.lower() in _VALID_CONFIG_TYPES


def _validate_status(status: str) -> bool:
    return status.lower() in _VALID_STATUSES


def get_backups() -> list[dict[str, Any]]:
    """Ambil semua backup konfigurasi, terbaru di awal."""
    backups = _load_backups()
    return sorted(backups, key=lambda b: b.get("created_at", 0), reverse=True)


def add_backup(
    device_id: str,
    device_name: str,
    config_type: str,
    config_content: str,
    status: str = "success",
) -> dict[str, Any]:
    """Tambah backup konfigurasi baru.

    Mengembalikan entri backup yang ditambahkan.
    """
    config_type = config_type.lower()
    if not _validate_config_type(config_type):
        return {
            "status": "error",
            "message": f"Config type tidak valid. Pilih: {', '.join(_VALID_CONFIG_TYPES)}",
        }

    status = status.lower()
    if not _validate_status(status):
        status = "success"

    backup = {
        "id": _new_id(),
        "device_id": device_id,
        "device_name": device_name,
        "config_type": config_type,
        "content": config_content,
        "size_bytes": len(config_content.encode("utf-8")),
        "created_at": _now(),
        "status": status,
    }
    _save_backup(backup)
    return backup


def remove_backup(backup_id: str) -> bool:
    """Hapus backup konfigurasi berdasarkan ID."""
    backups = _load_backups()
    remaining = [b for b in backups if b["id"] != backup_id]
    if len(remaining) == len(backups):
        return False
    _save_backups(remaining)
    return True


def restore_backup(backup_id: str) -> dict[str, Any] | None:
    """Ambil detail backup untuk restore.

    Mengembalikan entri backup, atau None jika tidak ditemukan.
    """
    for b in _load_backups():
        if b["id"] == backup_id:
            return dict(b)
    return None


def seed_mock_backups() -> None:
    """Isi daftar backup dengan contoh data jika masih kosong."""
    existing = _load_backups()
    if len(existing) > 0:
        return

    backups: list[dict[str, Any]] = []
    now = _now()
    for i, mb in enumerate(_MOCK_BACKUPS):
        backups.append(
            {
                "id": _new_id(),
                "device_id": mb["device_id"],
                "device_name": mb["device_name"],
                "config_type": mb["config_type"],
                "content": mb["content"],
                "size_bytes": len(mb["content"].encode("utf-8")),
                "created_at": now - (i * 3600),
                "status": mb["status"],
            }
        )
    _save_backups(backups)
    log.info("Seeding %d backup konfigurasi mock ke simpanan", len(backups))


# ---------------------------------------------------------------------------
# Operasi penyimpanan (Redis utama, memori fallback)
# ---------------------------------------------------------------------------


def _load_backups() -> list[dict[str, Any]]:
    if _use_redis():
        try:
            r = get_redis()
            raw = hgetall(BACKUPS_KEY)
            return [_deserialize(v) for v in raw.values() if _deserialize(v)]
        except Exception:
            log.exception("Gagal memuat backup dari Redis, fallback ke memori")
            return list(_BACKUP_STORE.values())
    return list(_BACKUP_STORE.values())


def _save_backup(backup: dict[str, Any]) -> None:
    if _use_redis():
        try:
            r = get_redis()
            hset(BACKUPS_KEY, backup["id"], _serialize(backup))
        except Exception:
            log.exception("Gagal menyimpan backup ke Redis, fallback ke memori")
            _BACKUP_STORE[backup["id"]] = backup
    else:
        _BACKUP_STORE[backup["id"]] = backup


def _save_backups(backups: list[dict[str, Any]]) -> None:
    if _use_redis():
        try:
            r = get_redis()
            pipe = r.pipeline()
            pipe.delete(BACKUPS_KEY)
            for b in backups:
                pipe.hset(BACKUPS_KEY, b["id"], _serialize(b))
            pipe.execute()
        except Exception:
            log.exception("Gagal menyimpan daftar backup ke Redis, fallback ke memori")
            _BACKUP_STORE.clear()
            for b in backups:
                _BACKUP_STORE[b["id"]] = b
    else:
        _BACKUP_STORE.clear()
        for b in backups:
            _BACKUP_STORE[b["id"]] = b
