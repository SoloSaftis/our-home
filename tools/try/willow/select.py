from homeassistant.components.select import SelectEntity

from . import Thing, mine


class Select(Thing, SelectEntity):
    def begin(self, state, a):
        self._attr_current_option = state
        self._attr_options = a.get("options", ["off", "sun", "ready", "now"])

    async def async_select_option(self, option):
        self._attr_current_option = option
        self.async_write_ha_state()


async def async_setup_platform(hass, config, add, info=None):
    add([Select(*q) for q in mine(hass, "select")])
