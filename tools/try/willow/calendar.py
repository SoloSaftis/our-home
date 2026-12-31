"""An invented calendar for Willow House."""
from datetime import datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEntityFeature, CalendarEvent
from homeassistant.util import dt

from . import Thing


def instant(value):
    return dt.as_local(value) if isinstance(value, datetime) else dt.start_of_local_day(value)


class Family(Thing, CalendarEntity):
    _attr_supported_features = CalendarEntityFeature.CREATE_EVENT

    def begin(self, state, a):
        today = dt.now().date()
        self.entries = [CalendarEvent(summary="School trip", start=today, end=today + timedelta(days=2))]

    @property
    def event(self):
        return min((e for e in self.entries if instant(e.end) > dt.now()), key=lambda e: instant(e.start), default=None)

    async def async_get_events(self, hass, start_date, end_date):
        return [e for e in self.entries if instant(e.start) < end_date and instant(e.end) > start_date]

    async def async_create_event(self, **data):
        self.entries.append(CalendarEvent(summary=data["summary"], start=data["dtstart"], end=data["dtend"]))
        self.async_write_ha_state()


async def async_setup_platform(hass, config, add, info=None):
    add([Family("calendar.demo_family", None, {})])
