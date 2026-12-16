"""Koordinátory aktualizace dat."""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import GolemioAuthError, GolemioClient, GolemioError
from .const import (
    CONF_STATION_ID,
    CONF_STATION_LAT,
    CONF_STATION_LNG,
    DOMAIN,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL_MIN,
)

_LOGGER = logging.getLogger(__name__)


class AirQualityCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Stahuje poslední měření vybrané stanice ČHMÚ."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: GolemioClient) -> None:
        super().__init__(hass, _LOGGER, name=f"{DOMAIN}_air", update_interval=timedelta(
                minutes=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_MIN)
            ))
        self.entry = entry
        self.client = client
        self.index_types: dict[str, dict[str, Any]] = {}
        self.component_types: dict[str, dict[str, Any]] = {}

    async def _async_setup(self) -> None:
        try:
            self.index_types = {
                i["index_code"]: i for i in await self.client.air_index_types() if i.get("index_code")
            }
            self.component_types = {
                c["component_code"]: c
                for c in await self.client.air_component_types()
                if c.get("component_code")
            }
        except GolemioAuthError as err:
            raise ConfigEntryAuthFailed from err
        except GolemioError as err:
            raise UpdateFailed(err) from err

    async def _async_update_data(self) -> dict[str, Any]:
        if not self.index_types:
            await self._async_setup()
        lat = self.entry.data[CONF_STATION_LAT]
        lng = self.entry.data[CONF_STATION_LNG]
        sid = self.entry.data[CONF_STATION_ID]
        try:
            # Malý okruh kolem stanice (hustota stanic je nízká), pak záloha.
            for rng in (200, 3000):
                feats = await self.client.air_stations_near(lat, lng, range_m=rng, limit=20)
                for f in feats:
                    if f["properties"]["id"] == sid:
                        return self._parse(f)
        except GolemioAuthError as err:
            raise ConfigEntryAuthFailed from err
        except GolemioError as err:
            raise UpdateFailed(err) from err
        raise UpdateFailed(f"Stanice {sid} nebyla v odpovědi API nalezena")

    def _parse(self, feature: dict[str, Any]) -> dict[str, Any]:
        props = feature["properties"]
        meas = props.get("measurement") or {}
        components: dict[str, float] = {}
        for c in meas.get("components") or []:
            at = c.get("averaged_time") or {}
            if c.get("type") and at.get("value") is not None:
                components[c["type"]] = at["value"]
        return {
            "index": meas.get("AQ_hourly_index"),
            "components": components,
            "updated_at": props.get("updated_at"),
            "active": props.get("active"),
            "district": props.get("district"),
        }
