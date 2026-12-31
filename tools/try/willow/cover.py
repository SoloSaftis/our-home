from homeassistant.components.cover import CoverEntity, CoverEntityFeature

from . import Thing, mine


class Cover(Thing, CoverEntity):
    _attr_supported_features = CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE | CoverEntityFeature.SET_POSITION | CoverEntityFeature.STOP

    def begin(self, state, a):
        self._attr_current_cover_position = a.get('current_position', 100 if state == 'open' else 0)
        self._attr_device_class = 'blind' if 'blind' in self.entity_id else 'gate' if 'gate' in self.entity_id else 'awning' if 'roof' in self.entity_id else None if 'pool' in self.entity_id else 'garage'

    @property
    def is_closed(self): return self._attr_current_cover_position == 0

    async def async_open_cover(self, **k): await self.async_set_cover_position(position=100)

    async def async_close_cover(self, **k): await self.async_set_cover_position(position=0)

    async def async_stop_cover(self, **k): pass

    async def async_set_cover_position(self, **k): self._attr_current_cover_position = k['position']; self.async_write_ha_state()


async def async_setup_platform(hass, config, add, info=None):
    add([Cover(*q) for q in mine(hass, 'cover')])
