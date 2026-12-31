from homeassistant.components.alarm_control_panel import AlarmControlPanelEntity, AlarmControlPanelEntityFeature, AlarmControlPanelState

from . import Thing, mine


class Alarm(Thing, AlarmControlPanelEntity):
    _attr_supported_features, _attr_code_arm_required = AlarmControlPanelEntityFeature.ARM_HOME | AlarmControlPanelEntityFeature.ARM_AWAY, False

    def begin(self, state, a): self._attr_alarm_state = AlarmControlPanelState(state)

    def to(self, state): self._attr_alarm_state = state; self.async_write_ha_state()

    async def async_alarm_disarm(self, code=None): self.to(AlarmControlPanelState.DISARMED)

    async def async_alarm_arm_home(self, code=None): self.to(AlarmControlPanelState.ARMED_HOME)

    async def async_alarm_arm_away(self, code=None): self.to(AlarmControlPanelState.ARMED_AWAY)


async def async_setup_platform(hass, config, add, info=None):
    add([Alarm(*q) for q in mine(hass, 'alarm_control_panel')])
