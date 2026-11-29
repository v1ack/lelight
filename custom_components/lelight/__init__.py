from asyncio import Lock
from logging import getLogger

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
)

from .connector_bluez import BlueZBackend
from .const import (
    CONF_GROUP_ID,
    CONF_HOST,
    CONF_LIGHT_MODE,
    CONFIG_ENTRY_VERSION,
    DOMAIN,
    LEGACY_ENTITY_UNIQUE_ID,
    LIGHT_MODE_COLOR_TEMP,
    make_device_identifier,
    make_entity_unique_id,
    normalize_group_id,
    normalize_host,
)
from .light import LeLight

PLATFORMS = [Platform.LIGHT]
logger = getLogger(DOMAIN)


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate old config entries."""

    if entry.version >= CONFIG_ENTRY_VERSION:
        return entry.version == CONFIG_ENTRY_VERSION

    data = dict(entry.data)
    old_host = data[CONF_HOST]
    old_group_id = data.get(CONF_GROUP_ID, 0)
    try:
        host = normalize_host(old_host)
        group_id = normalize_group_id(old_group_id)
    except ValueError as error:
        logger.error("Cannot migrate LeLight entry %s: %s", entry.entry_id, error)
        return False

    unique_id = make_entity_unique_id(host, group_id)
    device_identifier = make_device_identifier(host, group_id)
    entity_registry = er.async_get(hass)
    device_registry = dr.async_get(hass)

    existing_entry = hass.config_entries.async_entry_for_domain_unique_id(
        DOMAIN, unique_id
    )
    existing_entity_id = entity_registry.async_get_entity_id(
        Platform.LIGHT, DOMAIN, unique_id
    )
    existing_entity = (
        entity_registry.async_get(existing_entity_id) if existing_entity_id else None
    )
    devices = dr.async_entries_for_config_entry(device_registry, entry.entry_id)
    if hasattr(device_registry, "async_get_devices"):
        matching_devices = device_registry.async_get_devices(
            identifiers={device_identifier}
        )
    else:
        existing_device = device_registry.async_get_device(identifiers={device_identifier})
        matching_devices = [existing_device] if existing_device else []
    if (
        (existing_entry is not None and existing_entry.entry_id != entry.entry_id)
        or (
            existing_entity is not None
            and existing_entity.config_entry_id != entry.entry_id
        )
        or any(device not in devices for device in matching_devices)
    ):
        logger.error(
            "Cannot migrate duplicate LeLight entry %s for %s", entry.entry_id, unique_id
        )
        return False

    if entry.version == 1:
        old_unique_id = LEGACY_ENTITY_UNIQUE_ID
        old_device_identifier = (DOMAIN, old_host)
    else:
        # The old IDs included the exact spelling of both saved values.
        old_unique_id = f"{DOMAIN}_{old_host}_{old_group_id}"
        old_device_identifier = (DOMAIN, f"{old_host}_{old_group_id}")

    for entity in er.async_entries_for_config_entry(entity_registry, entry.entry_id):
        if entity.unique_id == old_unique_id and old_unique_id != unique_id:
            entity_registry.async_update_entity(
                entity.entity_id, new_unique_id=unique_id
            )

    if old_device_identifier != device_identifier:
        for device in devices:
            if old_device_identifier in device.identifiers:
                identifiers = set(device.identifiers)
                identifiers.remove(old_device_identifier)
                identifiers.add(device_identifier)
                device_registry.async_update_device(
                    device.id, new_identifiers=identifiers
                )

    data.update({CONF_HOST: host, CONF_GROUP_ID: group_id})
    data.setdefault(CONF_LIGHT_MODE, LIGHT_MODE_COLOR_TEMP)
    hass.config_entries.async_update_entry(
        entry, data=data, version=CONFIG_ENTRY_VERSION, unique_id=unique_id
    )

    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    backend = BlueZBackend(hass.data.setdefault(DOMAIN, Lock()))
    entry.runtime_data = LeLight(
        entry.data[CONF_HOST],
        entry.data.get(CONF_LIGHT_MODE, LIGHT_MODE_COLOR_TEMP),
        entry.data.get(CONF_GROUP_ID, 0),
        backend,
    )

    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except BaseException:
        await backend.close()
        raise
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        await entry.runtime_data.app.backend.close()

    return unload_ok
