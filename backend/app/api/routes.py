"""HTTP API routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from .. import cache
from ..config import get_settings
from ..geo import feature_collection
from ..regions import enrich_alert_tips, enrich_alerts_payload, regions_geojson
from ..scope import scoped_payload
from ..source_health import snapshot as source_health_snapshot
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api")


def _alerts_response(payload: dict[str, Any] | None) -> dict[str, Any]:
    return enrich_alerts_payload(payload)

class CitizenReportIn(BaseModel):
    kind: str = Field(default="smoke", max_length=40)
    note: str = Field(default="", max_length=500)
    lon: float
    lat: float
    region_id: str | None = None
    id: str | None = None


@router.get("/config")
def api_config() -> dict[str, Any]:
    cfg = get_settings()
    return {
        "country": cfg.country.name,
        "country_ar": cfg.country.name_ar,
        "iso_a2": cfg.country.iso_a2,
        "iso_a3": cfg.country.iso_a3,
        "bbox": cfg.country.bbox,
        "buffered_bbox": cfg.country.buffered_bbox,
        "center": cfg.country.center,
        "languages": cfg.languages,
        "neighbor_buffer_deg": cfg.neighbor_buffer_deg,
        "last_refresh": cfg.last_refresh,
        "firms_configured": bool(cfg.firms_map_key),
        "brand": "Noormap",
        "has_regions": True,
    }


@router.get("/boundary")
def api_boundary() -> dict[str, Any]:
    cfg = get_settings()
    return cfg.country.boundary or feature_collection([])


@router.get("/regions")
def api_regions() -> dict[str, Any]:
    return regions_geojson(get_settings())


@router.get("/hazards")
def api_hazards(
    types: str = Query(default="fire,quake,event", description="Comma-separated: fire,quake,event"),
    region: str | None = Query(default=None, description="Governorate / region id"),
    hours: int | None = Query(default=None, ge=1, le=168, description="Only events from the last N hours"),
) -> dict[str, Any]:
    wanted = {t.strip().lower() for t in types.split(",") if t.strip()}
    scoped = scoped_payload(get_settings(), region) if region else None
    features: list[dict[str, Any]] = []
    mapping = {
        "fire": "fires",
        "quake": "earthquakes",
        "event": "events",
    }
    for key, cache_key in mapping.items():
        if key not in wanted:
            continue
        if scoped:
            data = scoped.get({"fire": "fires", "quake": "quakes", "event": "events"}[key]) or feature_collection([])
        else:
            data = cache.get_json(cache_key) or feature_collection([])
        features.extend(data.get("features") or [])

    if hours:
        from datetime import datetime, timedelta, timezone

        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        kept = []
        for feat in features:
            props = feat.get("properties") or {}
            occurred = props.get("occurred_at")
            if not occurred:
                kept.append(feat)
                continue
            try:
                ts = datetime.fromisoformat(str(occurred).replace("Z", "+00:00"))
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=timezone.utc)
                if ts >= cutoff:
                    kept.append(feat)
            except ValueError:
                kept.append(feat)
        features = kept

    return feature_collection(features)


@router.get("/weather")
def api_weather(region: str | None = Query(default=None)) -> dict[str, Any]:
    scoped = scoped_payload(get_settings(), region) if region else None
    if scoped:
        return scoped["weather"]
    return cache.get_json("weather") or {
        "country": get_settings().country.name,
        "summary": {},
        "forecast": {},
        "cells": [],
        "center": {},
    }


@router.get("/air-quality")
def api_air_quality(region: str | None = Query(default=None)) -> dict[str, Any]:
    scoped = scoped_payload(get_settings(), region) if region else None
    if scoped:
        return scoped["air_quality"]
    return cache.get_json("air_quality") or {"cells": [], "summary": {}}


@router.get("/risk")
def api_risk() -> dict[str, Any]:
    return cache.get_json("risk") or feature_collection([])


@router.get("/alerts")
def api_alerts(region: str | None = Query(default=None)) -> dict[str, Any]:
    scoped = scoped_payload(get_settings(), region) if region else None
    if scoped:
        return _alerts_response(scoped["alerts"])
    data = cache.get_json("alerts")
    return _alerts_response(data)


@router.get("/brief")
def api_brief(region: str | None = Query(default=None)) -> dict[str, Any]:
    scoped = scoped_payload(get_settings(), region) if region else None
    if scoped:
        return scoped["brief"]
    data = cache.get_json("brief")
    if data:
        return data
    cfg = get_settings()
    return {
        "updated_at": None,
        "country": cfg.country.name,
        "country_ar": cfg.country.name_ar,
        "status_level": "ok",
        "status_en": f"Loading conditions for {cfg.country.name}…",
        "status_ar": f"جاري تحميل أوضاع {cfg.country.name_ar}…",
        "status_ar_sy": f"عم نحمّل أوضاع {cfg.country.name_ar}…",
        "summary_en": [],
        "summary_ar": [],
        "summary_ar_sy": [],
        "counts": {},
        "weather": {},
        "air_quality": {},
        "sources": cfg.last_refresh,
        "empty": {"fires": True, "quakes": True, "events": True, "alerts": True},
    }


@router.get("/alert-history")
def api_alert_history(
    days: int = Query(default=7, ge=1, le=30),
    region: str | None = Query(default=None),
) -> dict[str, Any]:
    items = [enrich_alert_tips(item) for item in cache.get_alert_history(days=days, region_id=region)]
    return {"days": days, "region": region, "count": len(items), "items": items}


@router.get("/sources")
def api_sources() -> dict[str, Any]:
    return source_health_snapshot()


@router.get("/brief-archive")
def api_brief_archive(days: int = Query(default=14, ge=1, le=60)) -> dict[str, Any]:
    items = cache.list_brief_archive(days=days)
    return {"count": len(items), "items": items}


@router.get("/reports")
def api_reports() -> dict[str, Any]:
    items = cache.list_citizen_reports()
    return {"count": len(items), "reports": items}


@router.post("/reports")
def api_create_report(body: CitizenReportIn) -> dict[str, Any]:
    report = cache.add_citizen_report(body.model_dump())
    return {"ok": True, "report": report}


@router.get("/health")
def api_health() -> dict[str, Any]:
    cfg = get_settings()
    return {
        "status": "ok",
        "country": cfg.country.name,
        "last_refresh": cfg.last_refresh,
        "sources": source_health_snapshot().get("sources"),
    }
