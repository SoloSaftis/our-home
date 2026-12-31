from homeassistant.components.lawn_mower import LawnMowerActivity, LawnMowerEntity, LawnMowerEntityFeature

from . import Thing, mine


class Mower(Thing, LawnMowerEntity):
    _attr_supported_features = LawnMowerEntityFeature.START_MOWING | LawnMowerEntityFeature.PAUSE | LawnMowerEntityFeature.DOCK

    def begin(self, state, a): self._attr_activity = LawnMowerActivity(state)

    async def async_start_mowing(self): self._attr_activity = LawnMowerActivity.MOWING; self.async_write_ha_state()

    async def async_pause(self): self._attr_activity = LawnMowerActivity.PAUSED; self.async_write_ha_state()

    async def async_dock(self): self._attr_activity = LawnMowerActivity.DOCKED; self.async_write_ha_state()


async def async_setup_platform(hass, config, add, info=None):
    # The demo keeps this machine outside its list of readings.
    rows = mine(hass, "lawn_mower") or [("lawn_mower.demo_mower", "docked", {})]
    add([Mower(*q) for q in rows])
