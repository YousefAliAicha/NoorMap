"""Load and resolve Noormap country configuration."""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
import yaml
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
COUNTRIES_PATH = DATA_DIR / "countries.json"
BOUNDARIES_DIR = DATA_DIR / "boundaries"
CACHE_DIR = DATA_DIR / "cache"


@dataclass
class AlertThresholds:
    earthquake_min_magnitude: float = 3.5
    heat_celsius: float = 40.0
    heavy_rain_mm: float = 25.0
    high_wind_kmh: float = 60.0
    fire_risk_temp_c: float = 32.0
    fire_risk_humidity_max: float = 30.0
    fire_risk_wind_kmh: float = 25.0
    european_aqi_watch: float = 60.0
    european_aqi_warning: float = 80.0
    dust_ugm3_watch: float = 50.0
    dust_ugm3_warning: float = 100.0


@dataclass
class RefreshMinutes:
    weather: int = 30
    fires: int = 15
    earthquakes: int = 5
    events: int = 15
    air_quality: int = 60


@dataclass
class CountryInfo:
    name: str
    name_ar: str
    iso_a2: str
    iso_a3: str
    bbox: list[float]  # west, south, east, north
    center: list[float]  # lon, lat
    buffered_bbox: list[float]
    boundary: dict[str, Any] | None = None


@dataclass
class AppConfig:
    country: CountryInfo
    languages: list[str] = field(default_factory=lambda: ["ar", "en"])
    neighbor_buffer_deg: float = 1.0
    refresh: RefreshMinutes = field(default_factory=RefreshMinutes)
    alerts: AlertThresholds = field(default_factory=AlertThresholds)
    firms_map_key: str = ""
    root: Path = ROOT
    last_refresh: dict[str, str | None] = field(
        default_factory=lambda: {
            "weather": None,
            "fires": None,
            "earthquakes": None,
            "events": None,
            "risk": None,
            "air_quality": None,
        }
    )


def _expand_bbox(bbox: list[float], buffer_deg: float) -> list[float]:
    west, south, east, north = bbox
    return [
        max(-180.0, west - buffer_deg),
        max(-90.0, south - buffer_deg),
        min(180.0, east + buffer_deg),
        min(90.0, north + buffer_deg),
    ]


def _load_countries_catalog() -> dict[str, Any]:
    with COUNTRIES_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def _find_country(catalog: dict[str, Any], name: str) -> tuple[str, dict[str, Any]] | None:
    needle = name.strip().lower()
    for key, meta in catalog.items():
        if key.lower() == needle:
            return key, meta
        if str(meta.get("iso_a2", "")).lower() == needle:
            return key, meta
        if str(meta.get("iso_a3", "")).lower() == needle:
            return key, meta
        if str(meta.get("name_ar", "")).strip() == name.strip():
            return key, meta
    return None


def _bbox_polygon(bbox: list[float], name: str) -> dict[str, Any]:
    west, south, east, north = bbox
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"name": name},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [
                        [
                            [west, south],
                            [east, south],
                            [east, north],
                            [west, north],
                            [west, south],
                        ]
                    ],
                },
            }
        ],
    }


def _load_or_fetch_boundary(iso_a3: str, name: str, bbox: list[float]) -> dict[str, Any]:
    BOUNDARIES_DIR.mkdir(parents=True, exist_ok=True)
    path = BOUNDARIES_DIR / f"{iso_a3.lower()}.geojson"
    if path.exists():
        with path.open(encoding="utf-8") as f:
            return json.load(f)

    # Prefer public country outlines when available; fall back to bbox rectangle.
    urls = [
        f"https://raw.githubusercontent.com/georgique/world-geojson/develop/countries/{name.lower().replace(' ', '-')}.json",
        f"https://raw.githubusercontent.com/datasets/geo-countries/master/data/{iso_a3.upper()}.geojson",
    ]
    for url in urls:
        try:
            with httpx.Client(timeout=20.0, follow_redirects=True) as client:
                resp = client.get(url)
                if resp.status_code == 200:
                    data = resp.json()
                    with path.open("w", encoding="utf-8") as f:
                        json.dump(data, f)
                    logger.info("Cached boundary for %s from %s", name, url)
                    return data
        except Exception as exc:  # noqa: BLE001
            logger.debug("Boundary fetch failed (%s): %s", url, exc)

    boundary = _bbox_polygon(bbox, name)
    with path.open("w", encoding="utf-8") as f:
        json.dump(boundary, f)
    logger.warning("Using bbox rectangle boundary for %s", name)
    return boundary


def load_config(config_path: Path | None = None) -> AppConfig:
    load_dotenv(ROOT / ".env")
    path = config_path or Path(os.getenv("NOORMAP_CONFIG", ROOT / "config.yaml"))
    if not path.is_absolute():
        path = ROOT / path

    with path.open(encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}

    country_name = str(raw.get("country", "Syria")).strip()
    buffer_deg = float(raw.get("neighbor_buffer_deg", 1.0))
    languages = list(raw.get("languages") or ["ar", "en"])

    refresh_raw = raw.get("refresh_minutes") or {}
    refresh = RefreshMinutes(
        weather=int(refresh_raw.get("weather", 30)),
        fires=int(refresh_raw.get("fires", 15)),
        earthquakes=int(refresh_raw.get("earthquakes", 5)),
        events=int(refresh_raw.get("events", 15)),
        air_quality=int(refresh_raw.get("air_quality", 60)),
    )

    alerts_raw = raw.get("alerts") or {}
    alerts = AlertThresholds(
        earthquake_min_magnitude=float(alerts_raw.get("earthquake_min_magnitude", 3.5)),
        heat_celsius=float(alerts_raw.get("heat_celsius", 40)),
        heavy_rain_mm=float(alerts_raw.get("heavy_rain_mm", 25)),
        high_wind_kmh=float(alerts_raw.get("high_wind_kmh", 60)),
        fire_risk_temp_c=float(alerts_raw.get("fire_risk_temp_c", 32)),
        fire_risk_humidity_max=float(alerts_raw.get("fire_risk_humidity_max", 30)),
        fire_risk_wind_kmh=float(alerts_raw.get("fire_risk_wind_kmh", 25)),
        european_aqi_watch=float(alerts_raw.get("european_aqi_watch", 60)),
        european_aqi_warning=float(alerts_raw.get("european_aqi_warning", 80)),
        dust_ugm3_watch=float(alerts_raw.get("dust_ugm3_watch", 50)),
        dust_ugm3_warning=float(alerts_raw.get("dust_ugm3_warning", 100)),
    )

    catalog = _load_countries_catalog()
    found = _find_country(catalog, country_name)
    if not found:
        raise ValueError(
            f"Unknown country '{country_name}'. Add it to data/countries.json "
            "or pick a name from that catalog (e.g. Syria, Spain)."
        )

    canonical_name, meta = found
    bbox = list(raw.get("bbox") or meta["bbox"])
    if len(bbox) != 4:
        raise ValueError("bbox must be [west, south, east, north]")

    center = list(meta.get("center") or [(bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2])
    buffered = _expand_bbox(bbox, buffer_deg)
    boundary = _load_or_fetch_boundary(meta["iso_a3"], canonical_name, bbox)

    country = CountryInfo(
        name=canonical_name,
        name_ar=str(meta.get("name_ar") or canonical_name),
        iso_a2=str(meta["iso_a2"]),
        iso_a3=str(meta["iso_a3"]),
        bbox=bbox,
        center=center,
        buffered_bbox=buffered,
        boundary=boundary,
    )

    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    return AppConfig(
        country=country,
        languages=languages,
        neighbor_buffer_deg=buffer_deg,
        refresh=refresh,
        alerts=alerts,
        firms_map_key=os.getenv("FIRMS_MAP_KEY", "").strip(),
        root=ROOT,
    )


# Singleton populated at startup
settings: AppConfig | None = None


def get_settings() -> AppConfig:
    if settings is None:
        raise RuntimeError("App config not loaded yet")
    return settings
