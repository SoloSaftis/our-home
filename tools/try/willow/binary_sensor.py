from homeassistant.components.binary_sensor import BinarySensorEntity

from . import Thing, mine


class Sensor(Thing, BinarySensorEntity):
    def begin(self, state, a): self._attr_is_on = state == 'on'


async def async_setup_platform(hass, config, add, info=None):
    add([Sensor(*q) for q in mine(hass, 'binary_sensor')])
