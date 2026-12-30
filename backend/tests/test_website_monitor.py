"""Unit test untuk Website Monitor engine.

Menggunakan ``FakeRedis`` (di memori) sebagai pengganti ``get_redis`` sehingga
tidak butuh server Redis nyata.
"""

import json
from contextlib import ExitStack
from unittest.mock import patch

from app.engine.website_monitor import (
    WEBSITES_KEY,
    add_website,
    get_check_history,
    get_websites,
    remove_website,
    seed_mock_websites,
)


class FakeRedis:
    """Implementasi tiruan ``redis.Redis`` yang hanya menyimpan data di memori."""

    def __init__(self) -> None:
        self._store: dict[str, str] = {}
        self._hashes: dict[str, dict[str, str]] = {}
        self._lists: dict[str, list[str]] = {}
        self._ttl: dict[str, int] = {}

    def ping(self) -> bool:
        return True

    def get(self, key: str):
        return self._store.get(key)

    def set(self, key: str, value: str):
        self._store[key] = value
        return True

    def expire(self, key: str, expire: int):
        self._ttl[key] = expire
        return True

    def hset(self, key: str, field=None, value=None, mapping=None):
        if key not in self._hashes:
            self._hashes[key] = {}
        if mapping:
            for field_name, val in mapping.items():
                self._hashes[key][field_name] = (
                    val if isinstance(val, str) else json.dumps(val, default=str)
                )
        elif field is not None and value is not None:
            self._hashes[key][field] = value
        return len(self._hashes[key])

    def hgetall(self, key: str) -> dict[str, str]:
        return self._hashes.get(key, {})

    def hdel(self, key: str, *fields):
        if key not in self._hashes:
            return 0
        removed = 0
        for field in fields:
            if field in self._hashes[key]:
                del self._hashes[key][field]
                removed += 1
        return removed

    def delete(self, *keys):
        removed = 0
        for key in keys:
            self._store.pop(key, None)
            self._hashes.pop(key, None)
            self._lists.pop(key, None)
            self._ttl.pop(key, None)
            removed += 1
        return removed

    def lpush(self, key: str, *values):
        if key not in self._lists:
            self._lists[key] = []
        for v in values:
            self._lists[key].insert(0, v)
        return len(self._lists[key])

    def ltrim(self, key: str, start: int, end: int):
        if key in self._lists:
            self._lists[key] = self._lists[key][start : end + 1]
        return True

    def lrange(self, key: str, start: int, end: int):
        if key not in self._lists:
            return []
        lst = self._lists[key]
        if end == -1:
            return lst[start:]
        return lst[start : end + 1]

    def pipeline(self):
        return _FakePipeline(self)


class _FakePipeline:
    def __init__(self, fake: FakeRedis):
        self._fake = fake
        self._cmds = []

    def delete(self, key):
        self._cmds.append(("delete", key))
        return self

    def hset(self, key, field, value):
        self._cmds.append(("hset", key, field, value))
        return self

    def expire(self, key, ttl):
        self._cmds.append(("expire", key, ttl))
        return self

    def execute(self):
        for cmd in self._cmds:
            if cmd[0] == "delete":
                self._fake.delete(cmd[1])
            elif cmd[0] == "hset":
                self._fake.hset(cmd[1], cmd[2], cmd[3])
            elif cmd[0] == "expire":
                self._fake.expire(cmd[1], cmd[2])
        return []


def _patch_redis(fake: FakeRedis) -> ExitStack:
    stack = ExitStack()
    stack.enter_context(patch("app.engine.website_monitor.get_redis", return_value=fake))
    stack.enter_context(patch("app.redis_client.get_redis", return_value=fake))
    return stack


def test_seed_mock_websites_populates_store():
    """Seed memuat website contoh jika simpanan kosong."""
    fake = FakeRedis()
    with _patch_redis(fake):
        seed_mock_websites()
        websites = get_websites()
    assert len(websites) == 4
    urls = {w["url"] for w in websites}
    assert "https://netmap.alineanetwork.id" in urls
    assert "https://google.com" in urls


def test_seed_mock_websites_idempotent():
    """Seed tidak menambahkan duplikat jika sudah ada data."""
    fake = FakeRedis()
    with _patch_redis(fake):
        seed_mock_websites()
        first_count = len(get_websites())
        seed_mock_websites()
        second_count = len(get_websites())
    assert first_count == second_count == 4


def test_add_and_remove_website():
    """Tambah dan hapus website berfungsi dengan benar."""
    fake = FakeRedis()
    with _patch_redis(fake):
        website = add_website("https://example.com", name="Example", check_interval_sec=30)
        assert website["url"] == "https://example.com"
        assert website["name"] == "Example"
        assert website["check_interval_sec"] == 30

        websites = get_websites()
        assert len(websites) == 1
        assert websites[0]["id"] == website["id"]

        removed = remove_website(website["id"])
        assert removed is True

        websites = get_websites()
        assert len(websites) == 0

        removed_again = remove_website(website["id"])
        assert removed_again is False


def test_get_check_history_returns_list():
    """Riwayat pengecekan dikembalikan sebagai list."""
    fake = FakeRedis()
    with _patch_redis(fake):
        website = add_website("https://example.com", name="Example")
        get_websites()  # mencatat riwayat
        history = get_check_history(website["id"], limit=50)
        assert isinstance(history, list)


def test_remove_website_clears_check_history():
    """Menghapus website juga menghapus riwayat pengecekannya."""
    fake = FakeRedis()
    with _patch_redis(fake):
        website = add_website("https://example.com", name="Example")
        get_websites()  # mencatat riwayat
        history_before = get_check_history(website["id"])
        assert isinstance(history_before, list)

        removed = remove_website(website["id"])
        assert removed is True

        history_after = get_check_history(website["id"])
        assert history_after == []
