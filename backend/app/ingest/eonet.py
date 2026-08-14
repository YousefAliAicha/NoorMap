"""NASA EONET natural events (free, no API key)."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from .. import cache
from ..config import AppConfig
from ..geo import feature_collection, geometry_intersects_bbox, make_feature
from ..source_health import record as record_health
from . import fetch_json

logger = logging.getLogger(__name__)

EONET_URL = "https://eonet.gsfc.nasa.gov/api/v3/events"


CATEGORY_AR = {
    "wildfires": "حرائق غابات",
    "severeStorms": "عواصف شديدة",
    "volcanoes": "براكين",
    "floods": "فيضانات",
    "drought": "جفاف",
    "dustHaze": "غبار وضباب",
    "earthquakes": "زلازل",
    "landslides": "انهيارات أرضية",
    "snow": "ثلوج",
    "tempExtremes": "درجات حرارة متطرفة",
    "waterColor": "تغير لون المياه",
    "seaLakeIce": "جليد بحري",
}


def _severity_for_category(category_id: str) -> str:
    if category_id in {"severeStorms", "volcanoes", "earthquakes", "floods"}:
        return "warning"
    if category_id in {"wildfires", "tempExtremes", "landslides"}:
        return "watch"
    return "info"


def _latest_geometry(event: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    geometries = event.get("geometry") or []
    if not geometries:
        return None, None
    # Prefer the most recent geometry entry
    latest = geometries[-1]
    gtype = latest.get("type")
    coords = latest.get("coordinates")
    occurred = latest.get("date")
    if gtype == "Point" and isinstance(coords, list) and len(coords) >= 2:
        return {"type": "Point", "coordinates": [float(coords[0]), float(coords[1])]}, occurred
    if gtype == "Polygon":
        return {"type": "Polygon", "coordinates": coords}, occurred
    return None, occurred


async def refresh_events(cfg: AppConfig) -> dict[str, Any]:
    params = {"status": "open", "limit": 200}
    try:
        data = await fetch_json(EONET_URL, params=params)
    except Exception as exc:  # noqa: BLE001
        logger.exception("EONET fetch failed: %s", exc)
        record_health("events", ok=False, message=str(exc))
        cached = cache.get_json("events")
        if cached:
            return cached
        return feature_collection([])

    features: list[dict[str, Any]] = []
    for event in data.get("events") or []:
        categories = event.get("categories") or []
        cat_id = categories[0].get("id") if categories else "unknown"
        cat_title = categories[0].get("title") if categories else "Event"
        geom, occurred = _latest_geometry(event)
        if not geom or not geometry_intersects_bbox(geom, cfg.country.buffered_bbox):
            continue
        coords = geom.get("coordinates")
        if geom.get("type") == "Point":
            lon, lat = float(coords[0]), float(coords[1])
        else:
            # Use first ring vertex as representative point for map marker
            try:
                lon, lat = float(coords[0][0][0]), float(coords[0][0][1])
            except (TypeError, IndexError, ValueError):
                continue

        title = event.get("title") or cat_title
        features.append(
            make_feature(
                "event",
                lon,
                lat,
                severity=_severity_for_category(str(cat_id)),
                occurred_at=occurred,
                source="NASA EONET",
                title=title,
                title_ar=f"{CATEGORY_AR.get(str(cat_id), cat_title)} — {title}",
                props={
                    "category": cat_id,
                    "category_title": cat_title,
                    "eonet_id": event.get("id"),
                    "link": (event.get("link") or None),
                },
                geometry=geom if geom.get("type") == "Point" else {"type": "Point", "coordinates": [lon, lat]},
            )
        )

    result = feature_collection(features)
    cache.set_json("events", result)
    cfg.last_refresh["events"] = datetime.now(timezone.utc).isoformat()
    record_health("events", ok=True, message="ok", count=len(features))
    logger.info("EONET: %s events in region", len(features))
    return result
