from homeassistant.components.vacuum import StateVacuumEntity, VacuumActivity, VacuumEntityFeature

from . import Thing, mine


class Vacuum(Thing, StateVacuumEntity):
    _attr_supported_features = VacuumEntityFeature.START | VacuumEntityFeature.PAUSE | VacuumEntityFeature.RETURN_HOME

    def begin(self, state, a): self._attr_activity = VacuumActivity(state)

    async def async_start(self): self._attr_activity = VacuumActivity.CLEANING; self.async_write_ha_state()

    async def async_pause(self): self._attr_activity = VacuumActivity.PAUSED; self.async_write_ha_state()

    async def async_return_to_base(self): self._attr_activity = VacuumActivity.DOCKED; self.async_write_ha_state()


async def async_setup_platform(hass, config, add, info=None):
    # The demo keeps this machine outside its list of readings.
    rows = mine(hass, "vacuum") or [("vacuum.demo_vacuum", "docked", {})]
    add([Vacuum(*q) for q in rows])
