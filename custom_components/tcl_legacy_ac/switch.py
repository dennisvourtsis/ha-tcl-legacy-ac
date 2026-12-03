"""Switches for TCL Legacy AC features."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo, format_mac
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import TclCoordinator
from .const import DOMAIN


@dataclass(frozen=True, kw_only=True)
class TclSwitchDescription(SwitchEntityDescription):
    field: str
    assumed: bool = False


SWITCHES = (
    TclSwitchDescription(key="eco", translation_key="eco", icon="mdi:leaf", field="eco"),
    TclSwitchDescription(key="turbo", translation_key="turbo", icon="mdi:fan-plus", field="turbo"),
    TclSwitchDescription(key="health", translation_key="health", icon="mdi:air-purifier", field="health"),
    TclSwitchDescription(key="sleep", translation_key="sleep", icon="mdi:weather-night", field="sleep", assumed=True),
    TclSwitchDescription(key="quiet", translation_key="quiet", icon="mdi:volume-off", field="quiet", assumed=True),
    TclSwitchDescription(
        key="display", translation_key="display", icon="mdi:monitor", field="display",
        entity_category=EntityCategory.CONFIG,
    ),
)


def _device_info(entry) -> DeviceInfo:
    return DeviceInfo(identifiers={(DOMAIN, format_mac(entry.data["mac"]))})


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: TclCoordinator = entry.runtime_data
    entities: list[SwitchEntity] = [TclFeatureSwitch(coordinator, entry, d) for d in SWITCHES]
    entities.append(TclBeepSwitch(coordinator, entry))
    async_add_entities(entities)


class TclFeatureSwitch(CoordinatorEntity[TclCoordinator], SwitchEntity):
    _attr_has_entity_name = True
    entity_description: TclSwitchDescription

    def __init__(self, coordinator: TclCoordinator, entry, description: TclSwitchDescription) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{format_mac(entry.data['mac'])}_{description.key}"
        self._attr_device_info = _device_info(entry)
        self._attr_assumed_state = description.assumed

    @property
    def is_on(self) -> bool | None:
        s = self.coordinator.data
        return getattr(s, self.entity_description.field) if s else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_apply(**{self.entity_description.field: True})

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_apply(**{self.entity_description.field: False})


class TclBeepSwitch(CoordinatorEntity[TclCoordinator], RestoreEntity, SwitchEntity):
    """Whether commands from Home Assistant make the unit beep (stored locally)."""

    _attr_has_entity_name = True
    _attr_translation_key = "beep"
    _attr_icon = "mdi:volume-high"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: TclCoordinator, entry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{format_mac(entry.data['mac'])}_beep"
        self._attr_device_info = _device_info(entry)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None:
            self.coordinator.client.beep = last.state != "off"

    @property
    def is_on(self) -> bool:
        return self.coordinator.client.beep

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.coordinator.client.beep = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.coordinator.client.beep = False
        self.async_write_ha_state()
