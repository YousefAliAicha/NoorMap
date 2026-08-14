"""Noormap FastAPI entrypoint."""

from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import cache, config
from .api.routes import router
from .scheduler import refresh_all, start_scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("noormap")

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    cfg = config.load_config()
    config.settings = cfg
    cache.init_db()
    logger.info(
        "Noormap starting for %s (%s) bbox=%s",
        cfg.country.name,
        cfg.country.iso_a3,
        cfg.country.bbox,
    )
    # Initial refresh in background so /health and UI come up quickly
    asyncio.create_task(refresh_all(cfg))
    start_scheduler(cfg)
    yield
    from .scheduler import scheduler

    if scheduler.running:
        scheduler.shutdown(wait=False)


app = FastAPI(
    title="Noormap",
    description="Country-configurable natural disaster and weather map",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)

if FRONTEND.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND), name="static")


@app.get("/")
async def index():
    index_path = FRONTEND / "index.html"
    return FileResponse(index_path)


@app.get("/sw.js")
async def service_worker():
    """Serve SW from origin root so its scope covers the whole app."""
    path = FRONTEND / "sw.js"
    return FileResponse(
        path,
        media_type="application/javascript",
        headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"},
    )


@app.get("/manifest.webmanifest")
async def web_manifest():
    path = FRONTEND / "manifest.webmanifest"
    return FileResponse(path, media_type="application/manifest+json")


@app.get("/print")
async def print_brief():
    path = FRONTEND / "print.html"
    return FileResponse(path)


@app.get("/health")
async def health():
    cfg = config.get_settings()
    return {
        "status": "ok",
        "country": cfg.country.name,
        "last_refresh": cfg.last_refresh,
    }


def run() -> None:
    import uvicorn

    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("backend.app.main:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    run()
