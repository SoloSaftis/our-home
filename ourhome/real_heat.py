"""One check per minute. All service calls take place outside both locks."""
import math

from .heatplan import limits
from .people import No
from .real_part import Part


def usable(v, lo, hi):
    return type(v) in (float, int) and lo <= v <= hi


def native(h, a, unit, v):
    """Round to a step the heater can use, staying inside both sets of limits."""
    lo, hi = limits(h)
    for key in ("min_temp", "max_temp"):
        if key in a and not usable(a[key], -100, 150): return None
    lo, hi = max(lo, a.get("min_temp", lo)), min(hi, a.get("max_temp", hi))
    if unit not in ("°F", "°C", "K") or lo > hi: return None
    factor, offset = (1.8, 32) if unit == "°F" else (1, 273.15 if unit == "K" else 0)
    step = a.get("target_temp_step", 1 if unit == "°F" else .5)
    if not usable(step, .01, 5): return None
    low = math.ceil((lo * factor + offset) / step - 1e-8)
    high = math.floor((hi * factor + offset) / step + 1e-8)
    if low <= high:
        return round(max(low, min(high, round((v * factor + offset) / step))) * step, 6)


class Heat(Part):
    plans = None

    def __init__(self, real):
        super().__init__(real)
        self.changed = {}

    def hand(self, entity, a, v):
        if self.real.say: raise No(409, "No contact with Home Assistant")
        if self.plans and entity in self.plans.shared:
            raise No(409, "Give this heater just one room")
        h = next(r["heating"] for r in self.home.rooms.values() if r.get("heating") and r["heating"]["entity"] == entity)
        unit = self.real.unit
        value = native(h, a, unit, v)
        if value is None or not usable(a.get("temperature"), 0, 60):
            raise No(409, "That heater cannot set this temperature")
        if value == a["own"] and v != a["temperature"] and unit == "°F":
            step = a.get("target_temp_step", 1) / 1.8
            value = native(h, a, unit, v + (step if v > a["temperature"] else -step))
        return value

    def poll(self, t, now, was):
        for e in self.real.climates:
            before = was.get(e, {}).get("attributes", {}).get("own")
            if now.get(e, {}).get("attributes", {}).get("own") != before:
                self.changed[e] = t

    def prepare(self, i, p):
        real, plans = self.real, self.plans
        if not p["on"] or not plans.allowed(i, p): return
        now = real.states()
        if real.say or not now:
            plans.samples.pop(i, None)
            plans.status[i] = "No contact"
            return
        r = self.home.rooms[i]
        h = r["heating"]
        e = h["entity"]
        row = now.get(e, {})
        a = row.get("attributes", {})
        if row.get("state") != "heat":
            plans.status[i] = "Heater off" if row.get("state") == "off" else "Heating unavailable"
            plans.samples.pop(i, None)
            return
        windows = [now.get(o["entity"], {}).get("state") for o in r.get("openings", [])]
        opened = True if "on" in windows else None if any(s != "off" for s in windows) else False
        target = a.get("temperature")
        if not usable(target, 0, 60) or not usable(a.get("own"), -100, 400): target = None
        temp = a.get("current_temperature")
        if "temperature" in r:
            sensor = now.get(r["temperature"], {})
            unit = sensor.get("attributes", {}).get("unit_of_measurement")
            temp = real.reading(r["temperature"]) if unit in ("°C", "°F", "K") else None
        if not usable(temp, -40, 60): temp = None
        value = plans.decide(i, a.get("own"), real.clock(), target, temp, a.get("hvac_action") == "heating",
                             opened, lambda v: native(h, a, real.unit, v), self.changed.get(e))
        if value is not None:
            real.act(e, "set_temperature", temperature=value)

    def slow(self):
        if not self.plans: return
        app, real = self.plans.app, self.real
        for i in list(self.plans.rows):
            try:
                with app.mu, real.lock:
                    real.collect()
                    try:
                        self.prepare(i, self.plans.rows[i])
                    finally:
                        jobs = real.collected()
                if jobs: real.send(jobs)
            except No:
                with app.mu:
                    self.plans.status[i] = "Could not apply the heating plan"
