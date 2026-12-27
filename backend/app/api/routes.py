import json
import logging
from typing import Any

from fastapi import APIRouter, Body

from app.redis_client import get_json, get_redis, LAYOUT_KEY, TOPOLOGY_KEY

log = logging.getLogger("netmap.api.routes")
router = APIRouter()


class LayoutItem(dict):
    """Posisi simpanan node: {node_id, x, y}."""


@router.get("/topology", response_model=dict[str, Any])
def get_topology() -> dict[str, Any]:
    """Kembalikan snapshot topologi terakhir dari Redis."""
    data = get_json(TOPOLOGY_KEY)
    if not data:
        return {"nodes": [], "edges": [], "updated_at": None}
    return data


@router.post("/layout")
def save_layout(layouts: list[dict[str, Any]] = Body(...)) -> dict[str, str]:
    """Simpan koordinat (x, y) node yang diatur user ke Redis."""
    redis = get_redis()
    current = get_json(LAYOUT_KEY) or {}
    if not isinstance(current, dict):
        current = {}
    for item in layouts:
        node_id = item.get("node_id")
        if node_id is None:
            continue
        current[node_id] = {"x": float(item.get("x", 0)), "y": float(item.get("y", 0))}
    redis.set(LAYOUT_KEY, json.dumps(current))
    return {"status": "ok"}


@router.post("/layout/reset")
def reset_layout() -> dict[str, str]:
    """Hapus koordinat tersimpan dan pemicu auto-layout ulang di frontend."""
    redis = get_redis()
    redis.delete(LAYOUT_KEY)
    return {"status": "reset"}
