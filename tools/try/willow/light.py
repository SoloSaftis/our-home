from homeassistant.components.light import ColorMode, LightEntity

from . import Thing, mine


class Lamp(Thing, LightEntity):
    def begin(self, state, a):
        mode = ColorMode.RGB if a.get('rgb_color') else ColorMode.BRIGHTNESS if a.get('brightness') is not None or a.get('dim') else ColorMode.ONOFF
        self._attr_color_mode, self._attr_supported_color_modes = mode, {mode}
        self._attr_is_on, self._attr_brightness, self._attr_rgb_color = state == 'on', a.get('brightness') or 160, tuple(a.get('rgb_color') or (255, 214, 170))

    async def async_turn_on(self, **k):
        self._attr_is_on = True
        self._attr_brightness, self._attr_rgb_color = k.get('brightness', self._attr_brightness), k.get('rgb_color', self._attr_rgb_color)
        self.async_write_ha_state()

    async def async_turn_off(self, **k):
        self._attr_is_on = False
        self.async_write_ha_state()


async def async_setup_platform(hass, config, add, info=None):
    add([Lamp(*q) for q in mine(hass, 'light')])
