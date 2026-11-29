import re

CONFIG_ENTRY_VERSION = 3
DOMAIN = "lelight"
LEGACY_ENTITY_UNIQUE_ID = "lelight_light"

CONF_HOST = "host"
CONF_LIGHT_MODE = "light_mode"
CONF_GROUP_ID = "group_id"
LIGHT_MODE_BRIGHTNESS = "brightness"
LIGHT_MODE_COLOR_TEMP = "color_temp"


def normalize_host(host: str) -> str:
    host = host.strip()
    if re.fullmatch(r"[0-9a-fA-F]{8}", host) is None:
        raise ValueError("The LeLight ID must contain eight hexadecimal characters")
    return host.upper()


def normalize_group_id(group_id: int | float) -> int:
    if (
        isinstance(group_id, bool)
        or not isinstance(group_id, (int, float))
        or not 0 <= group_id <= 255
        or group_id != int(group_id)
    ):
        raise ValueError("The group ID must be an integer between 0 and 255")
    return int(group_id)


def make_entity_unique_id(host: str, group_id: int) -> str:
    return f"{DOMAIN}_{host}_{group_id}"


def make_device_identifier(host: str, group_id: int) -> tuple[str, str]:
    return DOMAIN, f"{host}_{group_id}"
