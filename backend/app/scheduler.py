"""Background refresh scheduler."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from . import cache
from .ingest import air_quality, eonet, firms, open_meteo, usgs
from .risk.engine import compute_risk_and_alerts
from .source_health import record as record_health

if TYPE_CHECKING:
    from .config import AppConfig

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()
_refresh_lock = asyncio.Lock()


async def refresh_all(cfg: "AppConfig", *, which: str | None = None) -> None:
    async with _refresh_lock:
        try:
            if which in (None, "earthquakes"):
                await usgs.refresh_earthquakes(cfg)
            if which in (None, "events"):
                await eonet.refresh_events(cfg)
            if which in (None, "fires"):
                await firms.refresh_fires(cfg)
            if which in (None, "weather"):
                await open_meteo.refresh_weather(cfg)
            if which in (None, "air_quality"):
                await air_quality.refresh_air_quality(cfg)
            compute_risk_and_alerts(cfg)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Refresh failed (which=%s)", which)
            record_health(which or "risk", ok=False, message=str(exc))


async def archive_nightly_brief(cfg: "AppConfig") -> None:
    """Snapshot the national daily brief for historical ops review."""
    try:
        # Refresh risk/brief once before archiving so the snapshot is fresh
        compute_risk_and_alerts(cfg)
        brief = cache.get_json("brief") or {}
        day = cache.archive_brief(brief)
        logger.info("Archived nightly brief for %s", day)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Nightly brief archive failed: %s", exc)


def start_scheduler(cfg: "AppConfig") -> AsyncIOScheduler:
    scheduler.add_job(
        refresh_all,
        "interval",
        minutes=cfg.refresh.earthquakes,
        args=[cfg],
        kwargs={"which": "earthquakes"},
        id="earthquakes",
        replace_existing=True,
    )
    scheduler.add_job(
        refresh_all,
        "interval",
        minutes=cfg.refresh.events,
        args=[cfg],
        kwargs={"which": "events"},
        id="events",
        replace_existing=True,
    )
    scheduler.add_job(
        refresh_all,
        "interval",
        minutes=cfg.refresh.fires,
        args=[cfg],
        kwargs={"which": "fires"},
        id="fires",
        replace_existing=True,
    )
    scheduler.add_job(
        refresh_all,
        "interval",
        minutes=cfg.refresh.weather,
        args=[cfg],
        kwargs={"which": "weather"},
        id="weather",
        replace_existing=True,
    )
    scheduler.add_job(
        refresh_all,
        "interval",
        minutes=cfg.refresh.air_quality,
        args=[cfg],
        kwargs={"which": "air_quality"},
        id="air_quality",
        replace_existing=True,
    )
    # Night briefing around 21:05 Asia/Damascus (UTC+3 ≈ 18:05 UTC)
    scheduler.add_job(
        archive_nightly_brief,
        "cron",
        hour=18,
        minute=5,
        args=[cfg],
        id="nightly_brief",
        replace_existing=True,
    )
    scheduler.start()
    logger.info(
        "Scheduler started (quakes=%sm events=%sm fires=%sm weather=%sm aq=%sm + nightly brief)",
        cfg.refresh.earthquakes,
        cfg.refresh.events,
        cfg.refresh.fires,
        cfg.refresh.weather,
        cfg.refresh.air_quality,
    )
    return scheduler
