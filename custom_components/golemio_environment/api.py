"""Klient pro Golemio Output Gateway API."""
from __future__ import annotations

import math
from typing import Any

import aiohttp

from .const import BASE_URL


class GolemioError(Exception):
    """Obecná chyba API."""


class GolemioAuthError(GolemioError):
    """Neplatný API klíč."""


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Vzdálenost dvou bodů v metrech."""
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = p2 - p1
    dl = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


class GolemioClient:
    """Tenký klient nad aiohttp."""

    def __init__(self, session: aiohttp.ClientSession, api_key: str) -> None:
        self._session = session
        self._headers = {"X-Access-Token": api_key, "Accept": "application/json"}

    async def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        try:
            async with self._session.get(
                f"{BASE_URL}{path}",
                params=params,
                headers=self._headers,
                timeout=aiohttp.ClientTimeout(total=30),
            ) as resp:
                if resp.status in (401, 403):
                    raise GolemioAuthError("Neplatný API klíč")
                if resp.status >= 400:
                    raise GolemioError(f"HTTP {resp.status} pro {path}")
                return await resp.json(content_type=None)
        except aiohttp.ClientError as err:
            raise GolemioError(f"Chyba spojení: {err}") from err

    # ---- Kvalita ovzduší (ČHMÚ stanice) ----
    async def air_stations_near(
        self, lat: float, lng: float, range_m: int | None = None, limit: int = 50
    ) -> list[dict[str, Any]]:
        """Stanice seřazené podle vzdálenosti od bodu (GeoJSON features)."""
        params: dict[str, Any] = {"latlng": f"{lat},{lng}", "limit": limit}
        if range_m:
            params["range"] = range_m
        data = await self._get("/v2/airqualitystations", params)
        return data.get("features", [])

    async def air_index_types(self) -> list[dict[str, Any]]:
        return await self._get("/v2/airqualitystations/indextypes")

    async def air_component_types(self) -> list[dict[str, Any]]:
        return await self._get("/v2/airqualitystations/componenttypes")
