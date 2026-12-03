"""Climate entity for TCL Legacy AC."""
from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    SWING_BOTH,
    SWING_HORIZONTAL,
    SWING_OFF,
    SWING_VERTICAL,
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo, format_mac
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import TclCoordinator
from .const import DOMAIN, FAN_MODES, MAX_TEMP, MIN_TEMP

HA_TO_MODE = {
    HVACMode.COOL: "cool",
    HVACMode.HEAT: "heat",
    HVACMode.DRY: "dry",
    HVACMode.FAN_ONLY: "fan_only",
    HVACMode.AUTO: "auto",
}
MODE_TO_HA = {v: k for k, v in HA_TO_MODE.items()}


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([TclClimate(entry.runtime_data, entry)])


class TclClimate(CoordinatorEntity[TclCoordinator], ClimateEntity):
    _attr_has_entity_name = True
    _attr_name = None
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_target_temperature_step = 1
    _attr_min_temp = MIN_TEMP
    _attr_max_temp = MAX_TEMP
    _attr_hvac_modes = [HVACMode.OFF, *HA_TO_MODE]
    _attr_translation_key = "ac"
    _attr_fan_modes = FAN_MODES
    _attr_swing_modes = [SWING_OFF, SWING_VERTICAL, SWING_HORIZONTAL, SWING_BOTH]
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.FAN_MODE
        | ClimateEntityFeature.SWING_MODE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )

    def __init__(self, coordinator: TclCoordinator, entry) -> None:
        super().__init__(coordinator)
        mac = format_mac(entry.data["mac"])
        self._attr_unique_id = mac
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, mac)},
            connections={(CONNECTION_NETWORK_MAC, mac)},
            name=entry.title,
            manufacturer="TCL",
            model="Air conditioner (BroadLink 0x4E2E module)",
        )

    @property
    def hvac_mode(self) -> HVACMode | None:
        s = self.coordinator.data
        if s is None:
            return None
        if not s.power:
            return HVACMode.OFF
        return MODE_TO_HA.get(s.mode)

    @property
    def target_temperature(self) -> float | None:
        return self.coordinator.data.target_temp if self.coordinator.data else None

    @property
    def current_temperature(self) -> float | None:
        return self.coordinator.data.room_temp if self.coordinator.data else None

    @property
    def fan_mode(self) -> str | None:
        return self.coordinator.data.fan if self.coordinator.data else None

    @property
    def swing_mode(self) -> str | None:
        s = self.coordinator.data
        if s is None:
            return None
        if s.vswing and s.hswing:
            return SWING_BOTH
        if s.vswing:
            return SWING_VERTICAL
        if s.hswing:
            return SWING_HORIZONTAL
        return SWING_OFF

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        s = self.coordinator.data
        return {"raw_status": s.raw} if s else {}

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if hvac_mode == HVACMode.OFF:
            await self.coordinator.async_apply(power=False)
        else:
            await self.coordinator.async_apply(power=True, mode=HA_TO_MODE[hvac_mode])

    async def async_turn_on(self) -> None:
        await self.coordinator.async_apply(power=True)

    async def async_turn_off(self) -> None:
        await self.coordinator.async_apply(power=False)

    async def async_set_temperature(self, **kwargs: Any) -> None:
        changes: dict[str, Any] = {}
        if (temp := kwargs.get(ATTR_TEMPERATURE)) is not None:
            changes["target_temp"] = int(round(temp))
        if (mode := kwargs.get("hvac_mode")) is not None:
            if mode == HVACMode.OFF:
                changes["power"] = False
            else:
                changes.update(power=True, mode=HA_TO_MODE[mode])
        if changes:
            await self.coordinator.async_apply(**changes)

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        await self.coordinator.async_apply(fan=fan_mode)

    async def async_set_swing_mode(self, swing_mode: str) -> None:
        await self.coordinator.async_apply(
            vswing=swing_mode in (SWING_VERTICAL, SWING_BOTH),
            hswing=swing_mode in (SWING_HORIZONTAL, SWING_BOTH),
        )
