from homeassistant.components.event import EventEntity

from . import Thing, mine


class Bell(Thing, EventEntity):
    _attr_event_types = ["ring"]

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(self.hass.bus.async_listen("willow_ring", self.ring))

    async def ring(self, event):
        if event.data.get("entity_id") == self.entity_id:
            self._trigger_event("ring")
            self.async_write_ha_state()


async def async_setup_platform(hass, config, add, info=None):
    add([Bell(*q) for q in mine(hass, "event")])
