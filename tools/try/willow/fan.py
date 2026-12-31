from homeassistant.components.fan import FanEntity, FanEntityFeature

from . import Thing, mine


class Fan(Thing, FanEntity):
    _attr_supported_features = FanEntityFeature.SET_SPEED | FanEntityFeature.TURN_ON | FanEntityFeature.TURN_OFF

    def begin(self, state, a): self._attr_percentage = a.get("percentage", 55) if state == "on" else 0

    async def async_set_percentage(self, percentage):
        self._attr_percentage = percentage
        self.async_write_ha_state()

    async def async_turn_on(self, percentage=None, **k): await self.async_set_percentage(percentage or 55)

    async def async_turn_off(self, **k): await self.async_set_percentage(0)


async def async_setup_platform(hass, config, add, info=None):
    # The demo keeps this machine outside its list of readings.
    rows = mine(hass, "fan") or [("fan.demo_ventilation", "on", {"percentage": 55})]
    add([Fan(*q) for q in rows])
