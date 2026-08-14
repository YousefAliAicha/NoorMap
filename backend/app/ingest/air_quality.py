"""Open-Meteo air quality + dust (free, no API key for non-commercial)."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from .. import cache
from ..config import AppConfig
from ..regions import load_region_pack, locate_point
from ..source_health import record as record_health
from . import fetch_json

logger = logging.getLogger(__name__)

AQ_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"


async def _fetch_aq(lat: float, lon: float) -> dict[str, Any] | None:
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "european_aqi,pm10,pm2_5,dust,aerosol_optical_depth",
        "timezone": "auto",
    }
    try:
        return await fetch_json(AQ_URL, params=params, timeout=30.0)
    except Exception as exc:  # noqa: BLE001
        logger.debug("Air quality point failed (%.2f, %.2f): %s", lon, lat, exc)
        return None


async def refresh_air_quality(cfg: AppConfig) -> dict[str, Any]:
    points: list[tuple[float, float, str | None, str | None, str | None]] = []
    # Sample at governorate / region centers for localization
    pack = load_region_pack(cfg.country.iso_a3)
    if pack:
        for region in pack.get("regions") or []:
            lon, lat = region["center"]
            points.append((float(lon), float(lat), region.get("id"), region.get("name"), region.get("name_ar")))
    # Always include national center
    clon, clat = cfg.country.center
    points.insert(0, (float(clon), float(clat), None, cfg.country.name, cfg.country.name_ar))

    # Cap requests
    points = points[:16]
    sem = asyncio.Semaphore(4)

    async def guarded(item: tuple[float, float, str | None, str | None, str | None]) -> dict[str, Any] | None:
        lon, lat, region_id, region, region_ar = item
        async with sem:
            raw = await _fetch_aq(lat, lon)
            if not raw:
                return None
            cur = raw.get("current") or {}
            place = locate_point(cfg, lon, lat)
            return {
                "lon": lon,
                "lat": lat,
                "region_id": region_id or place.get("region_id"),
                "region": region or place.get("region"),
                "region_ar": region_ar or place.get("region_ar"),
                "label": place.get("label"),
                "label_ar": place.get("label_ar"),
                "current": {
                    "european_aqi": cur.get("european_aqi"),
                    "pm10": cur.get("pm10"),
                    "pm2_5": cur.get("pm2_5"),
                    "dust": cur.get("dust"),
                    "aod": cur.get("aerosol_optical_depth"),
                    "time": cur.get("time"),
                },
            }

    results = await asyncio.gather(*(guarded(p) for p in points))
    cells = [r for r in results if r]

    if not cells:
        cached = cache.get_json("air_quality")
        if cached:
            return cached
        payload = {"updated_at": datetime.now(timezone.utc).isoformat(), "cells": [], "summary": {}}
        cache.set_json("air_quality", payload)
        return payload

    aqis = [c["current"]["european_aqi"] for c in cells if c["current"].get("european_aqi") is not None]
    dusts = [c["current"]["dust"] for c in cells if c["current"].get("dust") is not None]
    summary = {
        "aqi_max": max(aqis) if aqis else None,
        "aqi_avg": round(sum(aqis) / len(aqis), 1) if aqis else None,
        "dust_max": max(dusts) if dusts else None,
        "dust_avg": round(sum(dusts) / len(dusts), 1) if dusts else None,
        "sample_points": len(cells),
    }
    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "summary": summary,
        "cells": cells,
    }
    cache.set_json("air_quality", payload)
    cfg.last_refresh["air_quality"] = datetime.now(timezone.utc).isoformat()
    record_health("air_quality", ok=True, message="ok", count=len(cells))
    logger.info("Air quality: %s cells (max AQI=%s dust=%s)", len(cells), summary.get("aqi_max"), summary.get("dust_max"))
    return payload
