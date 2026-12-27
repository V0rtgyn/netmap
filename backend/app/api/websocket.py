import logging
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.redis_client import get_json, get_redis, TOPOLOGY_KEY

log = logging.getLogger("netmap.api.websocket")
router = APIRouter()


class ConnectionManager:
    def __init__(self) -> None:
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.active.append(ws)
        # Kirim snapshot terbaru saat klien baru terhubung
        try:
            redis = get_redis()
            data = get_json(TOPOLOGY_KEY)
            if data:
                import json

                await ws.send_text(json.dumps(data))
        except Exception:
            log.exception("Gagal kirim snapshot awal ke klien WebSocket")

    def disconnect(self, ws: WebSocket) -> None:
        if ws in self.active:
            self.active.remove(ws)

    async def broadcast(self, message: str) -> None:
        dead: list[WebSocket] = []
        for ws in self.active:
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


manager = ConnectionManager()


@router.websocket("/ws/topology")
async def ws_topology(ws: WebSocket) -> None:
    await manager.connect(ws)
    try:
        while True:
            # Biarkan koneksi terbuka; abaikan pesan dari klien
            await ws.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(ws)


async def broadcast(message: str) -> None:
    await manager.broadcast(message)
