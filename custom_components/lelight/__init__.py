from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import (
    CONF_GROUP_ID,
    CONF_GROUP_NAME,
    CONF_LIGHT_MODE,
    DOMAIN,
    LIGHT_MODE_BRIGHTNESS,
)
from .light import LeLight

PLATFORMS: list[str] = ["light"]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = LeLight(
        entry.data["host"],
        entry.data.get(CONF_LIGHT_MODE, LIGHT_MODE_BRIGHTNESS),
        entry.data.get(CONF_GROUP_ID, 0),
        entry.data.get(CONF_GROUP_NAME, ""),
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)

    return unload_ok
