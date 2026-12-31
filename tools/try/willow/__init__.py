"""The invented devices of Willow House inside a real Home Assistant, so that the connection can be tried with the same home as the demo."""
import json
from pathlib import Path

from homeassistant.helpers.discovery import async_load_platform

KINDS = tuple(p.stem for p in Path(__file__).parent.glob("*.py") if p.stem != "__init__")


async def async_setup(hass, config):
    hass.data["willow"] = await hass.async_add_executor_job(lambda: json.loads((Path(__file__).parent / "devices.json").read_text()))
    for kind in KINDS:
        hass.async_create_task(async_load_platform(hass, kind, "willow", {"kind": kind}, config))
    return True


def mine(hass, kind): return [(e, s["state"], s["attributes"]) for e, s in hass.data["willow"].items() if e.startswith(kind + ".")]


class Thing:
    _attr_should_poll = False

    def __init__(self, entity, state, attributes):
        self.entity_id, self.first, self.more = entity, state, attributes
        self._attr_unique_id, self._attr_name = "willow_" + entity, attributes.get("friendly_name") or entity.split(".")[1].removeprefix("demo_").replace("_", " ").capitalize()
        self.begin(state, attributes)

    def begin(self, state, a): pass
