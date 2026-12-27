import asyncio
import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import routes, websocket
from app.collectors.mock import MockCollector
from app.collectors.mikrotik import MikroTikCollector
from app.collectors.proxmox import ProxmoxCollector
from app.config import settings
from app.engine.correlator import GraphBuilder
from app.engine.metrics import MetricsCalculator
from app.redis_client import get_redis, set_json, TOPOLOGY_KEY

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("netmap")

poll_task: asyncio.Task | None = None


async def poll_loop() -> None:
    """Loop polling utama. Kumpulkan data, bangun graf, hitung metrik, simpan & broadcast."""
    mock = MockCollector()
    proxmox = ProxmoxCollector()
    mikrotik = MikroTikCollector()
    builder = GraphBuilder()
    metrics = MetricsCalculator()
    redis = get_redis()
    prev_counters: dict[str, dict[str, int]] = {}

    while True:
        try:
            # 1. Kumpulkan data dari semua sumber
            if settings.mock_mode:
                raw = await mock.collect()
            else:
                p = await proxmox.collect()
                m = await mikrotik.collect()
                raw = {"proxmox": p, "mikrotik": m}

            # 2. Korelasi menjadi topologi
            topology = builder.build(raw)

            # 3. Hitung throughput & status link
            topology = metrics.calculate(topology, prev_counters)
            prev_counters = metrics.last_counters

            # 4. Simpan snapshot ke Redis
            payload = topology.model_dump_json()
            set_json(TOPOLOGY_KEY, payload, expire=300)

            # 5. Broadcast ke semua klien WebSocket
            await websocket.broadcast(payload)

        except Exception:  # polling loop harus selalu hidup
            log.exception("Polling loop error")

        await asyncio.sleep(settings.poll_interval)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global poll_task
    poll_task = asyncio.create_task(poll_loop())
    log.info("Polling loop dimulai (mock_mode=%s)", settings.mock_mode)
    yield
    if poll_task:
        poll_task.cancel()
        log.info("Polling loop dihentikan")


app = FastAPI(lifespan=lifespan, title="NetMap Realtime", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(routes.router, prefix="/api")
app.include_router(websocket.router)


@app.get("/health")
def health():
    return {"status": "ok", "mock_mode": settings.mock_mode}
