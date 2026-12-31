from datetime import time

from homeassistant.components.time import TimeEntity

from . import Thing, mine


class Time(Thing, TimeEntity):
    def begin(self, state, a): self._attr_native_value = time.fromisoformat(state)

    async def async_set_value(self, value):
        self._attr_native_value = value
        self.async_write_ha_state()


async def async_setup_platform(hass, config, add, info=None):
    add([Time(*q) for q in mine(hass, "time")])
