"""Senzory: index kvality ovzduší, složky a (volitelně) mikroklima."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import CONF_STATION_NAME, DOMAIN
from .coordinator import AirQualityCoordinator

# kód složky -> (device_class, jednotka z API se použije, pokud je k dispozici)
AIR_DEVICE_CLASS = {
    "PM10": SensorDeviceClass.PM10,
    "PM2_5": SensorDeviceClass.PM25,
    "PM2.5": SensorDeviceClass.PM25,
    "NO2": SensorDeviceClass.NITROGEN_DIOXIDE,
    "O3": SensorDeviceClass.OZONE,
    "SO2": SensorDeviceClass.SULPHUR_DIOXIDE,
    "CO": SensorDeviceClass.CO,
}


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    air: AirQualityCoordinator = hass.data[DOMAIN][entry.entry_id]
    known: set[str] = set()

    entities: list[SensorEntity] = [AirIndexSensor(air, entry)]

    @callback
    def _add_new_components() -> None:
        new = [
            AirComponentSensor(air, entry, code)
            for code in air.data["components"]
            if code not in known
        ]
        known.update(e.code for e in new)
        if new:
            add(new)

    add(entities)
    _add_new_components()
    entry.async_on_unload(air.async_add_listener(_add_new_components))



class _Base(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, entry: ConfigEntry, device_key: str, device_name: str) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_{device_key}")},
            name=device_name,
            manufacturer="Golemio / ČHMÚ",
        )


class AirIndexSensor(_Base, SensorEntity):
    """Hlavní entita: hodinový index kvality ovzduší (1A–5C) nejbližší stanice."""

    _attr_translation_key = "air_index"
    _attr_icon = "mdi:air-filter"

    def __init__(self, coordinator: AirQualityCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "air", f"Kvalita ovzduší – {entry.data[CONF_STATION_NAME]}")
        self._attr_unique_id = f"{entry.entry_id}_air_index"

    @property
    def native_value(self) -> str | None:
        return self.coordinator.data.get("index")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        d = self.coordinator.data
        t = self.coordinator.index_types.get(d.get("index") or "", {})
        attrs: dict[str, Any] = {
            "station": self._entry.data[CONF_STATION_NAME],
            "popis": t.get("description_cs"),
            "description": t.get("description_en"),
            "barva": f'#{t["color"]}' if t.get("color") else None,
            "naměřeno": d.get("updated_at"),
            "městská_část": d.get("district"),
        }
        attrs.update({f"složka_{k}": v for k, v in d["components"].items()})
        return attrs


class AirComponentSensor(_Base, SensorEntity):
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: AirQualityCoordinator, entry: ConfigEntry, code: str) -> None:
        super().__init__(coordinator, entry, "air", f"Kvalita ovzduší – {entry.data[CONF_STATION_NAME]}")
        self.code = code
        ct = coordinator.component_types.get(code, {})
        self._attr_unique_id = f"{entry.entry_id}_air_{code}"
        self._attr_name = ct.get("description_cs") or code
        self._attr_native_unit_of_measurement = ct.get("unit") or "µg/m³"
        self._attr_device_class = AIR_DEVICE_CLASS.get(code)

    @property
    def available(self) -> bool:
        return super().available and self.code in self.coordinator.data["components"]

    @property
    def native_value(self) -> float | None:
        return self.coordinator.data["components"].get(self.code)
