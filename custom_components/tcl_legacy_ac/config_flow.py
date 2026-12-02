"""Config flow for TCL Legacy AC."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_MAC, CONF_NAME
from homeassistant.helpers.device_registry import format_mac

from .api import TclError, TclLegacyAc, discover
from .const import DEVTYPE, DOMAIN


class TclLegacyAcConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            try:
                mac, devtype = await self.hass.async_add_executor_job(discover, host)
            except Exception:  # noqa: BLE001
                errors["base"] = "cannot_connect"
            else:
                if devtype != DEVTYPE:
                    errors["base"] = "unsupported_device"
                else:
                    client = TclLegacyAc(host, mac)
                    try:
                        await self.hass.async_add_executor_job(client.get_state)
                    except TclError:
                        errors["base"] = "no_response"
                    else:
                        await self.async_set_unique_id(format_mac(mac.hex()))
                        self._abort_if_unique_id_configured(updates={CONF_HOST: host})
                        return self.async_create_entry(
                            title=user_input.get(CONF_NAME) or "TCL AC",
                            data={CONF_HOST: host, CONF_MAC: mac.hex()},
                        )
        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=(user_input or {}).get(CONF_HOST, "")): str,
                vol.Optional(CONF_NAME, default=(user_input or {}).get(CONF_NAME, "TCL AC")): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
