"""Track per-source fetch health for the UI dashboard."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from . import cache

SOURCES = ("earthquakes", "events", "fires", "weather", "air_quality", "risk")


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load() -> dict[str, Any]:
    data = cache.get_json("source_health")
    if isinstance(data, dict) and isinstance(data.get("sources"), dict):
        return data
    return {"updated_at": None, "sources": {}}


def record(
    source: str,
    *,
    ok: bool,
    message: str | None = None,
    count: int | None = None,
) -> None:
    state = _load()
    sources = state.setdefault("sources", {})
    prev = sources.get(source) or {}
    entry = {
        "ok": bool(ok),
        "message": (message or "")[:400],
        "count": count if count is not None else prev.get("count"),
        "updated_at": _utcnow(),
        "last_ok_at": prev.get("last_ok_at"),
        "last_error_at": prev.get("last_error_at"),
        "fail_streak": int(prev.get("fail_streak") or 0),
    }
    if ok:
        entry["last_ok_at"] = entry["updated_at"]
        entry["fail_streak"] = 0
        if not entry["message"]:
            entry["message"] = "ok"
    else:
        entry["last_error_at"] = entry["updated_at"]
        entry["fail_streak"] = int(prev.get("fail_streak") or 0) + 1
    sources[source] = entry
    state["updated_at"] = entry["updated_at"]
    cache.set_json("source_health", state)


def snapshot() -> dict[str, Any]:
    state = _load()
    # Ensure all known sources appear
    for key in SOURCES:
        state.setdefault("sources", {}).setdefault(
            key,
            {
                "ok": None,
                "message": "waiting",
                "count": None,
                "updated_at": None,
                "last_ok_at": None,
                "last_error_at": None,
                "fail_streak": 0,
            },
        )
    return state
