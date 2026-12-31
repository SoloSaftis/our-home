from homeassistant.components.climate import ClimateEntity, ClimateEntityFeature, HVACAction, HVACMode
from homeassistant.const import UnitOfTemperature

from . import Thing, mine


class Heater(Thing, ClimateEntity):
    _attr_native_temperature_unit, _attr_hvac_modes, _attr_hvac_mode = UnitOfTemperature.CELSIUS, [HVACMode.HEAT, HVACMode.OFF], HVACMode.HEAT
    _attr_supported_features, _attr_target_temperature_step = ClimateEntityFeature.TARGET_TEMPERATURE, .5

    def begin(self, state, a): self._attr_native_target_temperature, self._attr_native_current_temperature = a.get('temperature', 21), a.get('current_temperature')

    @property
    def hvac_action(self): return HVACAction.HEATING if self._attr_native_target_temperature > (self._attr_native_current_temperature or self.more.get('room') or 21) + .2 else HVACAction.IDLE

    async def async_set_temperature(self, **k): self._attr_native_target_temperature = k['temperature']; self.async_write_ha_state()

    async def async_set_hvac_mode(self, hvac_mode): self._attr_hvac_mode = hvac_mode; self.async_write_ha_state()


async def async_setup_platform(hass, config, add, info=None):
    add([Heater(*q) for q in mine(hass, 'climate')])
