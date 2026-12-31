from homeassistant.components.switch import SwitchEntity

from . import Thing, mine


class Switch(Thing, SwitchEntity):
    def begin(self, state, a): self._attr_is_on = state == 'on'

    async def async_turn_on(self, **k): self._attr_is_on = True; self.async_write_ha_state()

    async def async_turn_off(self, **k): self._attr_is_on = False; self.async_write_ha_state()


async def async_setup_platform(hass, config, add, info=None):
    add([Switch(*q) for q in mine(hass, 'switch')])
