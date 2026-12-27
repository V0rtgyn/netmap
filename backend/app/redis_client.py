import json
import os
from typing import Any

import redis

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

_client: redis.Redis | None = None


def get_redis() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.Redis.from_url(REDIS_URL, decode_responses=True)
    return _client


# Kunci Redis
TOPOLOGY_KEY = "netmap:topology"
LAYOUT_KEY = "netmap:layout"
COUNTERS_KEY = "netmap:counters"


def set_json(key: str, value: Any, expire: int | None = None) -> None:
    r = get_redis()
    payload = value if isinstance(value, str) else json.dumps(value, default=str)
    r.set(key, payload)
    if expire:
        r.expire(key, expire)


def get_json(key: str) -> Any:
    r = get_redis()
    raw = r.get(key)
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return raw
