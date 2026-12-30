"""Unit test untuk Endpoint Agent engine (Multi-OS + CVE audit).

Menggunakan ``FakeRedis`` (di memori) sebagai pengganti ``get_redis`` sehingga
tidak butuh server Redis nyata.
"""

import json
import time
from contextlib import ExitStack
from unittest.mock import patch

from app.engine.endpoint_agent import (
    ENDPOINTS_KEY,
    _save_endpoint,
    add_cve,
    add_endpoint,
    get_cves,
    get_endpoints,
    remove_cve,
    remove_endpoint,
    seed_mock_endpoints,
    update_heartbeat,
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
        for key in keys:
            self._store.pop(key, None)
            self._hashes.pop(key, None)
            self._lists.pop(key, None)
            self._ttl.pop(key, None)
        return len(keys)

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
    stack.enter_context(patch("app.engine.endpoint_agent.get_redis", return_value=fake))
    stack.enter_context(patch("app.redis_client.get_redis", return_value=fake))
    return stack


def test_seed_mock_endpoints_populates_store():
    """Seed memuat endpoint contoh jika simpanan kosong."""
    fake = FakeRedis()
    with _patch_redis(fake):
        seed_mock_endpoints()
        endpoints = get_endpoints()
    assert len(endpoints) == 6
    hostnames = {e["hostname"] for e in endpoints}
    assert "web-01" in hostnames
    assert "db-01" in hostnames
    assert "admin-ws" in hostnames
    assert "mgmt-mac" in hostnames


def test_seed_mock_endpoints_idempotent():
    """Seed tidak menambahkan duplikat jika sudah ada data."""
    fake = FakeRedis()
    with _patch_redis(fake):
        seed_mock_endpoints()
        first_count = len(get_endpoints())
        seed_mock_endpoints()
        second_count = len(get_endpoints())
    assert first_count == second_count == 6


def test_add_and_remove_endpoint():
    """Tambah dan hapus endpoint berfungsi dengan benar."""
    fake = FakeRedis()
    with _patch_redis(fake):
        endpoint = add_endpoint(
            hostname="test-server",
            os="linux",
            os_version="Ubuntu 22.04",
            ip="10.0.0.50",
            agent_version="1.0.0",
        )
        assert endpoint["hostname"] == "test-server"
        assert endpoint["os"] == "linux"
        assert endpoint["ip"] == "10.0.0.50"

        endpoints = get_endpoints()
        assert len(endpoints) == 1
        assert endpoints[0]["id"] == endpoint["id"]

        removed = remove_endpoint(endpoint["id"])
        assert removed is True

        endpoints = get_endpoints()
        assert len(endpoints) == 0

        removed_again = remove_endpoint(endpoint["id"])
        assert removed_again is False


def test_endpoint_status_online_when_recent_heartbeat():
    """Endpoint dianggap online jika last_heartbeat dalam ambang batas."""
    fake = FakeRedis()
    with _patch_redis(fake):
        add_endpoint("recent-host", os="linux")
        endpoints = get_endpoints()
        assert endpoints[0]["status"] == "online"


def test_endpoint_status_offline_when_stale_heartbeat():
    """Endpoint dianggap offline jika last_heartbeat sudah lewat ambang batas."""
    fake = FakeRedis()
    with _patch_redis(fake):
        endpoint = add_endpoint("stale-host", os="linux")
        # Paksa last_heartbeat ke waktu lama dan simpan ulang
        endpoint["last_heartbeat"] = time.time() - 600  # 10 menit yang lalu
        _save_endpoint(endpoint)

        endpoints = get_endpoints()
        stale = [e for e in endpoints if e["hostname"] == "stale-host"]
        assert len(stale) == 1
        assert stale[0]["status"] == "offline"


def test_update_heartbeat_marks_online():
    """Mengupdate heartbeat membuat endpoint kembali online."""
    fake = FakeRedis()
    with _patch_redis(fake):
        endpoint = add_endpoint("hb-host", os="linux")
        # update_heartbeat harus menghasilkan status online
        updated = update_heartbeat(endpoint["id"])
        assert updated is not None
        assert updated["status"] == "online"
        assert updated["last_heartbeat"] >= endpoint["last_heartbeat"]

        # Verifikasi via get_endpoints
        endpoints = get_endpoints()
        current = [e for e in endpoints if e["id"] == endpoint["id"]][0]
        assert current["status"] == "online"


def test_add_and_remove_cve():
    """Tambah dan hapus CVE berfungsi dengan benar."""
    fake = FakeRedis()
    with _patch_redis(fake):
        endpoint = add_endpoint("cve-host", os="linux")

        cve = add_cve(
            endpoint["id"],
            cve_id="CVE-2024-9999",
            severity="critical",
            title="Test vulnerability",
            description="A test CVE",
            cvss_score=9.1,
            source="nvd",
        )
        assert cve is not None
        assert cve["cve_id"] == "CVE-2024-9999"
        assert cve["severity"] == "critical"

        cves = get_cves(endpoint["id"])
        assert len(cves) == 1
        assert cves[0]["cve_id"] == "CVE-2024-9999"

        removed = remove_cve(endpoint["id"], "CVE-2024-9999")
        assert removed is True

        cves = get_cves(endpoint["id"])
        assert len(cves) == 0


def test_add_cve_requires_valid_endpoint():
    """Menambah CVE ke endpoint yang tidak ada mengembalikan None."""
    fake = FakeRedis()
    with _patch_redis(fake):
        result = add_cve(
            "nonexistent-id",
            cve_id="CVE-2024-9999",
            severity="high",
            title="Test",
        )
        assert result is None


def test_endpoint_cve_counts():
    """Endpoint menyertakan hitungan CVE (total dan critical)."""
    fake = FakeRedis()
    with _patch_redis(fake):
        endpoint = add_endpoint("count-host", os="windows")

        add_cve(endpoint["id"], "CVE-2024-0001", "critical", "Critical 1", cvss_score=9.5)
        add_cve(endpoint["id"], "CVE-2024-0002", "high", "High 1", cvss_score=7.0)
        add_cve(endpoint["id"], "CVE-2024-0003", "critical", "Critical 2", cvss_score=9.0)

        endpoints = get_endpoints()
        target = [e for e in endpoints if e["id"] == endpoint["id"]][0]
        assert target["cve_count"] == 3
        assert target["critical_cve_count"] == 2


def test_remove_endpoint_also_removes_cves():
    """Menghapus endpoint juga menghapus semua CVE terkait."""
    fake = FakeRedis()
    with _patch_redis(fake):
        endpoint = add_endpoint("del-host", os="linux")
        add_cve(endpoint["id"], "CVE-2024-0001", "critical", "Critical 1")

        remove_endpoint(endpoint["id"])

        cves = get_cves(endpoint["id"])
        assert cves == []
