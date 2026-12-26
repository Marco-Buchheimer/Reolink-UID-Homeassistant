"""Config flow for the Reolink UUID integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

import json
from pathlib import Path

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.hassio import HassioServiceInfo

from .api import ReolinkUuidApi, ReolinkUuidApiError
from .const import CONF_HOST, CONF_PORT, CONF_SSL, CONF_TOKEN, DEFAULT_PORT, DOMAIN

CONNECTION_FILE = Path("/share/reolink_uuid/connection.json")


class ReolinkUuidConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle discovery and manual setup."""

    VERSION = 1

    def __init__(self) -> None:
        self._discovered: dict[str, Any] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            error = await self._async_try_connect(user_input)
            if error:
                errors["base"] = error
            else:
                await self.async_set_unique_id(
                    f"{user_input[CONF_HOST]}:{user_input[CONF_PORT]}"
                )
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="Reolink UUID", data=user_input)

        defaults = self._read_share_defaults()
        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, "")): str,
                vol.Required(CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT)): int,
                vol.Required(CONF_TOKEN, default=defaults.get(CONF_TOKEN, "")): str,
                vol.Optional(CONF_SSL, default=False): bool,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    def _read_share_defaults(self) -> dict[str, Any]:
        if not CONNECTION_FILE.is_file():
            return {}
        try:
            payload = json.loads(CONNECTION_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        return {
            CONF_HOST: payload.get("host", ""),
            CONF_PORT: int(payload.get("port") or DEFAULT_PORT),
            CONF_TOKEN: payload.get("token", ""),
        }

    async def async_step_hassio(
        self, discovery_info: HassioServiceInfo
    ) -> ConfigFlowResult:
        """Handle discovery from the add-on."""
        config = dict(discovery_info.config)
        self._discovered = {
            CONF_HOST: config.get(CONF_HOST),
            CONF_PORT: int(config.get(CONF_PORT) or DEFAULT_PORT),
            CONF_TOKEN: config.get(CONF_TOKEN),
            CONF_SSL: bool(config.get(CONF_SSL, False)),
        }
        await self.async_set_unique_id(
            f"{self._discovered[CONF_HOST]}:{self._discovered[CONF_PORT]}"
        )
        self._abort_if_unique_id_configured()
        return await self.async_step_hassio_confirm()

    async def async_step_hassio_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            error = await self._async_try_connect(self._discovered)
            if error:
                errors["base"] = error
            else:
                return self.async_create_entry(title="Reolink UUID", data=self._discovered)
        return self.async_show_form(
            step_id="hassio_confirm",
            errors=errors,
            description_placeholders={
                "host": str(self._discovered.get(CONF_HOST)),
                "port": str(self._discovered.get(CONF_PORT)),
            },
        )

    async def _async_try_connect(self, data: dict[str, Any]) -> str | None:
        if not data.get(CONF_HOST) or not data.get(CONF_TOKEN):
            return "invalid_config"
        api = ReolinkUuidApi(
            async_get_clientsession(self.hass),
            str(data[CONF_HOST]),
            int(data[CONF_PORT]),
            str(data[CONF_TOKEN]),
            bool(data.get(CONF_SSL, False)),
        )
        try:
            await api.async_health()
        except ReolinkUuidApiError:
            return "cannot_connect"
        return None
