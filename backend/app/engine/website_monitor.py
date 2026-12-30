"""Engine pemantauan website untuk NetMap Realtime.

Mengelola daftar website yang dipantau dengan status uptime, waktu respons,
dan riwayat pengecekan. Daftar website disimpan di Redis untuk persistensi
setelah backend restart. Jika Redis tidak tersedia, fallback ke simpanan
dalam memori.

Dalam mode MOCK_MODE, status dihasilkan secara simulasi (random) sehingga
tidak perlu melakukan HTTP request ke website eksternal. Dalam mode
produksi (MOCK_MODE=false), pengecekan aktual dilakukan menggunakan httpx.
"""

import json
import logging
import random
import time
import uuid
from typing import Any

import httpx

from app.config import settings
from app.redis_client import delete_key, get_json, get_redis, set_json

log = logging.getLogger("netmap.engine.website_monitor")

# Kunci Redis untuk daftar website yang dipantau (hash JSON).
WEBSITES_KEY = "netmap:websites"

# Kunci Redis untuk riwayat pengecekan per website (list JSON).
WEBSITE_CHECKS_KEY_TEMPLATE = "netmap:website_checks:{website_id}"

# Jumlah maksimal riwayat pengecekan yang disimpan per website.
MAX_CHECKS_HISTORY = 100

# TTL riwayat pengecekan di Redis (detik). Default 7 hari.
CHECK_HISTORY_TTL_SEC = 7 * 24 * 60 * 60  # 604.800 detik

# Status yang dikenal.
_VALID_STATUSES = {"up", "down", "degraded"}

# Simpanan dalam memori (fallback jika Redis tidak tersedia).
_WEBSITE_STORE: dict[str, dict[str, Any]] = {}
_CHECK_HISTORY: dict[str, list[dict[str, Any]]] = {}

# Contoh website untuk seed data mock.
_MOCK_WEBSITES = [
    {"url": "https://netmap.alineanetwork.id", "name": "NetMap Dashboard"},
    {"url": "https://google.com", "name": "Google"},
    {"url": "https://cloudflare.com", "name": "Cloudflare"},
    {"url": "https://github.com", "name": "GitHub"},
]


def _now() -> float:
    return time.time()


def _new_id() -> str:
    return f"wm-{uuid.uuid4().hex[:12]}"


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


def _check_website_real(url: str, timeout: float = 5.0) -> dict[str, Any]:
    """Lakukan pengecekan HTTP aktual ke website.

    Mengembalikan dict dengan status, response_time_ms, dan error (jika ada).
    """
    start = time.time()
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            resp = client.get(url)
            elapsed_ms = int((time.time() - start) * 1000)
            if resp.status_code < 400:
                status = "up"
            elif resp.status_code < 500:
                status = "degraded"
            else:
                status = "down"
            return {
                "status": status,
                "response_time_ms": elapsed_ms,
                "http_status": resp.status_code,
                "error": None,
            }
    except httpx.TimeoutException:
        elapsed_ms = int((time.time() - start) * 1000)
        return {
            "status": "down",
            "response_time_ms": elapsed_ms,
            "http_status": None,
            "error": "timeout",
        }
    except httpx.RequestError as exc:
        elapsed_ms = int((time.time() - start) * 1000)
        return {
            "status": "down",
            "response_time_ms": elapsed_ms,
            "http_status": None,
            "error": str(exc),
        }


def _check_website_mock(url: str) -> dict[str, Any]:
    """Hasilkan simulasi pengecekan website (data dummy untuk demo)."""
    # 85% kemungkinan up, 10% degraded, 5% down
    roll = random.random()
    if roll < 0.85:
        status = "up"
        response_time_ms = random.randint(50, 400)
        http_status = 200
        error = None
    elif roll < 0.95:
        status = "degraded"
        response_time_ms = random.randint(800, 2500)
        http_status = 200
        error = "slow_response"
    else:
        status = "down"
        response_time_ms = random.randint(3000, 10000)
        http_status = None
        error = "connection_refused"

    return {
        "status": status,
        "response_time_ms": response_time_ms,
        "http_status": http_status,
        "error": error,
    }


def _check_website(url: str) -> dict[str, Any]:
    """Pilih metode pengecekan berdasarkan MOCK_MODE."""
    if settings.mock_mode:
        return _check_website_mock(url)
    return _check_website_real(url)


def get_websites() -> list[dict[str, Any]]:
    """Ambil semua website yang dipantau dengan status terkini.

    Dalam mode non-mock, setiap website diperbarui dengan pengecekan aktual
    sebelum dikembalikan. Dalam mode mock, status disimulasikan.
    """
    websites = _load_websites()
    result: list[dict[str, Any]] = []

    for w in websites:
        check = _check_website(w["url"])
        entry = {
            "id": w["id"],
            "name": w.get("name", w["url"]),
            "url": w["url"],
            "status": check["status"],
            "response_time_ms": check["response_time_ms"],
            "http_status": check.get("http_status"),
            "error": check.get("error"),
            "last_checked": _now(),
            "check_interval_sec": w.get("check_interval_sec", 60),
            "uptime_pct": w.get("uptime_pct", 100.0),
        }
        _record_check(entry["id"], entry)
        result.append(entry)

    return result


def add_website(url: str, name: str | None = None, check_interval_sec: int = 60) -> dict[str, Any]:
    """Tambah website baru ke daftar pemantauan.

    Mengembalikan entri website yang ditambahkan (tanpa status pengecekan awal).
    """
    website = {
        "id": _new_id(),
        "url": url,
        "name": name or url,
        "check_interval_sec": max(check_interval_sec, 10),
        "uptime_pct": 100.0,
        "created_at": _now(),
    }
    _save_website(website)
    return website


def remove_website(website_id: str) -> bool:
    """Hapus website dari daftar pemantauan berdasarkan ID.

    Mengembalikan True jika website ditemukan dan dihapus.
    """
    websites = _load_websites()
    remaining = [w for w in websites if w["id"] != website_id]
    if len(remaining) == len(websites):
        return False
    _save_websites(remaining)
    # Hapus riwayat pengecekan terkait.
    _clear_check_history(website_id)
    return True


def get_check_history(website_id: str, limit: int = 50) -> list[dict[str, Any]]:
    """Ambil riwayat pengecekan untuk website tertentu, terbaru di awal."""
    history = _load_check_history(website_id)
    return history[:limit]


def seed_mock_websites() -> None:
    """Isi daftar website dengan contoh data jika masih kosong."""
    existing = _load_websites()
    if len(existing) > 0:
        return

    websites: list[dict[str, Any]] = []
    for i, mw in enumerate(_MOCK_WEBSITES):
        websites.append(
            {
                "id": _new_id(),
                "url": mw["url"],
                "name": mw["name"],
                "check_interval_sec": 60,
                "uptime_pct": round(random.uniform(95.0, 99.9), 1),
                "created_at": _now(),
            }
        )
    _save_websites(websites)
    log.info("Seeding %d website mock ke simpanan pemantauan", len(websites))


# ---------------------------------------------------------------------------
# Operasi penyimpanan (Redis utama, memori fallback)
# ---------------------------------------------------------------------------


def _load_websites() -> list[dict[str, Any]]:
    if _use_redis():
        try:
            r = get_redis()
            raw = r.hgetall(WEBSITES_KEY)
            return [_deserialize(v) for v in raw.values() if _deserialize(v)]
        except Exception:
            log.exception("Gagal memuat website dari Redis, fallback ke memori")
            return list(_WEBSITE_STORE.values())
    return list(_WEBSITE_STORE.values())


def _save_website(website: dict[str, Any]) -> None:
    if _use_redis():
        try:
            r = get_redis()
            r.hset(WEBSITES_KEY, website["id"], _serialize(website))
        except Exception:
            log.exception("Gagal menyimpan website ke Redis, fallback ke memori")
            _WEBSITE_STORE[website["id"]] = website
    else:
        _WEBSITE_STORE[website["id"]] = website


def _save_websites(websites: list[dict[str, Any]]) -> None:
    if _use_redis():
        try:
            r = get_redis()
            pipe = r.pipeline()
            pipe.delete(WEBSITES_KEY)
            for w in websites:
                pipe.hset(WEBSITES_KEY, w["id"], _serialize(w))
            pipe.execute()
        except Exception:
            log.exception("Gagal menyimpan daftar website ke Redis, fallback ke memori")
            _WEBSITE_STORE = {w["id"]: w for w in websites}
    else:
        _WEBSITE_STORE = {w["id"]: w for w in websites}


def _record_check(website_id: str, entry: dict[str, Any]) -> None:
    """Catat satu hasil pengecekan ke riwayat."""
    check_entry = {
        "timestamp": entry["last_checked"],
        "status": entry["status"],
        "response_time_ms": entry["response_time_ms"],
        "http_status": entry.get("http_status"),
        "error": entry.get("error"),
    }
    key = WEBSITE_CHECKS_KEY_TEMPLATE.format(website_id=website_id)
    if _use_redis():
        try:
            r = get_redis()
            r.lpush(key, _serialize(check_entry))
            r.ltrim(key, 0, MAX_CHECKS_HISTORY - 1)
            r.expire(key, CHECK_HISTORY_TTL_SEC)
        except Exception:
            log.exception("Gagal mencatat check ke Redis, fallback ke memori")
            _CHECK_HISTORY.setdefault(website_id, []).insert(0, check_entry)
            _CHECK_HISTORY[website_id] = _CHECK_HISTORY[website_id][:MAX_CHECKS_HISTORY]
    else:
        _CHECK_HISTORY.setdefault(website_id, []).insert(0, check_entry)
        _CHECK_HISTORY[website_id] = _CHECK_HISTORY[website_id][:MAX_CHECKS_HISTORY]


def _load_check_history(website_id: str) -> list[dict[str, Any]]:
    key = WEBSITE_CHECKS_KEY_TEMPLATE.format(website_id=website_id)
    if _use_redis():
        try:
            r = get_redis()
            raw_list = r.lrange(key, 0, -1)
            history: list[dict[str, Any]] = []
            for raw in raw_list:
                item = _deserialize(raw)
                if item:
                    history.append(item)
            return history
        except Exception:
            log.exception("Gagal memuat riwayat check dari Redis")
            return list(_CHECK_HISTORY.get(website_id, []))
    return list(_CHECK_HISTORY.get(website_id, []))


def _clear_check_history(website_id: str) -> None:
    key = WEBSITE_CHECKS_KEY_TEMPLATE.format(website_id=website_id)
    if _use_redis():
        try:
            r = get_redis()
            r.delete(key)
        except Exception:
            log.exception("Gagal menghapus riwayat check dari Redis")
            _CHECK_HISTORY.pop(website_id, None)
    else:
        _CHECK_HISTORY.pop(website_id, None)
