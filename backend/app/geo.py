"""Geometry helpers for bbox filtering."""

from __future__ import annotations

from typing import Any, Iterable


def point_in_bbox(lon: float, lat: float, bbox: list[float]) -> bool:
    west, south, east, north = bbox
    return west <= lon <= east and south <= lat <= north


def geometry_intersects_bbox(geometry: dict[str, Any] | None, bbox: list[float]) -> bool:
    if not geometry:
        return False
    gtype = geometry.get("type")
    coords = geometry.get("coordinates")
    if gtype == "Point" and isinstance(coords, (list, tuple)) and len(coords) >= 2:
        return point_in_bbox(float(coords[0]), float(coords[1]), bbox)
    if gtype == "MultiPoint":
        return any(
            point_in_bbox(float(p[0]), float(p[1]), bbox)
            for p in (coords or [])
            if isinstance(p, (list, tuple)) and len(p) >= 2
        )
    # For polygons/lines, any vertex inside bbox is good enough for regional filtering.
    for lon, lat in _iter_coords(coords):
        if point_in_bbox(lon, lat, bbox):
            return True
    return False


def _iter_coords(obj: Any) -> Iterable[tuple[float, float]]:
    if not isinstance(obj, (list, tuple)) or not obj:
        return
    if isinstance(obj[0], (int, float)) and len(obj) >= 2:
        yield float(obj[0]), float(obj[1])
        return
    for item in obj:
        yield from _iter_coords(item)


def make_feature(
    hazard_type: str,
    lon: float,
    lat: float,
    *,
    severity: str = "info",
    occurred_at: str | None = None,
    source: str = "",
    title: str = "",
    title_ar: str = "",
    props: dict[str, Any] | None = None,
    geometry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "type": "Feature",
        "geometry": geometry
        or {
            "type": "Point",
            "coordinates": [lon, lat],
        },
        "properties": {
            "hazard_type": hazard_type,
            "severity": severity,
            "occurred_at": occurred_at,
            "source": source,
            "title": title,
            "title_ar": title_ar or title,
            "props": props or {},
        },
    }


def feature_collection(features: list[dict[str, Any]]) -> dict[str, Any]:
    return {"type": "FeatureCollection", "features": features}


def grid_points(bbox: list[float], step: float = 0.5) -> list[tuple[float, float]]:
    """Generate lon/lat sample points across a bbox for weather/risk grids."""
    west, south, east, north = bbox
    points: list[tuple[float, float]] = []
    lat = south
    # Cap density for free API friendliness
    max_points = 25
    while lat <= north + 1e-9:
        lon = west
        while lon <= east + 1e-9:
            points.append((round(lon, 4), round(lat, 4)))
            lon += step
            if len(points) >= max_points:
                return points
        lat += step
    return points
