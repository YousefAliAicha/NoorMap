"""Heuristic risk, localized alerts, and daily brief."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from .. import cache
from ..config import AppConfig
from ..geo import feature_collection, make_feature
from ..regions import locate_point, tip_for, thresholds_for_point
from ..source_health import record as record_health

logger = logging.getLogger(__name__)

SEVERITY_RANK = {"info": 0, "watch": 1, "warning": 2, "critical": 3}


def _rank(sev: str) -> int:
    return SEVERITY_RANK.get(sev, 0)


def compute_risk_and_alerts(cfg: AppConfig) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    weather = cache.get_json("weather") or {}
    fires = cache.get_json("fires") or feature_collection([])
    quakes = cache.get_json("earthquakes") or feature_collection([])
    events = cache.get_json("events") or feature_collection([])
    air_quality = cache.get_json("air_quality") or {}

    risk_features: list[dict[str, Any]] = []
    alerts: list[dict[str, Any]] = []

    for cell in weather.get("cells") or []:
        lon = float(cell["lon"])
        lat = float(cell["lat"])
        place = locate_point(cfg, lon, lat)
        local = thresholds_for_point(cfg, lon, lat)
        cur = cell.get("current") or {}
        daily = cell.get("daily") or {}

        temp = cur.get("temperature_c")
        humidity = cur.get("humidity")
        wind = cur.get("wind_kmh") or 0
        gust = cur.get("gust_kmh") or wind

        if temp is not None and temp >= local["heat_celsius"]:
            sev = "critical" if temp >= local["heat_celsius"] + 5 else "warning"
            risk_features.append(
                _risk_feature(
                    "heat_risk",
                    lon,
                    lat,
                    sev,
                    cur.get("time"),
                    "Open-Meteo",
                    f"Extreme heat {temp}°C — {place['label']}",
                    f"حر شديد {temp}°م — {place['label_ar']}",
                    {"temperature_c": temp, "risk": "heat", **_place_props(place)},
                )
            )
            alerts.append(
                _alert(
                    "heat",
                    sev,
                    f"Extreme heat {temp}°C in {place['label']}",
                    f"حرارة شديدة {temp}°م في {place['label_ar']}",
                    lon,
                    lat,
                    {"temperature_c": temp},
                    place,
                )
            )

        fire_score = 0
        if temp is not None and temp >= local["fire_risk_temp_c"]:
            fire_score += 1
        if humidity is not None and humidity <= local["fire_risk_humidity_max"]:
            fire_score += 1
        if wind >= local["fire_risk_wind_kmh"]:
            fire_score += 1
        nearby_fire = _nearby_fire(fires, lon, lat, radius_deg=0.35)
        if nearby_fire:
            fire_score += 2

        if fire_score >= 2:
            sev = "critical" if fire_score >= 4 else "warning" if fire_score >= 3 else "watch"
            risk_features.append(
                _risk_feature(
                    "fire_risk",
                    lon,
                    lat,
                    sev,
                    cur.get("time"),
                    "Noormap risk",
                    f"Fire weather risk (score {fire_score}) — {place['label']}",
                    f"خطر حرائق (درجة {fire_score}) — {place['label_ar']}",
                    {
                        "score": fire_score,
                        "temperature_c": temp,
                        "humidity": humidity,
                        "wind_kmh": wind,
                        "nearby_detection": nearby_fire,
                        **_place_props(place),
                    },
                )
            )
            if fire_score >= 3:
                alerts.append(
                    _alert(
                        "fire_risk",
                        sev,
                        f"Elevated fire risk in {place['label']}",
                        f"ارتفاع خطر الحرائق في {place['label_ar']}",
                        lon,
                        lat,
                        {"score": fire_score},
                        place,
                    )
                )

        if gust and gust >= local["high_wind_kmh"]:
            sev = "warning" if gust >= local["high_wind_kmh"] + 20 else "watch"
            risk_features.append(
                _risk_feature(
                    "wind_risk",
                    lon,
                    lat,
                    sev,
                    cur.get("time"),
                    "Open-Meteo",
                    f"High wind {gust} km/h — {place['label']}",
                    f"رياح قوية {gust} كم/س — {place['label_ar']}",
                    {"gust_kmh": gust, "wind_kmh": wind, **_place_props(place)},
                )
            )
            alerts.append(
                _alert(
                    "wind",
                    sev,
                    f"High wind {gust} km/h in {place['label']}",
                    f"رياح قوية {gust} كم/س في {place['label_ar']}",
                    lon,
                    lat,
                    {"gust_kmh": gust},
                    place,
                )
            )

        precip_sums = daily.get("precip_sum") or []
        times = daily.get("time") or []
        for i, precip in enumerate(precip_sums[:3]):
            if precip is None or precip < local["heavy_rain_mm"]:
                continue
            sev = "warning" if precip >= local["heavy_rain_mm"] * 1.5 else "watch"
            day = times[i] if i < len(times) else None
            risk_features.append(
                _risk_feature(
                    "flood_risk",
                    lon,
                    lat,
                    sev,
                    day,
                    "Open-Meteo",
                    f"Heavy rain {precip} mm ({day}) — {place['label']}",
                    f"أمطار غزيرة {precip} مم ({day}) — {place['label_ar']}",
                    {"precip_mm": precip, "day": day, "risk": "flood", **_place_props(place)},
                )
            )
            alerts.append(
                _alert(
                    "flood",
                    sev,
                    f"Heavy rain {precip} mm on {day} in {place['label']}",
                    f"أمطار غزيرة {precip} مم يوم {day} في {place['label_ar']}",
                    lon,
                    lat,
                    {"precip_mm": precip, "day": day},
                    place,
                )
            )

    for feat in quakes.get("features") or []:
        props = feat.get("properties") or {}
        detail = props.get("props") or {}
        mag = detail.get("magnitude")
        if mag is None:
            continue
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") or [None, None]
        lon, lat = coords[0], coords[1]
        local = thresholds_for_point(cfg, lon, lat)
        if mag < local["earthquake_min_magnitude"]:
            continue
        place = locate_point(cfg, lon, lat)
        sev = props.get("severity") or "watch"
        place_note = place["label"]
        place_note_ar = place["label_ar"]
        if place.get("border_nearby"):
            place_note = f"{place_note} (outside country)"
            place_note_ar = f"{place_note_ar} (خارج البلاد)"
        alerts.append(
            _alert(
                "quake",
                sev,
                f"M{mag:.1f} earthquake — {place_note}",
                f"زلزال بقوة {mag:.1f} — {place_note_ar}",
                lon,
                lat,
                {
                    "magnitude": mag,
                    "place": detail.get("place"),
                    "occurred_at": props.get("occurred_at"),
                },
                place,
            )
        )

    for feat in fires.get("features") or []:
        props = feat.get("properties") or {}
        if props.get("severity") not in {"watch", "warning", "critical"}:
            continue
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") or [None, None]
        lon, lat = coords[0], coords[1]
        place = locate_point(cfg, lon, lat)
        detail = props.get("props") or {}
        alerts.append(
            _alert(
                "fire",
                props.get("severity") or "watch",
                f"Active fire detection — {place['label']}",
                f"كشف حريق نشط — {place['label_ar']}",
                lon,
                lat,
                detail,
                place,
            )
        )

    for feat in events.get("features") or []:
        props = feat.get("properties") or {}
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") or [None, None]
        lon, lat = coords[0], coords[1]
        place = locate_point(cfg, lon, lat)
        title = props.get("title") or "Event"
        alerts.append(
            _alert(
                "event",
                props.get("severity") or "info",
                f"{title} — {place['label']}",
                f"{props.get('title_ar') or title} — {place['label_ar']}",
                lon,
                lat,
                props.get("props") or {},
                place,
            )
        )

    # --- Air quality / dust ---
    for cell in air_quality.get("cells") or []:
        lon = float(cell["lon"])
        lat = float(cell["lat"])
        cur = cell.get("current") or {}
        place = {
            "region_id": cell.get("region_id"),
            "region": cell.get("region"),
            "region_ar": cell.get("region_ar"),
            "place": cell.get("place"),
            "place_ar": cell.get("place_ar"),
            "label": cell.get("label") or cell.get("region") or cfg.country.name,
            "label_ar": cell.get("label_ar") or cell.get("region_ar") or cfg.country.name_ar,
            "in_country": True,
            "border_nearby": False,
        }
        aqi = cur.get("european_aqi")
        dust = cur.get("dust")
        local = thresholds_for_point(cfg, lon, lat)
        if aqi is not None and aqi >= local["european_aqi_watch"]:
            sev = "warning" if aqi >= local["european_aqi_warning"] else "watch"
            if aqi >= local["european_aqi_warning"] + 20:
                sev = "critical"
            alerts.append(
                _alert(
                    "air",
                    sev,
                    f"Poor air quality (AQI {aqi}) — {place['label']}",
                    f"جودة هواء سيئة (مؤشر {aqi}) — {place['label_ar']}",
                    lon,
                    lat,
                    {"european_aqi": aqi, "pm10": cur.get("pm10"), "pm2_5": cur.get("pm2_5")},
                    place,
                )
            )
            risk_features.append(
                _risk_feature(
                    "air_risk",
                    lon,
                    lat,
                    sev,
                    cur.get("time"),
                    "Open-Meteo AQ",
                    f"AQI {aqi} — {place['label']}",
                    f"مؤشر الهواء {aqi} — {place['label_ar']}",
                    {"european_aqi": aqi, **_place_props(place)},
                )
            )
        if dust is not None and dust >= local["dust_ugm3_watch"]:
            sev = "warning" if dust >= local["dust_ugm3_warning"] else "watch"
            alerts.append(
                _alert(
                    "dust",
                    sev,
                    f"Elevated dust {dust} µg/m³ — {place['label']}",
                    f"غبار مرتفع {dust} مكغ/م³ — {place['label_ar']}",
                    lon,
                    lat,
                    {"dust": dust, "aod": cur.get("aod")},
                    place,
                )
            )
            risk_features.append(
                _risk_feature(
                    "dust_risk",
                    lon,
                    lat,
                    sev,
                    cur.get("time"),
                    "Open-Meteo AQ",
                    f"Dust {dust} µg/m³ — {place['label']}",
                    f"غبار {dust} مكغ/م³ — {place['label_ar']}",
                    {"dust": dust, **_place_props(place)},
                )
            )

    alerts = _dedupe_by_region(alerts)
    alerts.sort(key=lambda a: (-_rank(a["severity"]), a.get("type") or "", a.get("title") or ""))

    risk_fc = feature_collection(risk_features)
    brief = build_brief(cfg, weather, fires, quakes, events, alerts, air_quality)
    now = datetime.now(timezone.utc).isoformat()
    cache.set_json("risk", risk_fc)
    cache.set_json("alerts", {"alerts": alerts, "updated_at": now, "counts": _count_by_severity(alerts)})
    cache.set_json("brief", brief)
    cache.record_alert_history(alerts, keep_days=7)
    cfg.last_refresh["risk"] = now
    record_health("risk", ok=True, message="ok", count=len(alerts))
    logger.info("Risk engine: %s risk points, %s alerts", len(risk_features), len(alerts))
    return risk_fc, alerts


def build_brief(
    cfg: AppConfig,
    weather: dict[str, Any],
    fires: dict[str, Any],
    quakes: dict[str, Any],
    events: dict[str, Any],
    alerts: list[dict[str, Any]],
    air_quality: dict[str, Any] | None = None,
    *,
    region: dict[str, Any] | None = None,
) -> dict[str, Any]:
    air_quality = air_quality or {}
    summary = weather.get("summary") or {}
    center = weather.get("center") or {}
    forecast = weather.get("forecast") or {}
    aq_summary = air_quality.get("summary") or {}

    scope_en = region["name"] if region else cfg.country.name
    scope_ar = region["name_ar"] if region else cfg.country.name_ar

    fire_n = len(fires.get("features") or [])
    quake_n = len(quakes.get("features") or [])
    event_n = len(events.get("features") or [])
    counts = _count_by_severity(alerts)
    top_sev = "ok"
    for sev in ("critical", "warning", "watch", "info"):
        if counts.get(sev):
            top_sev = sev
            break

    temp = center.get("temperature_c")
    if temp is None:
        temp = summary.get("temp_avg_c")
    precip_today = None
    precip_list = forecast.get("precip_sum") or []
    if precip_list:
        precip_today = precip_list[0]

    heat_regions = sorted(
        {a.get("region") for a in alerts if a.get("type") == "heat" and a.get("region")},
    )
    heat_regions_ar = sorted(
        {a.get("region_ar") for a in alerts if a.get("type") == "heat" and a.get("region_ar")},
    )

    if top_sev == "ok":
        status_en = f"No active warnings in {scope_en}"
        status_ar = f"لا يوجد خطر كبير الآن في {scope_ar}"
        status_ar_sy = f"ما في خطر كبير هلق في {scope_ar}"
    elif top_sev == "critical":
        status_en = f"{counts['critical']} critical alert(s) in {scope_en}"
        status_ar = f"خطر — حالة طوارئ ({counts['critical']}) في {scope_ar}"
        status_ar_sy = f"في خطر — خذ حذرك ({counts['critical']}) في {scope_ar}"
    elif top_sev == "warning":
        status_en = f"{counts['warning']} warning(s) active in {scope_en}"
        status_ar = f"تحذير نشط ({counts['warning']}) — انتبه في {scope_ar}"
        status_ar_sy = f"في تحذير ({counts['warning']}) — انتبه في {scope_ar}"
    else:
        status_en = f"Monitoring conditions in {scope_en}"
        status_ar = f"راقب الوضع في {scope_ar}"
        status_ar_sy = f"خلّيك منتبه في {scope_ar}"

    lines_en: list[str] = []
    lines_ar: list[str] = []
    lines_ar_sy: list[str] = []
    if region:
        lines_en.append(f"Focused on {scope_en}")
        lines_ar.append(f"التركيز على {scope_ar}")
        lines_ar_sy.append(f"عم نشوف {scope_ar}")
    if temp is not None:
        lines_en.append(f"Current temperature around {round(temp)}°C")
        lines_ar.append(f"الحرارة حوالي {round(temp)}°م")
        lines_ar_sy.append(f"الحرارة حوالي {round(temp)}°م")
    if heat_regions and not region:
        shown = ", ".join(heat_regions[:4])
        shown_ar = "، ".join(heat_regions_ar[:4])
        lines_en.append(f"Heat focus: {shown}")
        lines_ar.append(f"مناطق حر شديد: {shown_ar}")
        lines_ar_sy.append(f"حر قوي: {shown_ar}")
    if precip_today is not None:
        lines_en.append(f"Today's rain forecast: {precip_today} mm")
        lines_ar.append(f"توقّع المطر اليوم: {precip_today} مم")
        lines_ar_sy.append(f"مطر اليوم: {precip_today} مم")
    if aq_summary.get("aqi_max") is not None:
        lines_en.append(f"Air quality (max AQI): {aq_summary['aqi_max']}")
        lines_ar.append(f"جودة الهواء (أقصى): {aq_summary['aqi_max']}")
        lines_ar_sy.append(f"الهوا (أقصى): {aq_summary['aqi_max']}")
    if aq_summary.get("dust_max") is not None:
        lines_en.append(f"Dust (max): {aq_summary['dust_max']} µg/m³")
        lines_ar.append(f"الغبار (أقصى): {aq_summary['dust_max']}")
        lines_ar_sy.append(f"الغبار (أقصى): {aq_summary['dust_max']}")
    lines_en.append(f"Fires: {fire_n} · Quakes (7d): {quake_n} · Events: {event_n}")
    lines_ar.append(f"حرائق: {fire_n} · زلازل: {quake_n} · أحداث: {event_n}")
    lines_ar_sy.append(f"حرائق: {fire_n} · زلازل: {quake_n} · أحداث: {event_n}")

    sources = {
        "weather": cfg.last_refresh.get("weather"),
        "fires": cfg.last_refresh.get("fires"),
        "earthquakes": cfg.last_refresh.get("earthquakes"),
        "events": cfg.last_refresh.get("events"),
        "risk": cfg.last_refresh.get("risk"),
        "air_quality": cfg.last_refresh.get("air_quality"),
    }

    return {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "country": cfg.country.name,
        "country_ar": cfg.country.name_ar,
        "region_id": region.get("id") if region else None,
        "region": scope_en if region else None,
        "region_ar": scope_ar if region else None,
        "status_level": top_sev,
        "status_en": status_en,
        "status_ar": status_ar,
        "status_ar_sy": status_ar_sy,
        "summary_en": lines_en,
        "summary_ar": lines_ar,
        "summary_ar_sy": lines_ar_sy,
        "counts": {
            **counts,
            "fires": fire_n,
            "quakes": quake_n,
            "events": event_n,
            "alerts": len(alerts),
        },
        "weather": {
            "temp_c": temp,
            "temp_max_c": summary.get("temp_max_c"),
            "temp_min_c": summary.get("temp_min_c"),
            "humidity_avg": summary.get("humidity_avg"),
            "wind_avg_kmh": summary.get("wind_avg_kmh"),
            "precip_today_mm": precip_today,
        },
        "air_quality": aq_summary,
        "sources": sources,
        "empty": {
            "fires": fire_n == 0,
            "quakes": quake_n == 0,
            "events": event_n == 0,
            "alerts": len(alerts) == 0,
        },
    }


def _risk_feature(
    hazard_type: str,
    lon: float,
    lat: float,
    severity: str,
    occurred_at: str | None,
    source: str,
    title: str,
    title_ar: str,
    props: dict[str, Any],
) -> dict[str, Any]:
    return make_feature(
        hazard_type,
        lon,
        lat,
        severity=severity,
        occurred_at=occurred_at,
        source=source,
        title=title,
        title_ar=title_ar,
        props=props,
    )


def _place_props(place: dict[str, Any]) -> dict[str, Any]:
    return {
        "region_id": place.get("region_id"),
        "region": place.get("region"),
        "region_ar": place.get("region_ar"),
        "place": place.get("place"),
        "place_ar": place.get("place_ar"),
        "label": place.get("label"),
        "label_ar": place.get("label_ar"),
        "in_country": place.get("in_country"),
        "border_nearby": place.get("border_nearby"),
    }


def _alert(
    alert_type: str,
    severity: str,
    title: str,
    title_ar: str,
    lon: float | None,
    lat: float | None,
    props: dict[str, Any],
    place: dict[str, Any],
) -> dict[str, Any]:
    tip = tip_for(alert_type)
    return {
        "id": f"{alert_type}:{place.get('region_id') or place.get('label')}:{severity}"[:140],
        "type": alert_type,
        "severity": severity,
        "title": title,
        "title_ar": title_ar,
        "lon": lon,
        "lat": lat,
        "region_id": place.get("region_id"),
        "region": place.get("region"),
        "region_ar": place.get("region_ar"),
        "place": place.get("place"),
        "place_ar": place.get("place_ar"),
        "label": place.get("label"),
        "label_ar": place.get("label_ar"),
        "in_country": place.get("in_country"),
        "border_nearby": place.get("border_nearby"),
        "tip_en": tip["en"],
        "tip_ar": tip["ar"],
        "tip_ar_sy": tip.get("ar_sy") or tip["ar"],
        "props": props,
        "issued_at": datetime.now(timezone.utc).isoformat(),
    }


def _dedupe_by_region(alerts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep the strongest alert per (type, region). Merge props when useful."""
    best: dict[str, dict[str, Any]] = {}
    for a in alerts:
        region_key = a.get("region_id") or a.get("label") or "unknown"
        key = f"{a['type']}|{region_key}"
        prev = best.get(key)
        if not prev or _rank(a["severity"]) > _rank(prev["severity"]):
            best[key] = a
            continue
        if _rank(a["severity"]) == _rank(prev["severity"]):
            # Prefer in-country, and hotter/stronger numeric props
            if a.get("in_country") and not prev.get("in_country"):
                best[key] = a
                continue
            prev_temp = (prev.get("props") or {}).get("temperature_c") or 0
            new_temp = (a.get("props") or {}).get("temperature_c") or 0
            if new_temp > prev_temp:
                best[key] = a
    return list(best.values())


def _count_by_severity(alerts: list[dict[str, Any]]) -> dict[str, int]:
    counts = {"critical": 0, "warning": 0, "watch": 0, "info": 0}
    for a in alerts:
        sev = a.get("severity") or "info"
        if sev in counts:
            counts[sev] += 1
    return counts


def _nearby_fire(fires: dict[str, Any], lon: float, lat: float, radius_deg: float) -> bool:
    for feat in fires.get("features") or []:
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") or []
        if len(coords) < 2:
            continue
        flon, flat = float(coords[0]), float(coords[1])
        if abs(flon - lon) <= radius_deg and abs(flat - lat) <= radius_deg:
            return True
    return False
