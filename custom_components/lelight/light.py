from asyncio import Lock
from functools import cached_property
from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_COLOR_TEMP_KELVIN,
    LightEntity,
    ColorMode,
)
from homeassistant.helpers.entity import DeviceInfo

from .connector import App, BtBackend
from .const import LIGHT_MODE_COLOR_TEMP, make_device_identifier, make_entity_unique_id
from .encoder import Commands


async def async_setup_entry(hass, config_entry, async_add_entities):
    async_add_entities([config_entry.runtime_data])


class LeLight(LightEntity):
    _attr_assumed_state = True
    _attr_should_poll = False
    min_color_temp_kelvin = 3000
    max_color_temp_kelvin = 6400

    def __init__(
        self, host: str, light_mode: str, group_id: int, backend: BtBackend
    ) -> None:
        self._host = host
        self._light_mode = light_mode
        self._group_id = group_id
        self._state = False
        self.app = App(host, backend, group_id)
        self._command_lock = Lock()
        self._brightness = 255
        self._temp = 4700

    @cached_property
    def name(self) -> str:
        return f"LeLight {self._host} group {self._group_id}"

    @property
    def unique_id(self) -> str:
        return make_entity_unique_id(self._host, self._group_id)

    @property
    def color_mode(self) -> ColorMode:
        if self._light_mode == LIGHT_MODE_COLOR_TEMP:
            return ColorMode.COLOR_TEMP
        return ColorMode.BRIGHTNESS

    @property
    def supported_color_modes(self) -> set[ColorMode]:
        if self._light_mode == LIGHT_MODE_COLOR_TEMP:
            return {ColorMode.COLOR_TEMP}
        return {ColorMode.BRIGHTNESS}

    @property
    def brightness(self) -> int:
        return self._brightness

    @property
    def color_temp_kelvin(self) -> int | None:
        if self._light_mode == LIGHT_MODE_COLOR_TEMP:
            return self._temp
        return None

    async def async_turn_on(self, **kwargs: Any) -> None:
        async with self._command_lock:
            brightness = kwargs.get(ATTR_BRIGHTNESS)
            temperature = (
                kwargs.get(ATTR_COLOR_TEMP_KELVIN)
                if self._light_mode == LIGHT_MODE_COLOR_TEMP
                else None
            )

            if not self._state or (brightness is None and temperature is None):
                await self.app.send(Commands.turn_on())
                self._state = True
                self.async_write_ha_state()

            if brightness is not None:
                await self.app.send(Commands.bright(brightness * 1000 // 255))
                self._brightness = brightness
                self.async_write_ha_state()

            if temperature is not None:
                await self.app.send(Commands.temp(temperature))
                self._temp = temperature
                self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        async with self._command_lock:
            await self.app.send(Commands.turn_off())
            self._state = False
            self.async_write_ha_state()

    @property
    def is_on(self) -> bool:
        return self._state

    @cached_property
    def device_info(self) -> DeviceInfo | None:
        return DeviceInfo(
            identifiers={make_device_identifier(self._host, self._group_id)},
            name=f"lelight lamp {self._host} group {self._group_id}",
            sw_version="none",
            model="lelight lamp",
            manufacturer="lelight",
        )
