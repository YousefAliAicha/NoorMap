"""Simple JSON file cache for free-tier / cold-start resilience."""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import CACHE_DIR

logger = logging.getLogger(__name__)

_lock = threading.Lock()
DB_PATH = CACHE_DIR / "noormap.db"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def init_db() -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    with _lock:
        conn = sqlite3.connect(DB_PATH)
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS cache_blobs (
                    key TEXT PRIMARY KEY,
                    updated_at TEXT NOT NULL,
                    payload TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS alert_history (
                    alert_key TEXT PRIMARY KEY,
                    first_seen TEXT NOT NULL,
                    last_seen TEXT NOT NULL,
                    type TEXT,
                    severity TEXT,
                    title TEXT,
                    title_ar TEXT,
                    region_id TEXT,
                    region TEXT,
                    region_ar TEXT,
                    lon REAL,
                    lat REAL,
                    tip_en TEXT,
                    tip_ar TEXT,
                    props TEXT
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_alert_history_last ON alert_history(last_seen)"
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS brief_archive (
                    day_key TEXT PRIMARY KEY,
                    archived_at TEXT NOT NULL,
                    payload TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS citizen_reports (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    note TEXT,
                    lon REAL,
                    lat REAL,
                    region_id TEXT,
                    status TEXT NOT NULL DEFAULT 'pending',
                    payload TEXT
                )
                """
            )
            conn.commit()
        finally:
            conn.close()


def set_json(key: str, payload: Any) -> None:
    data = json.dumps(payload, ensure_ascii=False)
    with _lock:
        conn = sqlite3.connect(DB_PATH)
        try:
            conn.execute(
                """
                INSERT INTO cache_blobs(key, updated_at, payload)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    updated_at = excluded.updated_at,
                    payload = excluded.payload
                """,
                (key, _utcnow(), data),
            )
            conn.commit()
        finally:
            conn.close()

    # Mirror to file for easy inspection / backup
    path = CACHE_DIR / f"{key}.json"
    try:
        path.write_text(data, encoding="utf-8")
    except OSError as exc:
        logger.debug("File cache write failed for %s: %s", key, exc)


def get_json(key: str, default: Any = None) -> Any:
    with _lock:
        conn = sqlite3.connect(DB_PATH)
        try:
            row = conn.execute(
                "SELECT payload FROM cache_blobs WHERE key = ?", (key,)
            ).fetchone()
        finally:
            conn.close()
    if not row:
        # Fallback to file cache (cold start before DB init edge cases)
        path = CACHE_DIR / f"{key}.json"
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                return default
        return default
    try:
        return json.loads(row[0])
    except json.JSONDecodeError:
        return default


def get_meta(key: str) -> dict[str, Any] | None:
    with _lock:
        conn = sqlite3.connect(DB_PATH)
        try:
            row = conn.execute(
                "SELECT updated_at FROM cache_blobs WHERE key = ?", (key,)
            ).fetchone()
        finally:
            conn.close()
    if not row:
        return None
    return {"key": key, "updated_at": row[0]}


def empty_feature_collection() -> dict[str, Any]:
    return {"type": "FeatureCollection", "features": []}


def record_alert_history(alerts: list[dict[str, Any]], *, keep_days: int = 7) -> None:
    """Upsert active alerts into a rolling history window for trend viewing."""
    now = _utcnow()
    with _lock:
        conn = sqlite3.connect(DB_PATH)
        try:
            for alert in alerts:
                key = str(alert.get("id") or f"{alert.get('type')}:{alert.get('region_id')}:{alert.get('severity')}")
                props = json.dumps(alert.get("props") or {}, ensure_ascii=False)
                row = conn.execute(
                    "SELECT first_seen FROM alert_history WHERE alert_key = ?", (key,)
                ).fetchone()
                if row:
                    conn.execute(
                        """
                        UPDATE alert_history SET
                            last_seen = ?,
                            severity = ?,
                            title = ?,
                            title_ar = ?,
                            region_id = ?,
                            region = ?,
                            region_ar = ?,
                            lon = ?,
                            lat = ?,
                            tip_en = ?,
                            tip_ar = ?,
                            props = ?
                        WHERE alert_key = ?
                        """,
                        (
                            now,
                            alert.get("severity"),
                            alert.get("title"),
                            alert.get("title_ar"),
                            alert.get("region_id"),
                            alert.get("region"),
                            alert.get("region_ar"),
                            alert.get("lon"),
                            alert.get("lat"),
                            alert.get("tip_en"),
                            alert.get("tip_ar"),
                            props,
                            key,
                        ),
                    )
                else:
                    conn.execute(
                        """
                        INSERT INTO alert_history(
                            alert_key, first_seen, last_seen, type, severity,
                            title, title_ar, region_id, region, region_ar,
                            lon, lat, tip_en, tip_ar, props
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            key,
                            now,
                            now,
                            alert.get("type"),
                            alert.get("severity"),
                            alert.get("title"),
                            alert.get("title_ar"),
                            alert.get("region_id"),
                            alert.get("region"),
                            alert.get("region_ar"),
                            alert.get("lon"),
                            alert.get("lat"),
                            alert.get("tip_en"),
                            alert.get("tip_ar"),
                            props,
                        ),
                    )
            cutoff = datetime.now(timezone.utc).timestamp() - keep_days * 86400
            cutoff_iso = datetime.fromtimestamp(cutoff, tz=timezone.utc).isoformat()
            conn.execute("DELETE FROM alert_history WHERE last_seen < ?", (cutoff_iso,))
            conn.commit()
        finally:
            conn.close()


def get_alert_history(
    *, days: int = 7, region_id: str | None = None, limit: int = 200
) -> list[dict[str, Any]]:
    days = max(1, min(int(days), 30))
    cutoff = datetime.now(timezone.utc).timestamp() - days * 86400
    cutoff_iso = datetime.fromtimestamp(cutoff, tz=timezone.utc).isoformat()
    with _lock:
        conn = sqlite3.connect(DB_PATH)
        try:
            if region_id:
                rows = conn.execute(
                    """
                    SELECT alert_key, first_seen, last_seen, type, severity,
                           title, title_ar, region_id, region, region_ar,
                           lon, lat, tip_en, tip_ar, props
                    FROM alert_history
                    WHERE last_seen >= ? AND region_id = ?
                    ORDER BY last_seen DESC
                    LIMIT ?
                    """,
                    (cutoff_iso, region_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT alert_key, first_seen, last_seen, type, severity,
                           title, title_ar, region_id, region, region_ar,
                           lon, lat, tip_en, tip_ar, props
                    FROM alert_history
                    WHERE last_seen >= ?
                    ORDER BY last_seen DESC
                    LIMIT ?
                    """,
                    (cutoff_iso, limit),
                ).fetchall()
        finally:
            conn.close()

    out: list[dict[str, Any]] = []
    for row in rows:
        try:
            props = json.loads(row[14] or "{}")
        except json.JSONDecodeError:
            props = {}
        out.append(
            {
                "id": row[0],
                "first_seen": row[1],
                "last_seen": row[2],
                "type": row[3],
                "severity": row[4],
                "title": row[5],
                "title_ar": row[6],
                "region_id": row[7],
                "region": row[8],
                "region_ar": row[9],
                "lon": row[10],
                "lat": row[11],
                "tip_en": row[12],
                "tip_ar": row[13],
                "props": props,
            }
        )
    return out


def archive_brief(payload: dict[str, Any], *, day_key: str | None = None) -> str:
    day = day_key or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    now = _utcnow()
    data = json.dumps(payload, ensure_ascii=False)
    with _lock:
        conn = sqlite3.connect(DB_PATH)
        try:
            conn.execute(
                """
                INSERT INTO brief_archive(day_key, archived_at, payload)
                VALUES (?, ?, ?)
                ON CONFLICT(day_key) DO UPDATE SET
                    archived_at = excluded.archived_at,
                    payload = excluded.payload
                """,
                (day, now, data),
            )
            # Keep ~30 days
            conn.execute(
                """
                DELETE FROM brief_archive WHERE day_key < date('now', '-30 day')
                """
            )
            conn.commit()
        finally:
            conn.close()
    return day


def list_brief_archive(*, days: int = 14) -> list[dict[str, Any]]:
    days = max(1, min(int(days), 60))
    with _lock:
        conn = sqlite3.connect(DB_PATH)
        try:
            rows = conn.execute(
                """
                SELECT day_key, archived_at, payload
                FROM brief_archive
                ORDER BY day_key DESC
                LIMIT ?
                """,
                (days,),
            ).fetchall()
        finally:
            conn.close()
    out = []
    for day_key, archived_at, payload in rows:
        try:
            brief = json.loads(payload)
        except json.JSONDecodeError:
            brief = {}
        out.append({"day": day_key, "archived_at": archived_at, "brief": brief})
    return out


def add_citizen_report(report: dict[str, Any]) -> dict[str, Any]:
    rid = str(report.get("id") or f"r-{_utcnow()}")
    now = _utcnow()
    payload = json.dumps(report, ensure_ascii=False)
    with _lock:
        conn = sqlite3.connect(DB_PATH)
        try:
            conn.execute(
                """
                INSERT INTO citizen_reports(id, created_at, kind, note, lon, lat, region_id, status, payload)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rid,
                    now,
                    report.get("kind") or "smoke",
                    (report.get("note") or "")[:500],
                    report.get("lon"),
                    report.get("lat"),
                    report.get("region_id"),
                    report.get("status") or "pending",
                    payload,
                ),
            )
            conn.commit()
        finally:
            conn.close()
    return {**report, "id": rid, "created_at": now, "status": report.get("status") or "pending"}


def list_citizen_reports(*, limit: int = 100) -> list[dict[str, Any]]:
    with _lock:
        conn = sqlite3.connect(DB_PATH)
        try:
            rows = conn.execute(
                """
                SELECT id, created_at, kind, note, lon, lat, region_id, status, payload
                FROM citizen_reports
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        finally:
            conn.close()
    out = []
    for row in rows:
        try:
            payload = json.loads(row[8] or "{}")
        except json.JSONDecodeError:
            payload = {}
        out.append(
            {
                "id": row[0],
                "created_at": row[1],
                "kind": row[2],
                "note": row[3],
                "lon": row[4],
                "lat": row[5],
                "region_id": row[6],
                "status": row[7],
                **{k: v for k, v in payload.items() if k not in {"id", "created_at"}},
            }
        )
    return out
