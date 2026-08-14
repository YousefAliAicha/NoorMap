"""Open-Meteo weather current + forecast (free, no API key for non-commercial)."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from .. import cache
from ..config import AppConfig
from ..geo import grid_points
from ..source_health import record as record_health
from . import fetch_json

logger = logging.getLogger(__name__)

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


async def _fetch_point(lat: float, lon: float) -> dict[str, Any] | None:
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m,wind_gusts_10m",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,wind_speed_10m_max,weather_code",
        "timezone": "auto",
        "forecast_days": 7,
    }
    try:
        data = await fetch_json(FORECAST_URL, params=params, timeout=30.0)
        return data
    except Exception as exc:  # noqa: BLE001
        logger.debug("Open-Meteo point failed (%.2f, %.2f): %s", lon, lat, exc)
        return None


async def refresh_weather(cfg: AppConfig) -> dict[str, Any]:
    # Use country bbox (not buffered) for weather grid; denser for small countries
    west, south, east, north = cfg.country.bbox
    span = max(east - west, north - south)
    step = 1.5 if span > 8 else 1.0 if span > 3 else 0.75
    points = grid_points(cfg.country.bbox, step=step)

    # Always include country center
    center_lon, center_lat = cfg.country.center
    if (center_lon, center_lat) not in points:
        points.insert(0, (center_lon, center_lat))

    # Limit concurrent requests for free tier politeness
    sem = asyncio.Semaphore(4)

    async def guarded(lon: float, lat: float) -> dict[str, Any] | None:
        async with sem:
            raw = await _fetch_point(lat, lon)
            if not raw:
                return None
            current = raw.get("current") or {}
            daily = raw.get("daily") or {}
            return {
                "lon": lon,
                "lat": lat,
                "current": {
                    "temperature_c": current.get("temperature_2m"),
                    "humidity": current.get("relative_humidity_2m"),
                    "precipitation_mm": current.get("precipitation"),
                    "weather_code": current.get("weather_code"),
                    "wind_kmh": current.get("wind_speed_10m"),
                    "gust_kmh": current.get("wind_gusts_10m"),
                    "time": current.get("time"),
                },
                "daily": {
                    "time": daily.get("time") or [],
                    "temp_max": daily.get("temperature_2m_max") or [],
                    "temp_min": daily.get("temperature_2m_min") or [],
                    "precip_sum": daily.get("precipitation_sum") or [],
                    "precip_prob_max": daily.get("precipitation_probability_max") or [],
                    "wind_max": daily.get("wind_speed_10m_max") or [],
                    "weather_code": daily.get("weather_code") or [],
                },
            }

    results = await asyncio.gather(*(guarded(lon, lat) for lon, lat in points))
    cells = [r for r in results if r]

    if not cells:
        cached = cache.get_json("weather")
        record_health("weather", ok=False, message="no cells returned")
        if cached:
            return cached
        payload = {
            "country": cfg.country.name,
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "cells": [],
            "summary": {},
        }
        cache.set_json("weather", payload)
        return payload

    # National summary from center-ish cell or average
    temps = [c["current"]["temperature_c"] for c in cells if c["current"].get("temperature_c") is not None]
    winds = [c["current"]["wind_kmh"] for c in cells if c["current"].get("wind_kmh") is not None]
    hums = [c["current"]["humidity"] for c in cells if c["current"].get("humidity") is not None]
    summary = {
        "temp_avg_c": round(sum(temps) / len(temps), 1) if temps else None,
        "temp_max_c": round(max(temps), 1) if temps else None,
        "temp_min_c": round(min(temps), 1) if temps else None,
        "wind_avg_kmh": round(sum(winds) / len(winds), 1) if winds else None,
        "humidity_avg": round(sum(hums) / len(hums), 1) if hums else None,
        "sample_points": len(cells),
    }

    # Representative 7-day from nearest-to-center cell
    def dist(c: dict[str, Any]) -> float:
        return (c["lon"] - center_lon) ** 2 + (c["lat"] - center_lat) ** 2

    center_cell = min(cells, key=dist)

    payload = {
        "country": cfg.country.name,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "summary": summary,
        "forecast": center_cell["daily"],
        "center": center_cell["current"],
        "cells": cells,
    }
    cache.set_json("weather", payload)
    cfg.last_refresh["weather"] = datetime.now(timezone.utc).isoformat()
    record_health("weather", ok=True, message="ok", count=len(cells))
    logger.info("Open-Meteo: %s weather cells", len(cells))
    return payload
