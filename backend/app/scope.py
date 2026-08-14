"""Filter cached national data down to a governorate / region."""

from __future__ import annotations

from typing import Any

from . import cache
from .config import AppConfig
from .geo import feature_collection
from .regions import get_region, point_in_region, point_near_region
from .risk.engine import _count_by_severity, build_brief


def _near(lon: float | None, lat: float | None, cfg: AppConfig, region: dict[str, Any]) -> bool:
    if lon is None or lat is None:
        return False
    return point_in_region(float(lon), float(lat), cfg, region)


def filter_alerts(
    alerts: list[dict[str, Any]], region_id: str, region: dict[str, Any], cfg: AppConfig
) -> list[dict[str, Any]]:
    out = []
    for a in alerts:
        if a.get("region_id") == region_id:
            out.append(a)
            continue
        if _near(a.get("lon"), a.get("lat"), cfg, region):
            out.append(a)
    return out


def filter_feature_collection(
    fc: dict[str, Any], region: dict[str, Any], cfg: AppConfig
) -> dict[str, Any]:
    feats = []
    for f in fc.get("features") or []:
        coords = (f.get("geometry") or {}).get("coordinates") or []
        if len(coords) < 2:
            continue
        props = f.get("properties") or {}
        detail = props.get("props") or {}
        if detail.get("region_id") == region.get("id") or props.get("region_id") == region.get("id"):
            feats.append(f)
            continue
        if point_in_region(float(coords[0]), float(coords[1]), cfg, region):
            feats.append(f)
    return feature_collection(feats)


def filter_weather(weather: dict[str, Any], region: dict[str, Any], cfg: AppConfig) -> dict[str, Any]:
    cells = []
    for cell in weather.get("cells") or []:
        if point_in_region(float(cell["lon"]), float(cell["lat"]), cfg, region):
            cells.append(cell)
    if not cells:
        for cell in weather.get("cells") or []:
            if point_near_region(float(cell["lon"]), float(cell["lat"]), region):
                cells.append(cell)
    if not cells:
        clon, clat = region["center"]
        all_cells = weather.get("cells") or []
        if all_cells:
            nearest = min(
                all_cells,
                key=lambda c: (float(c["lon"]) - float(clon)) ** 2
                + (float(c["lat"]) - float(clat)) ** 2,
            )
            cells = [nearest]
    temps = [
        c["current"]["temperature_c"]
        for c in cells
        if c.get("current", {}).get("temperature_c") is not None
    ]
    winds = [
        c["current"]["wind_kmh"] for c in cells if c.get("current", {}).get("wind_kmh") is not None
    ]
    hums = [
        c["current"]["humidity"] for c in cells if c.get("current", {}).get("humidity") is not None
    ]
    center_cell = cells[0] if cells else {}
    return {
        **weather,
        "cells": cells,
        "center": (center_cell.get("current") or {}),
        "forecast": (center_cell.get("daily") or weather.get("forecast") or {}),
        "summary": {
            "temp_avg_c": round(sum(temps) / len(temps), 1) if temps else None,
            "temp_max_c": round(max(temps), 1) if temps else None,
            "temp_min_c": round(min(temps), 1) if temps else None,
            "wind_avg_kmh": round(sum(winds) / len(winds), 1) if winds else None,
            "humidity_avg": round(sum(hums) / len(hums), 1) if hums else None,
            "sample_points": len(cells),
        },
        "region_id": region.get("id"),
    }


def filter_air_quality(aq: dict[str, Any], region: dict[str, Any], cfg: AppConfig) -> dict[str, Any]:
    cells = [c for c in (aq.get("cells") or []) if c.get("region_id") == region.get("id")]
    if not cells:
        cells = [
            c
            for c in (aq.get("cells") or [])
            if point_in_region(float(c["lon"]), float(c["lat"]), cfg, region)
        ]
    aqis = [
        c["current"]["european_aqi"]
        for c in cells
        if c.get("current", {}).get("european_aqi") is not None
    ]
    dusts = [c["current"]["dust"] for c in cells if c.get("current", {}).get("dust") is not None]
    return {
        **aq,
        "cells": cells,
        "summary": {
            "aqi_max": max(aqis) if aqis else None,
            "aqi_avg": round(sum(aqis) / len(aqis), 1) if aqis else None,
            "dust_max": max(dusts) if dusts else None,
            "dust_avg": round(sum(dusts) / len(dusts), 1) if dusts else None,
            "sample_points": len(cells),
        },
        "region_id": region.get("id"),
    }


def scoped_payload(cfg: AppConfig, region_id: str | None) -> dict[str, Any] | None:
    """Return filtered alerts/brief/weather/aq for a region, or None if national."""
    if not region_id:
        return None
    region = get_region(cfg, region_id)
    if not region:
        return None

    alerts_data = cache.get_json("alerts") or {"alerts": []}
    alerts = filter_alerts(alerts_data.get("alerts") or [], region_id, region, cfg)
    weather = filter_weather(cache.get_json("weather") or {}, region, cfg)
    fires = filter_feature_collection(cache.get_json("fires") or feature_collection([]), region, cfg)
    quakes = filter_feature_collection(
        cache.get_json("earthquakes") or feature_collection([]), region, cfg
    )
    events = filter_feature_collection(
        cache.get_json("events") or feature_collection([]), region, cfg
    )
    aq = filter_air_quality(cache.get_json("air_quality") or {}, region, cfg)
    brief = build_brief(cfg, weather, fires, quakes, events, alerts, aq, region=region)

    return {
        "region": region,
        "alerts": {
            "alerts": alerts,
            "updated_at": alerts_data.get("updated_at"),
            "counts": _count_by_severity(alerts),
        },
        "brief": brief,
        "weather": weather,
        "air_quality": aq,
        "fires": fires,
        "quakes": quakes,
        "events": events,
    }
