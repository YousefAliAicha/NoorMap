"""Merged USGS + EMSC earthquake ingest (both free, no API key)."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from .. import cache
from ..config import AppConfig
from ..geo import feature_collection, make_feature, point_in_bbox
from ..source_health import record as record_health
from . import fetch_json

logger = logging.getLogger(__name__)

USGS_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"
EMSC_URL = "https://www.seismicportal.eu/fdsnws/event/1/query"


def _severity(mag: float | None) -> str:
    if mag is None:
        return "info"
    if mag >= 6.0:
        return "critical"
    if mag >= 5.0:
        return "warning"
    if mag >= 4.0:
        return "watch"
    return "info"


def _parse_mag(raw: Any) -> float | None:
    try:
        return float(raw) if raw is not None else None
    except (TypeError, ValueError):
        return None


async def _fetch_usgs(cfg: AppConfig, start: str) -> list[dict[str, Any]]:
    west, south, east, north = cfg.country.buffered_bbox
    params = {
        "format": "geojson",
        "starttime": start,
        "minmagnitude": 2.5,
        "minlatitude": south,
        "maxlatitude": north,
        "minlongitude": west,
        "maxlongitude": east,
        "orderby": "time",
        "limit": 200,
    }
    data = await fetch_json(USGS_URL, params=params)
    out: list[dict[str, Any]] = []
    for feat in data.get("features") or []:
        props = feat.get("properties") or {}
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") or []
        if len(coords) < 2:
            continue
        lon, lat = float(coords[0]), float(coords[1])
        if not point_in_bbox(lon, lat, cfg.country.buffered_bbox):
            continue
        mag_f = _parse_mag(props.get("mag"))
        place = props.get("place") or "Earthquake"
        time_ms = props.get("time")
        occurred = None
        if isinstance(time_ms, (int, float)):
            occurred = datetime.fromtimestamp(time_ms / 1000, tz=timezone.utc).isoformat()
        out.append(
            make_feature(
                "quake",
                lon,
                lat,
                severity=_severity(mag_f),
                occurred_at=occurred,
                source="USGS",
                title=f"M{mag_f:.1f} — {place}" if mag_f is not None else place,
                title_ar=f"زلزال بقوة {mag_f:.1f} — {place}" if mag_f is not None else place,
                props={
                    "magnitude": mag_f,
                    "place": place,
                    "depth_km": float(coords[2]) if len(coords) > 2 else None,
                    "url": props.get("url"),
                    "event_id": feat.get("id"),
                    "provider": "USGS",
                },
            )
        )
    return out


async def _fetch_emsc(cfg: AppConfig, start: str) -> list[dict[str, Any]]:
    west, south, east, north = cfg.country.buffered_bbox
    params = {
        "format": "json",
        "start": start,
        "minmag": 2.5,
        "minlat": south,
        "maxlat": north,
        "minlon": west,
        "maxlon": east,
        "orderby": "time",
        "limit": 200,
    }
    data = await fetch_json(EMSC_URL, params=params, timeout=60.0)
    # EMSC may return a FeatureCollection or a list
    features = data.get("features") if isinstance(data, dict) else data
    if not isinstance(features, list):
        features = []

    out: list[dict[str, Any]] = []
    for feat in features:
        if not isinstance(feat, dict):
            continue
        props = feat.get("properties") or {}
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") or []
        # Some EMSC payloads put lon/lat on properties
        if len(coords) < 2:
            try:
                lon = float(props.get("lon") or props.get("longitude"))
                lat = float(props.get("lat") or props.get("latitude"))
            except (TypeError, ValueError):
                continue
        else:
            lon, lat = float(coords[0]), float(coords[1])
        if not point_in_bbox(lon, lat, cfg.country.buffered_bbox):
            continue
        mag_f = _parse_mag(props.get("mag") or props.get("magnitude"))
        place = (
            props.get("flynn_region")
            or props.get("place")
            or props.get("region")
            or "Earthquake"
        )
        occurred = props.get("time") or props.get("lastupdate")
        if isinstance(occurred, (int, float)):
            # EMSC sometimes uses ms epoch
            if occurred > 1e12:
                occurred = datetime.fromtimestamp(occurred / 1000, tz=timezone.utc).isoformat()
            else:
                occurred = datetime.fromtimestamp(occurred, tz=timezone.utc).isoformat()
        depth = None
        if len(coords) > 2:
            try:
                depth = float(coords[2])
            except (TypeError, ValueError):
                depth = None
        if depth is None:
            depth = _parse_mag(props.get("depth"))

        out.append(
            make_feature(
                "quake",
                lon,
                lat,
                severity=_severity(mag_f),
                occurred_at=str(occurred) if occurred else None,
                source="EMSC",
                title=f"M{mag_f:.1f} — {place}" if mag_f is not None else str(place),
                title_ar=f"زلزال بقوة {mag_f:.1f} — {place}" if mag_f is not None else str(place),
                props={
                    "magnitude": mag_f,
                    "place": place,
                    "depth_km": depth,
                    "url": props.get("url") or props.get("unid"),
                    "event_id": feat.get("id") or props.get("unid") or props.get("eventid"),
                    "provider": "EMSC",
                },
            )
        )
    return out


def _dedupe_quakes(features: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Merge near-duplicate events from USGS/EMSC (same cell + similar mag/time)."""
    buckets: dict[str, dict[str, Any]] = {}
    for feat in features:
        props = feat.get("properties") or {}
        detail = props.get("props") or {}
        coords = (feat.get("geometry") or {}).get("coordinates") or [0, 0]
        mag = detail.get("magnitude")
        occurred = props.get("occurred_at") or ""
        # Hour bucket + 0.15° cell
        hour = occurred[:13] if isinstance(occurred, str) and len(occurred) >= 13 else "unknown"
        key = f"{round(float(coords[0]) / 0.15)}_{round(float(coords[1]) / 0.15)}_{hour}_{None if mag is None else round(float(mag), 1)}"
        prev = buckets.get(key)
        if not prev:
            buckets[key] = feat
            continue
        prev_detail = (prev.get("properties") or {}).get("props") or {}
        # Prefer higher magnitude; on tie prefer EMSC for regional catalog
        prev_mag = prev_detail.get("magnitude") or 0
        new_mag = mag or 0
        if new_mag > prev_mag:
            buckets[key] = feat
        elif new_mag == prev_mag and detail.get("provider") == "EMSC":
            buckets[key] = feat
    return list(buckets.values())


async def refresh_earthquakes(cfg: AppConfig) -> dict[str, Any]:
    start = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")
    usgs_feats: list[dict[str, Any]] = []
    emsc_feats: list[dict[str, Any]] = []

    try:
        usgs_feats = await _fetch_usgs(cfg, start)
        logger.info("USGS: %s earthquakes", len(usgs_feats))
    except Exception as exc:  # noqa: BLE001
        logger.exception("USGS fetch failed: %s", exc)
        record_health("earthquakes", ok=False, message=f"USGS: {exc}")

    try:
        emsc_feats = await _fetch_emsc(cfg, start)
        logger.info("EMSC: %s earthquakes", len(emsc_feats))
    except Exception as exc:  # noqa: BLE001
        logger.exception("EMSC fetch failed: %s", exc)
        if not usgs_feats:
            record_health("earthquakes", ok=False, message=f"EMSC: {exc}")

    if not usgs_feats and not emsc_feats:
        cached = cache.get_json("earthquakes")
        if cached:
            return cached
        return feature_collection([])

    merged = _dedupe_quakes(usgs_feats + emsc_feats)
    result = feature_collection(merged)
    cache.set_json("earthquakes", result)
    cfg.last_refresh["earthquakes"] = datetime.now(timezone.utc).isoformat()
    record_health(
        "earthquakes",
        ok=True,
        message=f"USGS={len(usgs_feats)} EMSC={len(emsc_feats)}",
        count=len(merged),
    )
    logger.info("Quakes merged: %s unique events (USGS=%s EMSC=%s)", len(merged), len(usgs_feats), len(emsc_feats))
    return result
