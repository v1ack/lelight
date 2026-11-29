from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
)

from .const import (
    CONF_GROUP_ID,
    CONF_HOST,
    CONF_LIGHT_MODE,
    CONFIG_ENTRY_VERSION,
    DOMAIN,
    LIGHT_MODE_BRIGHTNESS,
    LIGHT_MODE_COLOR_TEMP,
    make_entity_unique_id,
    normalize_group_id,
    normalize_host,
)

DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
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


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Configure a LeLight lamp or group."""

    VERSION = CONFIG_ENTRY_VERSION

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the initial step."""
        errors = {}
        if user_input is not None:
            try:
                host = normalize_host(user_input[CONF_HOST])
            except ValueError:
                errors[CONF_HOST] = "invalid_host"
            try:
                group_id = normalize_group_id(user_input.get(CONF_GROUP_ID, 0))
            except ValueError:
                errors[CONF_GROUP_ID] = "invalid_group_id"

            if not errors:
                await self.async_set_unique_id(make_entity_unique_id(host, group_id))
                self._abort_if_unique_id_configured()

                # Older entries may still be waiting for migration.
                for entry in self._async_current_entries():
                    if (
                        entry.data[CONF_HOST].strip().upper() == host
                        and entry.data.get(CONF_GROUP_ID, 0) == group_id
                    ):
                        return self.async_abort(reason="already_configured")

                data = {**user_input, CONF_HOST: host, CONF_GROUP_ID: group_id}
                return self.async_create_entry(title=host, data=data)

        return self.async_show_form(
            step_id="user", data_schema=DATA_SCHEMA, errors=errors
        )
