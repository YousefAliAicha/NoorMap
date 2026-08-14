"""Country region / place localization helpers."""

from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

from .config import DATA_DIR, AppConfig
from .geo import point_in_bbox

logger = logging.getLogger(__name__)

REGIONS_DIR = DATA_DIR / "regions"

ACTION_TIPS: dict[str, dict[str, str]] = {
    "heat": {
        "en": "Drink water, stay in shade at noon, check on elders.",
        "ar": "اشرب الماء، ابقَ في الظل ظهراً، وتفقّد كبار السن.",
        "ar_sy": "اشرب ميّ، ظلّل حالك بالظهيرة، وسأل عن الكبار.",
    },
    "fire": {
        "en": "Stay away from smoke. Call local authorities. Close windows if ash falls.",
        "ar": "ابتعد عن الدخان. أبلغ الجهات المختصة. أغلق النوافذ إذا سقط الرماد.",
        "ar_sy": "ابتعد عن الدخان. بلّغ الجهات. سكّر الشبابيك إذا في رماد.",
    },
    "fire_risk": {
        "en": "No open fires. Careful with cigarettes outdoors.",
        "ar": "لا تشعل ناراً في العراء. انتبه من السجائر في الخارج.",
        "ar_sy": "لا تشعل نار برا. انتبه من السجائر.",
    },
    "flood": {
        "en": "Keep off low roads and valleys. Never drive through water.",
        "ar": "ابتعد عن الوديان والطرق المنخفضة. لا تعبر المياه بالسيارة.",
        "ar_sy": "ابتعد عن الوديان والطرق الواطية. لا تعبر الميّ بالسيارة.",
    },
    "wind": {
        "en": "Tie down loose items. Stay clear of weak walls and trees.",
        "ar": "ثبّت الأغراض الخفيفة. ابتعد عن الجدران الضعيفة والأشجار.",
        "ar_sy": "ثبّت الأغراض الخفيفة. ابتعد عن الحيطان الضعيفة والأشجار.",
    },
    "quake": {
        "en": "Drop, cover, hold on. Aftershocks may follow.",
        "ar": "انخفض، احتمِ، وتمسّك. قد تتبع هزّات ارتدادية.",
        "ar_sy": "انزل لتحت، احتمِ، وتمسّك. ممكن تجي هزّات ثانية.",
    },
    "air": {
        "en": "Stay inside if you can. Close windows. Sensitive people rest.",
        "ar": "ابقَ في الداخل إن أمكن. أغلق النوافذ. يرتاح ذوو الحساسية.",
        "ar_sy": "خلّيك جوّا إذا قدرت. سكّر الشبابيك. المرضى يرتاحوا.",
    },
    "dust": {
        "en": "Stay indoors. Use a mask outside. Close windows.",
        "ar": "ابقَ في الداخل. ارتدِ كمامة في الخارج. أغلق النوافذ.",
        "ar_sy": "خلّيك جوّا. كمامة برا. سكّر الشبابيك.",
    },
    "event": {
        "en": "Follow official advice for your area.",
        "ar": "اتبع إرشادات الجهات الرسمية في منطقتك.",
        "ar_sy": "اتبع كلام الجهات الرسمية بمنطقتك.",
    },
}


@lru_cache(maxsize=32)
def load_region_pack(iso_a3: str) -> dict[str, Any] | None:
    path = REGIONS_DIR / f"{iso_a3.upper()}.json"
    if not path.exists():
        return None
    with path.open(encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=8)
def load_region_polygons(iso_a3: str) -> dict[str, Any] | None:
    pack = load_region_pack(iso_a3)
    if not pack or not pack.get("polygons"):
        return None
    path = REGIONS_DIR / str(pack["polygons"])
    if not path.exists():
        logger.warning("Polygon file missing: %s", path)
        return None
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def regions_geojson(cfg: AppConfig) -> dict[str, Any]:
    """Return polygon GeoJSON when available, else center points."""
    polys = load_region_polygons(cfg.country.iso_a3)
    if polys and polys.get("features"):
        return polys

    pack = load_region_pack(cfg.country.iso_a3)
    features: list[dict[str, Any]] = []
    if not pack:
        return {"type": "FeatureCollection", "features": features}
    for region in pack.get("regions") or []:
        lon, lat = region["center"]
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
                "properties": {
                    "id": region["id"],
                    "name": region["name"],
                    "name_ar": region["name_ar"],
                    "radius_km": region.get("radius_km", 40),
                    "kind": "region",
                },
            }
        )
    return {"type": "FeatureCollection", "features": features}


def _point_in_ring(lon: float, lat: float, ring: list[Any]) -> bool:
    # Ray casting; ring is [[lon,lat], ...]
    inside = False
    n = len(ring)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = float(ring[i][0]), float(ring[i][1])
        xj, yj = float(ring[j][0]), float(ring[j][1])
        intersect = ((yi > lat) != (yj > lat)) and (
            lon < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-15) + xi
        )
        if intersect:
            inside = not inside
        j = i
    return inside


def _point_in_geometry(lon: float, lat: float, geometry: dict[str, Any] | None) -> bool:
    if not geometry:
        return False
    gtype = geometry.get("type")
    coords = geometry.get("coordinates")
    if gtype == "Polygon" and coords:
        if not _point_in_ring(lon, lat, coords[0]):
            return False
        # holes
        for hole in coords[1:]:
            if _point_in_ring(lon, lat, hole):
                return False
        return True
    if gtype == "MultiPolygon" and coords:
        for poly in coords:
            if not poly:
                continue
            if _point_in_ring(lon, lat, poly[0]):
                if any(_point_in_ring(lon, lat, hole) for hole in poly[1:]):
                    continue
                return True
    return False


def find_region_by_polygon(cfg: AppConfig, lon: float, lat: float) -> dict[str, Any] | None:
    polys = load_region_polygons(cfg.country.iso_a3)
    if not polys:
        return None
    for feat in polys.get("features") or []:
        if _point_in_geometry(lon, lat, feat.get("geometry")):
            props = feat.get("properties") or {}
            rid = props.get("id")
            if rid:
                return get_region(cfg, str(rid)) or {
                    "id": rid,
                    "name": props.get("name"),
                    "name_ar": props.get("name_ar"),
                    "center": [lon, lat],
                    "radius_km": 40,
                }
    return None


def thresholds_for_point(cfg: AppConfig, lon: float | None, lat: float | None) -> dict[str, float]:
    """Merge national config thresholds with regional overrides."""
    base = {
        "heat_celsius": cfg.alerts.heat_celsius,
        "fire_risk_temp_c": cfg.alerts.fire_risk_temp_c,
        "fire_risk_humidity_max": cfg.alerts.fire_risk_humidity_max,
        "fire_risk_wind_kmh": cfg.alerts.fire_risk_wind_kmh,
        "heavy_rain_mm": cfg.alerts.heavy_rain_mm,
        "high_wind_kmh": cfg.alerts.high_wind_kmh,
        "european_aqi_watch": cfg.alerts.european_aqi_watch,
        "european_aqi_warning": cfg.alerts.european_aqi_warning,
        "dust_ugm3_watch": cfg.alerts.dust_ugm3_watch,
        "dust_ugm3_warning": cfg.alerts.dust_ugm3_warning,
        "earthquake_min_magnitude": cfg.alerts.earthquake_min_magnitude,
    }
    pack = load_region_pack(cfg.country.iso_a3)
    if pack and pack.get("default_thresholds"):
        base.update({k: float(v) for k, v in pack["default_thresholds"].items()})
    if lon is None or lat is None:
        return base
    region = find_region_by_polygon(cfg, float(lon), float(lat))
    if not region:
        nearest = _nearest((pack or {}).get("regions") or [], float(lon), float(lat))
        region = nearest["item"] if nearest else None
    if region and region.get("thresholds"):
        base.update({k: float(v) for k, v in region["thresholds"].items()})
    return base


def point_in_region(lon: float, lat: float, cfg: AppConfig, region: dict[str, Any]) -> bool:
    polys = load_region_polygons(cfg.country.iso_a3)
    if polys:
        rid = region.get("id")
        for feat in polys.get("features") or []:
            props = feat.get("properties") or {}
            if props.get("id") == rid and _point_in_geometry(lon, lat, feat.get("geometry")):
                return True
        # If polygons exist, do not fall back to oversized radius for filtering
        # unless the point is very close to the labeled center.
        return point_near_region(lon, lat, region) and float(region.get("radius_km") or 40) <= 30
    return point_near_region(lon, lat, region)


def locate_point(cfg: AppConfig, lon: float | None, lat: float | None) -> dict[str, Any]:
    """Attach nearest city/region and whether the point is inside the country bbox."""
    empty = {
        "in_country": False,
        "border_nearby": False,
        "region_id": None,
        "region": None,
        "region_ar": None,
        "place": None,
        "place_ar": None,
        "label": cfg.country.name,
        "label_ar": cfg.country.name_ar,
    }
    if lon is None or lat is None:
        return empty

    in_country = point_in_bbox(float(lon), float(lat), cfg.country.bbox)
    in_buffer = point_in_bbox(float(lon), float(lat), cfg.country.buffered_bbox)
    border_nearby = in_buffer and not in_country

    pack = load_region_pack(cfg.country.iso_a3)
    if not pack:
        if border_nearby:
            label = f"Near {cfg.country.name} border"
            label_ar = f"قرب حدود {cfg.country.name_ar}"
        elif in_country:
            label = cfg.country.name
            label_ar = cfg.country.name_ar
        else:
            label = "Outside monitored area"
            label_ar = "خارج المنطقة المراقبة"
        return {
            **empty,
            "in_country": in_country,
            "border_nearby": border_nearby,
            "label": label,
            "label_ar": label_ar,
        }

    city = _nearest(pack.get("cities") or [], float(lon), float(lat))
    region_item = find_region_by_polygon(cfg, float(lon), float(lat))
    if not region_item:
        region = _nearest(pack.get("regions") or [], float(lon), float(lat))
        region_item = region["item"] if region else None
    # Prefer city if reasonably close (< ~75 km ~ 0.7 deg)
    use_city = city and city["dist"] <= 0.7
    place_name = city["item"]["name"] if use_city else None
    place_ar = city["item"]["name_ar"] if use_city else None
    if use_city and city["item"].get("region_id") and pack.get("regions") and not find_region_by_polygon(cfg, float(lon), float(lat)):
        for r in pack["regions"]:
            if r["id"] == city["item"]["region_id"]:
                region_item = r
                break

    region_name = region_item["name"] if region_item else cfg.country.name
    region_ar = region_item["name_ar"] if region_item else cfg.country.name_ar
    region_id = region_item["id"] if region_item else None

    if border_nearby:
        label = f"Near border · {region_name}"
        label_ar = f"قرب الحدود · {region_ar}"
    elif place_name:
        label = f"{place_name}, {region_name}"
        label_ar = f"{place_ar}، {region_ar}"
    else:
        label = region_name
        label_ar = region_ar

    return {
        "in_country": in_country,
        "border_nearby": border_nearby,
        "region_id": region_id,
        "region": region_name,
        "region_ar": region_ar,
        "place": place_name,
        "place_ar": place_ar,
        "label": label,
        "label_ar": label_ar,
    }


def _nearest(items: list[dict[str, Any]], lon: float, lat: float) -> dict[str, Any] | None:
    best = None
    best_d = 1e9
    for item in items:
        clon, clat = item["center"]
        d = (float(clon) - lon) ** 2 + (float(clat) - lat) ** 2
        if d < best_d:
            best_d = d
            best = {"item": item, "dist": best_d**0.5}
    return best


def tip_for(alert_type: str) -> dict[str, str]:
    return ACTION_TIPS.get(alert_type, ACTION_TIPS["event"])


def enrich_alert_tips(alert: dict[str, Any]) -> dict[str, Any]:
    """Attach / refresh MSA + dialect tips from the live tip table."""
    tip = tip_for(str(alert.get("type") or "event"))
    out = dict(alert)
    out["tip_en"] = tip["en"]
    out["tip_ar"] = tip["ar"]
    out["tip_ar_sy"] = tip.get("ar_sy") or tip["ar"]
    return out


def enrich_alerts_payload(payload: dict[str, Any] | None) -> dict[str, Any]:
    if not payload:
        return {"alerts": [], "updated_at": None, "counts": {}}
    alerts = [enrich_alert_tips(a) for a in (payload.get("alerts") or [])]
    return {**payload, "alerts": alerts}

def get_region(cfg: AppConfig, region_id: str) -> dict[str, Any] | None:
    pack = load_region_pack(cfg.country.iso_a3)
    if not pack:
        return None
    for region in pack.get("regions") or []:
        if region.get("id") == region_id:
            return region
    return None


def point_near_region(lon: float, lat: float, region: dict[str, Any]) -> bool:
    clon, clat = region["center"]
    radius_km = float(region.get("radius_km") or 40)
    # Rough degrees conversion
    radius_deg = radius_km / 111.0
    return abs(float(clon) - lon) <= radius_deg and abs(float(clat) - lat) <= radius_deg


# Backwards-compatible alias used by older callers
def get_region_thresholds(cfg: AppConfig, region_id: str | None) -> dict[str, float]:
    region = get_region(cfg, region_id) if region_id else None
    if region and region.get("center"):
        return thresholds_for_point(cfg, region["center"][0], region["center"][1])
    return thresholds_for_point(cfg, None, None)
