from homeassistant.components.lock import LockEntity

from . import Thing, mine


class Lock(Thing, LockEntity):
    def begin(self, state, a): self._attr_is_locked = state == 'locked'

    async def async_lock(self, **k): self._attr_is_locked = True; self.async_write_ha_state()

    async def async_unlock(self, **k): self._attr_is_locked = False; self.async_write_ha_state()


async def async_setup_platform(hass, config, add, info=None):
    add([Lock(*q) for q in mine(hass, 'lock')])
