from homeassistant.components.sensor import SensorEntity

from . import Thing, mine


class Sensor(Thing, SensorEntity):
    def begin(self, state, a):
        self._attr_native_value, self._attr_native_unit_of_measurement = state, a.get('unit_of_measurement')
        self._attr_device_class = a.get('device_class') or {'°C': 'temperature', 'W': 'power'}.get(a.get('unit_of_measurement'))


async def async_setup_platform(hass, config, add, info=None):
    add([Sensor(*q) for q in mine(hass, 'sensor')])
