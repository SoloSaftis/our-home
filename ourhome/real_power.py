"""Solar power, the grid, appliances and the car of a real home."""
import re

from .home import TIME
from .people import No
from .real_part import Part

MODES = ("off", "sun", "ready", "now")
CAR = dict(battery="sensor", power="sensor", plugged="binary_sensor", mode="select", limit="number", ready="time")


def number(v, low=0, high=100):
    if isinstance(v, bool) or isinstance(v, str) and len(v) > 40:
        return None
    try:
        v = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return v if low <= v <= high else None


def watts(v, unit, signed=False, raw=False):
    # Live readings have already been put into watts by Real.neat.
    if unit not in (None, "W", "kW", "MW"):
        return None
    v = number(v, -100000 if signed else 0, 100000)
    if raw and v is not None:
        v *= {"kW": 1000, "MW": 1000000}.get(unit, 1)
    return v if v is not None and abs(v) <= 100000 else None


def device(e, kind="sensor"):
    return isinstance(e, str) and re.fullmatch(kind + r"\.[a-z0-9_]{1,240}", e)


class Power(Part):
    parts = {"car"}

    def __init__(self, real):
        super().__init__(real)
        e, c = self.home.energy, self.home.car or {}
        self.car = {k: c[k] for k, kind in CAR.items() if device(c.get(k), kind)}
        self.grid, self.solar = e.get("grid"), e.get("solar", {}).get("power")
        groups = e.get("strings", e.get("solar", {}).get("strings"))
        self.groups = [g for g in groups if isinstance(g, dict) and device(g.get("power"))] if isinstance(groups, list) else []
        self.loads = {m["power"] for m in self.home.machines.values()} | {g["power"] for g in self.groups}
        self.meters = (self.loads | {self.grid, self.solar, e.get("power")}) - {None}
        self.cycles = {}

    def names(self):
        out = {v: "Car, " + k for k, v in self.car.items()}
        for g in self.groups:
            out[g["power"]] = "Solar panels, " + str(g.get("name", "group"))[:80]
        if self.grid: out[self.grid] = "Grid"
        if self.solar: out[self.solar] = "Solar panels"
        return out

    def read(self, now, e):
        s = now.get(e, {})
        return watts(s.get("state"), s.get("attributes", {}).get("unit_of_measurement"), e == self.grid)

    def history(self, e, row, unit):
        a = row.get("attributes")
        if isinstance(a, dict): unit = a.get("unit_of_measurement", unit)
        return watts(row.get("state"), unit, e == self.grid, raw=True)

    def add(self, a, b, readings):
        """Split at clock hours, including in zones a quarter hour from Greenwich."""
        loads = {}
        for e, w in readings.items():
            if w is None: continue
            if e == self.grid:
                loads.update(bought=max(w, 0), sold=max(-w, 0))
            if e == self.solar: loads["solar"] = w
            if e == self.home.energy.get("power") and w >= 0: loads["power"] = w
            if e in self.loads and w >= 0: loads[e] = w
        while a < b:
            stop = min(b, (a // 900 + 1) * 900)
            self.real.add(a, stop - a, loads)
            a = stop

    def poll(self, t, now, was):
        # Never join two halves of a cycle across a gap in contact.
        if self.real.counted is None or not 0 < t - self.real.last <= 20 or not self.real.fresh():
            self.cycles.clear()
        for i, m in self.home.machines.items():
            if not m.get("appliance"): continue
            w = self.read(now, m["power"])
            if w is None:
                self.cycles.pop(i, None)
            elif w >= 10:
                self.cycles[i] = ("running", None)
            elif i in self.cycles:
                state, since = self.cycles[i]
                if state == "running":
                    since = t if since is None else since
                    self.cycles[i] = ("done", t) if t - since >= 120 else (state, since)

    def appliances(self, mine, now):
        out = []
        for i, m in self.home.machines.items():
            if m.get("appliance") and m["room"] in mine:
                w = self.read(now, m["power"])
                state, at = self.cycles.get(i, ("idle", None)) if w is not None else (None, None)
                out.append(dict(id=i, name=m["name"], room=m["room"], status=state, end=None, last=at if state == "done" else None))
        return out

    def energy(self, mine, now):
        h, e = self.real, self.home.energy
        midnight = h.local(h.clock()).replace(hour=0, minute=0, second=0, microsecond=0)
        rows = h.hours if now and h.meter_day == midnight.date() else {}

        def total(k):
            values = [r[k] for r in rows.values() if k in r]
            return sum(values) / 3.6e6 if values else None

        def today(k):
            v = total(k)
            return round(v, 2) if v is not None else None

        def hours(k):
            return [round(rows[i][k] / 3.6e6, 3) if k in rows.get(i, {}) else None for i in range(24)]

        def load(m):
            k = m["power"]
            return dict(name=str(m.get("name", "Solar panels"))[:80], now=self.read(now, k), today=today("power" if k == e["power"] else k))

        price, sell = e.get("price"), e.get("sell")
        out = dict(now=self.read(now, e["power"]), today=today("power"), hours=hours("power"),
                   price=price, currency=e.get("currency", ""), cost=None,
                   machines=[load(m) for m in self.home.machines.values() if m["room"] in mine])
        if self.solar:
            out.update(solar=self.read(now, self.solar), peak=e["solar"]["peak"], made=today("solar"),
                       hours_solar=hours("solar"), midnight=midnight.timestamp())
        if self.groups:
            out["strings"] = [dict(load(g), panels=number(g.get("panels"), 1, 10000), peak=number(g.get("peak"), 1, 100000))
                              for g in self.groups if "room" not in g or g["room"] in mine]
        if self.grid:
            out.update(grid=self.read(now, self.grid), bought=today("bought"), sold=today("sold"),
                       hours_bought=hours("bought"), hours_sold=hours("sold"))
            # Show the whole home, including the car. Only draw flows which balance.
            sun, grid, use = out.get("solar"), out["grid"], out["now"]
            if None not in (sun, grid, use) and abs(sun + grid - use) < .01:
                out.update(home=use, flow=dict(sun_home=min(sun, use), sun_grid=max(-grid, 0), grid_home=max(grid, 0)))
            if price is not None and total("bought") is not None and (sell is not None or not total("sold")):
                out["cost"] = round(price * total("bought") - (sell or 0) * total("sold"), 2)
        elif not self.solar and price is not None and total("power") is not None:
            out["cost"] = round(price * total("power"), 2)
        return out

    def options(self, now):
        names = self.home.car.get("mode_names", {m: m for m in MODES})
        options = now.get(self.car.get("mode"), {}).get("attributes", {}).get("options")
        if not isinstance(names, dict) or not isinstance(options, list): return {}
        current = now.get(self.car.get("mode"), {}).get("state")
        if not isinstance(current, str) or current in ("", "unknown", "unavailable") or current not in options[:256]: return {}
        return {m: v for m in MODES if isinstance(v := names.get(m), str) and 0 < len(v) <= 128 and v in options[:256]
                and sum(names.get(k) == v for k in MODES) == 1}

    def car_state(self, now):
        def row(k): return now.get(self.car.get(k), {})
        def state(k): return row(k).get("state")
        def percent(k):
            if row(k).get("attributes", {}).get("unit_of_measurement") in (None, "%"):
                return number(state(k))
        c, plug, ready = self.home.car, state("plugged"), state("ready")
        options = self.options(now)
        mode = next((k for k, v in options.items() if v == state("mode")), None)
        limit, a = percent("limit"), row("limit").get("attributes", {})
        lo, hi, step = (number(a.get(k)) for k in ("min", "max", "step"))
        out = dict(name=c["name"], room=c["room"], battery=percent("battery"), limit=limit,
                   watts=self.read(now, self.car.get("power")), plugged=plug == "on" if plug in ("on", "off") else None,
                   mode=mode, modes=list(options), ready=None, most=c["watts"], size=c["size_kwh"])
        if isinstance(ready, str) and len(ready) <= 15 and TIME.fullmatch(ready[:5]) and re.fullmatch(r"(?::[0-5][0-9](?:\.[0-9]{1,6})?)?", ready[5:]):
            out["ready"] = ready[:5]
        if None not in (limit, lo, hi, step) and lo <= limit <= hi and .000001 <= step <= hi - lo:
            out.update(min=lo, max=hi, step=step)
        return out

    def change(self, key, value):
        now = self.real.states()
        if not now or self.real.say: raise No(409, "There is no contact with Home Assistant now")
        c = self.car_state(now)
        if key in ("ready", "limit") and c[key] is None or key == "mode" and not c["modes"]:
            raise No(409, "There is no reading for that setting")
        if key == "mode" and value in c["modes"]:
            return self.real.act(self.car[key], "select_option", option=self.options(now)[value])
        if key == "ready" and isinstance(value, str) and TIME.fullmatch(value):
            return self.real.act(self.car[key], "set_value", time=value + ":00")
        if key == "limit" and "step" in c and type(value) in (int, float) and c["min"] <= value <= c["max"]:
            steps = (value - c["min"]) / c["step"]
            if abs(steps - round(steps)) < 1e-7:
                return self.real.act(self.car[key], "set_value", value=value)
        raise No(400, "Choose one of the charging settings shown")
