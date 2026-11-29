from logging import getLogger
from hashlib import sha1
from typing import Any

import voluptuous as vol
from homeassistant import config_entries, exceptions
from homeassistant.core import HomeAssistant
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
)

from .const import (
    CONF_GROUP_ID,
    CONF_LIGHT_MODE,
    DOMAIN,
    LIGHT_MODE_BRIGHTNESS,
    LIGHT_MODE_COLOR_TEMP,
)

logger = getLogger(DOMAIN)

DATA_SCHEMA = vol.Schema(
    {
        vol.Required("host"): str,
        vol.Optional(CONF_GROUP_ID, default=0): NumberSelector(
            NumberSelectorConfig(
                min=0,
                max=255,
                step=1,
                mode=NumberSelectorMode.BOX,
            )
        ),
        vol.Required(
            CONF_LIGHT_MODE,
            default=LIGHT_MODE_BRIGHTNESS,
        ): SelectSelector(
            SelectSelectorConfig(
                options=[
                    LIGHT_MODE_BRIGHTNESS,
                    LIGHT_MODE_COLOR_TEMP,
                ],
                translation_key="light_type",
            )
        ),
    }
)



async def validate_input(hass: HomeAssistant, data: dict) -> dict[str, Any]:
    data["host"] = data["host"].strip()

    if len(data["host"]) != 8:
        raise InvalidHost("Host name must be 8 characters long")

    return {"title": data["host"]}


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Hello World."""

    VERSION = 2
    CONNECTION_CLASS = config_entries.CONN_CLASS_LOCAL_PUSH

    async def async_step_user(self, user_input=None):
        """Handle the initial step."""
        errors = {}
        if user_input is not None:
            try:
                info = await validate_input(self.hass, user_input)

                return self.async_create_entry(title=info["title"], data=user_input)
            except InvalidHost:
                errors["host"] = "cannot_connect"
            except Exception:  # pylint: disable=broad-except
                logger.exception("Unexpected exception")
                errors["base"] = "unknown"

        return self.async_show_form(
            step_id="user", data_schema=DATA_SCHEMA, errors=errors
        )


class InvalidHost(exceptions.HomeAssistantError):
    """Error to indicate there is an invalid hostname."""
