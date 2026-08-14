"""NASA FIRMS active fire detections (free MAP_KEY)."""

from __future__ import annotations

import csv
import io
import logging
from datetime import datetime, timezone
from typing import Any

from .. import cache
from ..config import AppConfig
from ..geo import feature_collection, make_feature, point_in_bbox
from ..source_health import record as record_health
from . import fetch_text

logger = logging.getLogger(__name__)

# Area API: west,south,east,north ; day range 1-10 depending on source
FIRMS_AREA_TMPL = (
    "https://firms.modaps.eosdis.nasa.gov/api/area/csv/"
    "{key}/{source}/{west},{south},{east},{north}/{days}"
)


def _severity(confidence: str | float | None, frp: float | None) -> str:
    conf_val = 0.0
    if isinstance(confidence, (int, float)):
        conf_val = float(confidence)
    elif isinstance(confidence, str):
        mapping = {"l": 20, "n": 50, "h": 80, "low": 20, "nominal": 50, "high": 80}
        key = confidence.lower().strip()
        if key in mapping:
            conf_val = float(mapping[key])
        else:
            try:
                conf_val = float(confidence)
            except ValueError:
                conf_val = 0.0
    frp_val = frp or 0.0
    if conf_val >= 80 or frp_val >= 50:
        return "warning"
    if conf_val >= 50 or frp_val >= 15:
        return "watch"
    return "info"


async def refresh_fires(cfg: AppConfig) -> dict[str, Any]:
    if not cfg.firms_map_key:
        logger.warning("FIRMS_MAP_KEY not set — fire layer will be empty")
        empty = feature_collection([])
        empty["meta"] = {"warning": "FIRMS_MAP_KEY not configured"}
        cache.set_json("fires", empty)
        cfg.last_refresh["fires"] = datetime.now(timezone.utc).isoformat()
        record_health("fires", ok=False, message="FIRMS_MAP_KEY not configured", count=0)
        return empty

    west, south, east, north = cfg.country.buffered_bbox
    # VIIRS_SNPP_NRT is widely available; 2-day window balances freshness vs quota
    url = FIRMS_AREA_TMPL.format(
        key=cfg.firms_map_key,
        source="VIIRS_SNPP_NRT",
        west=round(west, 4),
        south=round(south, 4),
        east=round(east, 4),
        north=round(north, 4),
        days=2,
    )
    try:
        text = await fetch_text(url, timeout=60.0)
    except Exception as exc:  # noqa: BLE001
        logger.exception("FIRMS fetch failed: %s", exc)
        record_health("fires", ok=False, message=str(exc))
        cached = cache.get_json("fires")
        if cached:
            return cached
        return feature_collection([])

    if not text.strip() or "Invalid" in text[:200] or text.strip().startswith("<"):
        logger.error("FIRMS returned unexpected payload: %s", text[:200])
        record_health("fires", ok=False, message=f"unexpected payload: {text[:120]}")
        cached = cache.get_json("fires")
        if cached:
            return cached
        return feature_collection([])

    reader = csv.DictReader(io.StringIO(text))
    features: list[dict[str, Any]] = []
    for row in reader:
        try:
            lat = float(row.get("latitude") or row.get("Latitude") or "")
            lon = float(row.get("longitude") or row.get("Longitude") or "")
        except ValueError:
            continue
        if not point_in_bbox(lon, lat, cfg.country.buffered_bbox):
            continue
        confidence = row.get("confidence") or row.get("Confidence")
        try:
            frp = float(row.get("frp") or 0)
        except ValueError:
            frp = 0.0
        acq_date = row.get("acq_date") or ""
        acq_time = (row.get("acq_time") or "0000").zfill(4)
        occurred = None
        if acq_date:
            try:
                occurred = datetime.strptime(
                    f"{acq_date} {acq_time[:2]}:{acq_time[2:4]}",
                    "%Y-%m-%d %H:%M",
                ).replace(tzinfo=timezone.utc).isoformat()
            except ValueError:
                occurred = acq_date

        features.append(
            make_feature(
                "fire",
                lon,
                lat,
                severity=_severity(confidence, frp),
                occurred_at=occurred,
                source="NASA FIRMS",
                title="Active fire detection",
                title_ar="كشف حريق نشط",
                props={
                    "confidence": confidence,
                    "frp": frp,
                    "bright_ti4": row.get("bright_ti4"),
                    "satellite": row.get("satellite") or "VIIRS",
                    "daynight": row.get("daynight"),
                },
            )
        )

    # Cap dense clusters for map performance
    if len(features) > 1500:
        features = features[:1500]

    result = feature_collection(features)
    cache.set_json("fires", result)
    cfg.last_refresh["fires"] = datetime.now(timezone.utc).isoformat()
    record_health("fires", ok=True, message="ok", count=len(features))
    logger.info("FIRMS: %s fire detections in region", len(features))
    return result
