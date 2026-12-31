from homeassistant.components.number import NumberEntity

from . import Thing, mine


class Number(Thing, NumberEntity):
    def begin(self, state, a):
        self._attr_native_value = float(state)
        self._attr_native_min_value = a.get("min", 50)
        self._attr_native_max_value = a.get("max", 100)
        self._attr_native_step = a.get("step", 5)
        self._attr_native_unit_of_measurement = "%"

    async def async_set_native_value(self, value):
        self._attr_native_value = value
        self.async_write_ha_state()


async def async_setup_platform(hass, config, add, info=None):
    add([Number(*q) for q in mine(hass, "number")])
