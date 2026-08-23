DOMAIN = "lelight"
LEGACY_ENTITY_UNIQUE_ID = "lelight_light"

CONF_LIGHT_MODE = "light_mode"
CONF_GROUP_ID = "group_id"
CONF_GROUP_NAME = "group_name"
LIGHT_MODE_BRIGHTNESS = "brightness"
LIGHT_MODE_COLOR_TEMP = "color_temp"


def make_entity_unique_id(host: str, group_id: int) -> str:
    return f"{DOMAIN}_{host}_{group_id}"
