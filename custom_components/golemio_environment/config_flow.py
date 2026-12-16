"""Config flow: API klíč + poloha (z HA, lze změnit) -> výběr nejbližší stanice.

Options flow: interval aktualizace (min. 15 min), poloha a výběr stanice.
"""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import GolemioAuthError, GolemioClient, GolemioError, haversine_m
from .const import (
    CONF_API_KEY,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_SCAN_INTERVAL,
    CONF_STATION_ID,
    CONF_STATION_LAT,
    CONF_STATION_LNG,
    CONF_STATION_NAME,
    DEFAULT_SCAN_INTERVAL_MIN,
    DOMAIN,
    MAX_SCAN_INTERVAL_MIN,
    MIN_SCAN_INTERVAL_MIN,
    NEAREST_STATIONS_LIMIT,
)

INTERVAL_VALIDATOR = vol.All(
    vol.Coerce(int), vol.Range(min=MIN_SCAN_INTERVAL_MIN, max=MAX_SCAN_INTERVAL_MIN)
)


async def _find_stations(
    client: GolemioClient, lat: float, lng: float
) -> dict[str, dict[str, Any]]:
    """Nejbližší aktivní stanice (id -> info), seřazené podle vzdálenosti."""
    feats = await client.air_stations_near(lat, lng, limit=50)
    rows = []
    for f in feats:
        p = f["properties"]
        if not p.get("active", True):
            continue
        slng, slat = f["geometry"]["coordinates"][:2]
        rows.append((haversine_m(lat, lng, slat, slng), p, slat, slng))
    rows.sort(key=lambda r: r[0])
    return {
        p["id"]: {
            "label": f'{p["name"]} ({p["id"]}) – {d / 1000:.1f} km',
            "name": p["name"],
            "lat": slat,
            "lng": slng,
        }
        for d, p, slat, slng in rows[:NEAREST_STATIONS_LIMIT]
    }


class GolemioConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._options: dict[str, Any] = {}
        self._stations: dict[str, dict[str, Any]] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return GolemioOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            client = GolemioClient(async_get_clientsession(self.hass), user_input[CONF_API_KEY].strip())
            try:
                self._stations = await _find_stations(
                    client, user_input[CONF_LATITUDE], user_input[CONF_LONGITUDE]
                )
            except GolemioAuthError:
                errors["base"] = "invalid_auth"
            except GolemioError:
                errors["base"] = "cannot_connect"
            else:
                if not self._stations:
                    errors["base"] = "no_stations"
                else:
                    self._data = {
                        CONF_API_KEY: user_input[CONF_API_KEY].strip(),
                        CONF_LATITUDE: user_input[CONF_LATITUDE],
                        CONF_LONGITUDE: user_input[CONF_LONGITUDE],
                    }
                    self._options = {CONF_SCAN_INTERVAL: user_input[CONF_SCAN_INTERVAL]}
                    return await self.async_step_station()
        d = user_input or {}
        schema = vol.Schema(
            {
                vol.Required(CONF_API_KEY, default=d.get(CONF_API_KEY, "")): str,
                vol.Required(
                    CONF_LATITUDE, default=d.get(CONF_LATITUDE, self.hass.config.latitude)
                ): vol.Coerce(float),
                vol.Required(
                    CONF_LONGITUDE, default=d.get(CONF_LONGITUDE, self.hass.config.longitude)
                ): vol.Coerce(float),
                vol.Required(
                    CONF_SCAN_INTERVAL, default=d.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_MIN)
                ): INTERVAL_VALIDATOR,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_station(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            sid = user_input[CONF_STATION_ID]
            st = self._stations[sid]
            await self.async_set_unique_id(sid)
            self._abort_if_unique_id_configured()
            self._data.update(
                {
                    CONF_STATION_ID: sid,
                    CONF_STATION_NAME: st["name"],
                    CONF_STATION_LAT: st["lat"],
                    CONF_STATION_LNG: st["lng"],
                }
            )
            return self.async_create_entry(title=st["name"], data=self._data, options=self._options)
        return self.async_show_form(
            step_id="station",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_STATION_ID, default=next(iter(self._stations))): vol.In(
                        {k: v["label"] for k, v in self._stations.items()}
                    )
                }
            ),
        )


class GolemioOptionsFlow(OptionsFlow):
    """Změna intervalu, polohy a stanice."""

    def __init__(self) -> None:
        self._stations: dict[str, dict[str, Any]] = {}
        self._new: dict[str, Any] = {}

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self.config_entry
        errors: dict[str, str] = {}
        if user_input is not None:
            client = GolemioClient(async_get_clientsession(self.hass), entry.data[CONF_API_KEY])
            try:
                self._stations = await _find_stations(
                    client, user_input[CONF_LATITUDE], user_input[CONF_LONGITUDE]
                )
            except GolemioAuthError:
                errors["base"] = "invalid_auth"
            except GolemioError:
                errors["base"] = "cannot_connect"
            else:
                if not self._stations:
                    errors["base"] = "no_stations"
                else:
                    self._new = user_input
                    return await self.async_step_station()
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_MIN),
                ): INTERVAL_VALIDATOR,
                vol.Required(
                    CONF_LATITUDE, default=entry.data.get(CONF_LATITUDE, self.hass.config.latitude)
                ): vol.Coerce(float),
                vol.Required(
                    CONF_LONGITUDE, default=entry.data.get(CONF_LONGITUDE, self.hass.config.longitude)
                ): vol.Coerce(float),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)

    async def async_step_station(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self.config_entry
        if user_input is not None:
            sid = user_input[CONF_STATION_ID]
            st = self._stations[sid]
            self.hass.config_entries.async_update_entry(
                entry,
                data={
                    **entry.data,
                    CONF_LATITUDE: self._new[CONF_LATITUDE],
                    CONF_LONGITUDE: self._new[CONF_LONGITUDE],
                    CONF_STATION_ID: sid,
                    CONF_STATION_NAME: st["name"],
                    CONF_STATION_LAT: st["lat"],
                    CONF_STATION_LNG: st["lng"],
                },
                title=st["name"],
            )
            return self.async_create_entry(data={CONF_SCAN_INTERVAL: self._new[CONF_SCAN_INTERVAL]})
        current = entry.data[CONF_STATION_ID]
        default = current if current in self._stations else next(iter(self._stations))
        return self.async_show_form(
            step_id="station",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_STATION_ID, default=default): vol.In(
                        {k: v["label"] for k, v in self._stations.items()}
                    )
                }
            ),
        )
