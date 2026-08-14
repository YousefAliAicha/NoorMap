"""Shared ingest utilities."""

from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)

DEFAULT_HEADERS = {
    "User-Agent": "Noormap/1.0 (open-source disaster map; https://github.com/noormap)",
    "Accept": "application/json",
}


async def fetch_json(url: str, *, params: dict[str, Any] | None = None, timeout: float = 45.0) -> Any:
    async with httpx.AsyncClient(timeout=timeout, headers=DEFAULT_HEADERS, follow_redirects=True) as client:
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        return resp.json()


async def fetch_text(url: str, *, params: dict[str, Any] | None = None, timeout: float = 45.0) -> str:
    async with httpx.AsyncClient(timeout=timeout, headers=DEFAULT_HEADERS, follow_redirects=True) as client:
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        return resp.text
