"""Home Assistant's automations. Only the owner may see them."""
import re
import secrets
from datetime import datetime

from .people import No
from .real_part import Part

WARN = {"heating": r"heat|boiler|thermostat|radiator|climate|hvac",
        "alarm": r"alarm|siren|security", "locks or doors": r"lock|door|gate|garage",
        "water": r"water|leak|flood|valve|sprinkler|irrigat|pump", "smoke": r"smoke|fire|carbon.monoxide"}


def last(value):
    if isinstance(value, str) and len(value) <= 48:
        try:
            d = datetime.fromisoformat(value)
            if d.tzinfo and 1970 <= d.year <= 9998:
                return int(d.timestamp())
        except (ValueError, OverflowError, OSError):
            pass


def words(value, depth=0):
    if isinstance(value, str): return value[:1024]
    if depth < 3:
        if isinstance(value, dict): value = list(value.items())[:32]
        if isinstance(value, (list, tuple)):
            return " ".join(words(v, depth + 1) for v in value[:32])[:4096]
    return ""


class Autos(Part):
    parts = set()

    def __init__(self, real):
        super().__init__(real)
        self.ids = {}
        real.link.automations(self.enabled())

    def enabled(self):
        return self.home.allow.get("change") is True and self.home.allow.get("automations") is True

    def discover(self, rows):
        # Use the same look as the lamps. A removed name loses its button.
        found = {}
        if self.enabled():
            for e in rows:
                if re.fullmatch(r"automation\.[a-z0-9_]{1,240}", e):
                    found[e] = self.ids.get(e) or secrets.token_hex(12)
                    if len(found) == 1000: break
        for e in self.ids.keys() - found.keys():
            self.real.names.pop(e, None)
            self.real.told.pop(e, None)
        self.ids = found
        self.real.names.update(self.names())

    def names(self):
        return dict.fromkeys(self.ids, "Automation")

    def stops(self, e):
        # The safety stop of a watering zone. Without it nothing closes a forgotten valve.
        return any(z.get("automation") == e for z in self.home.zones.values())

    def row(self, e):
        s = self.real.now.get(e, {})
        a, state = s.get("attributes", {}), s.get("state")
        name = words(a.get("friendly_name")) if isinstance(a.get("friendly_name"), str) else ""
        text = " ".join([e, name, *(words(a.get(k)) for k in ("entity_id", "device_id", "devices", "entities", "action", "description"))])
        warn = [k for k, pattern in WARN.items() if re.search(pattern, text, re.I)]
        if self.stops(e) and "water" not in warn: warn.append("water")
        on = state == "on" if state in ("on", "off") else None
        return dict(id=self.ids[e], stop=self.stops(e), name=" ".join(name.split())[:100] or "Unnamed automation",
                    on=on, last=last(a.get("last_triggered")) if on is not None else None, warn=warn)

    def view(self):
        with self.real.lock:
            if self.real.say or not self.real.fresh(): return None
            return sorted((self.row(e) for e in self.ids), key=lambda q: q["name"].casefold())

    def change(self, id, act, confirm=False):
        if not self.enabled(): raise No(403, "Automations are off here")
        if confirm is not True or act not in ("turn_on", "turn_off", "trigger"):
            raise No(400, "Please confirm the change")
        with self.real.lock:
            e = next((e for e, i in self.ids.items() if i == id), None)
            if not e: raise No(404, "There is no such automation")
            row = self.row(e)
            if self.real.say or row["on"] is None: raise No(409, "No reading for this automation")
            if act == "turn_off" and self.stops(e): raise No(403, "This is the safety stop for watering. Turn it off in Home Assistant if you must")
            if "locks or doors" in row["warn"] and not self.home.allow["locks"]:
                raise No(403, "Changes to locks and doors are off here")
            if "alarm" in row["warn"] and not self.home.allow["alarm"]:
                raise No(403, "Changes to the alarm are off here")
        self.real.act(e, act, **({"skip_condition": False} if act == "trigger" else {}))
