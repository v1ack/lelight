from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
)

from .const import (
    CONF_GROUP_ID,
    CONF_GROUP_NAME,
    CONF_LIGHT_MODE,
    DOMAIN,
    LIGHT_MODE_COLOR_TEMP,
    make_entity_unique_id,
    LEGACY_ENTITY_UNIQUE_ID,
)
from .light import LeLight

PLATFORMS: list[str] = ["light"]

CONFIG_ENTRY_VERSION = 2


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate old config entries."""

    if entry.version > CONFIG_ENTRY_VERSION:
        return False

    if entry.version == 1:
        data = dict(entry.data)

        data.setdefault(CONF_LIGHT_MODE, LIGHT_MODE_COLOR_TEMP)
        data.setdefault(CONF_GROUP_ID, 0)
        data.setdefault(CONF_GROUP_NAME, "")

        host = data["host"]
        group_id = data[CONF_GROUP_ID]

        new_unique_id = make_entity_unique_id(host, group_id)

        entity_registry = er.async_get(hass)

        for entity in er.async_entries_for_config_entry(
                entity_registry,
                entry.entry_id,
        ):
            if entity.unique_id == LEGACY_ENTITY_UNIQUE_ID:
                entity_registry.async_update_entity(
                    entity.entity_id,
                    new_unique_id=new_unique_id,
                )

        device_registry = dr.async_get(hass)
        old_identifier = (DOMAIN, host)
        new_identifier = (DOMAIN, f"{host}_{group_id}")

        for device in dr.async_entries_for_config_entry(
                device_registry,
                entry.entry_id,
        ):
            if old_identifier not in device.identifiers:
                continue

            identifiers = set(device.identifiers)
            identifiers.remove(old_identifier)
            identifiers.add(new_identifier)

            device_registry.async_update_device(
                device.id,
                new_identifiers=identifiers,
            )

        hass.config_entries.async_update_entry(
            entry,
            data=data,
            version=CONFIG_ENTRY_VERSION,
        )

    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = LeLight(
        entry.data["host"],
        entry.data.get(CONF_LIGHT_MODE, LIGHT_MODE_COLOR_TEMP),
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
