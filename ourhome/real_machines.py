"""The pool, the two robots, and the air in a real home."""
from .home import Wrong
from .people import No
from .real_part import Part

FIELDS = {"pool": ("water", "heater", "pump", "cover"), "mower": ("mower", "battery"), "vacuum": ("vacuum", "battery", "bin"),
          "ventilation": ("fan", "filter"), "air": ("co2",)}
ROBOTS = {"mower": {"start": "start_mowing", "pause": "pause", "dock": "dock"},
          "vacuum": {"start": "start", "pause": "pause", "dock": "return_to_base"}}
SPEED = {"low": 30, "normal": 55, "high": 100}


def number(v, low, high):
    if type(v) not in (int, float, str) or isinstance(v, str) and len(v) > 24:
        return None
    try:
        v = float(v)
    except (ValueError, OverflowError):
        return None
    return v if low <= v <= high else None


def read(now, e):
    row = now.get(e, {})
    s = row.get("state")
    if not isinstance(s, str) or len(s) > 32 or s in ("", "unavailable", "unknown"):
        return None, {}
    return s, row["attributes"]


def sensor(now, e, unit="%", low=0, high=100):
    s, a = read(now, e)
    # Real.neat has already converted temperature sensors.
    units = ("°C", "°F", "K") if unit == "°C" else (unit,)
    if a.get("unit_of_measurement") in units:
        v = number(s, low, high)
        if v is not None:
            return round(v, 1)


def switch(now, e):
    s, _ = read(now, e)
    return s == "on" if s in ("on", "off") else None


class Machines(Part):
    parts = set(FIELDS)

    def names(self):
        out, used = {}, self.real.used()
        for kind, keys in FIELDS.items():
            if kind not in self.data:
                continue
            rows = self.data[kind] if kind == "air" else [self.data[kind]]
            for row in rows:
                for k in keys:
                    if k in ("battery", "bin", "filter") and k not in row:
                        continue
                    e = row[k]
                    # A second control could bypass a right or the cover question.
                    if k in ("cover", "pump", "heater") and (e in used or e in out):
                        raise Wrong("Give each pool device its own entity")
                    out[e] = f"{row.get('name', self.home.rooms[row['room']]['name'])}, {k}"
        return out

    def visible(self, name, mine):
        d = self.data.get("ventilation" if name == "air" else name)
        if not d or d["room"] not in mine:
            return False
        if name == "mower":
            return all(i in mine for i, r in self.home.rooms.items() if r["kind"] == "lawn")
        if name == "vacuum":  # Start cleans the whole floor.
            floor = self.home.rooms[d["room"]]["floor"]
            return all(i in mine for i, r in self.home.rooms.items() if r["floor"] == floor)
        return True

    def current(self):
        return {} if self.real.say is not None else self.real.states()

    def view(self, mine, machines):
        if not machines:
            return {}
        out, now = {}, self.current()
        if self.visible("pool", mine):
            out["pool"] = self.pool(now)
        for name in ROBOTS:
            if not self.visible(name, mine):
                continue
            d = self.data[name]
            s, _ = read(now, d[name])
            if s == ("mowing" if name == "mower" else "cleaning"):
                s = "working"
            elif s not in ("docked", "paused", "returning", "error", "idle"):
                s = None
            r = out[name] = dict(name=d["name"], room=d["room"], floor=self.home.rooms[d["room"]]["floor"], state=s, why=None,
                                 dock=d["dock"], battery=sensor(now, d.get("battery")), track=[], trail=[])
            if name == "vacuum":
                r.update(bin=sensor(now, d.get("bin")), now=None, rooms=[])
        rooms = [dict(id=i, name=self.home.rooms[i]["name"], co2=sensor(now, a["co2"], "ppm", 0, 1000000))
                 for a in self.data.get("air", []) if (i := a["room"]) in mine]
        vent = self.data["ventilation"] if self.visible("air", mine) else None
        if vent or rooms:
            s, a = read(now, vent["fan"]) if vent else (None, {})
            pct = 0 if s == "off" else number(a.get("percentage"), 1, 100) if s == "on" else None
            level = next((k for k, v in SPEED.items() if v == pct), "off" if pct == 0 else None)
            out["air"] = dict(name=vent["name"] if vent else "Air quality", fan=bool(vent), percentage=pct, level=level, now=level,
                              filter=sensor(now, vent.get("filter")) if vent else None, watts=None, rooms=rooms, baths=[])
        return out

    def pool(self, now):
        d = self.data["pool"]
        s, a = read(now, d["heater"])
        mode = {"heat": "on", "off": "off"}.get(s)
        action = a.get("hvac_action")
        heating = False if mode == "off" else action == "heating" if action in ("heating", "off", "idle") else None
        unit, want = self.real.unit, number(a.get("temperature"), -100, 350)
        if want is not None:
            want = (want - 32) / 1.8 if unit == "°F" else want - 273.15 if unit == "K" else want if unit == "°C" else None
            want = number(want, 0, 60)
        state, attrs = read(now, d["cover"])
        if state not in ("closed", "open", "opening", "closing", "stopped"):
            state = None
        pos = number(attrs.get("current_position"), 0, 100) if state else None
        if state == "closed" and "current_position" not in attrs:
            pos = 0
        return dict(name=d["name"], room=d["room"], water=sensor(now, d["water"], "°C", -10, 60), mode=mode, heating=heating,
                    want=round(want, 1) if want is not None else None, pump=switch(now, d["pump"]), state=state,
                    cover=None if pos is None else pos / 100, hours=None, watts=None, swimmers=None, air=None)

    def change(self, mine, name, act, data):
        if name not in ("pool", "mower", "vacuum", "air") or not self.visible(name, mine):
            raise No(404, "There is no such machine")
        d = self.data["ventilation" if name == "air" else name]
        now = self.current()

        def send(key, service, **args):
            s, a = read(now, d[key])
            if s is None:
                raise No(409, "That device does not answer")
            if key == "cover" and a.get("device_class") not in (None, "blind", "shade", "shutter", "awning", "curtain"):
                raise No(403, "A door or gate cannot be moved here")
            if key == "cover" and service == "close_cover" and s != "open":
                raise No(409, "Check that the cover is open first")
            self.real.act(d[key], service, **args)

        v = data.get("value")
        if name in ROBOTS and isinstance(act, str) and act in ROBOTS[name] and not data:
            return send(name, ROBOTS[name][act])
        if name == "air" and act == "level" and set(data) == {"value"} and isinstance(v, str):
            if v == "off":
                return send("fan", "turn_off")
            if v in SPEED:
                return send("fan", "set_percentage", percentage=SPEED[v])
        if name == "pool":
            if act == "cover" and data.keys() <= {"open", "confirm"} and type(data.get("open")) is bool:
                if not data["open"] and data.get("confirm") is not True:
                    raise No(400, "Look that nobody is in the water. Confirm before closing")
                return send("cover", "open_cover" if data["open"] else "close_cover")
            if act == "stop" and not data:
                return send("cover", "stop_cover")
            if act == "pump" and set(data) == {"on"} and type(data["on"]) is bool:
                return send("pump", "turn_on" if data["on"] else "turn_off")
            if act == "heat" and set(data) == {"value"} and v in ("on", "off"):
                return send("heater", "set_hvac_mode", hvac_mode="heat" if v == "on" else "off")
            if act == "want" and set(data) == {"value"} and type(v) in (int, float) and 20 <= v <= 32 and not v * 2 % 1:
                unit = self.real.unit
                if unit not in ("°C", "°F", "K"):
                    raise No(409, "The heater's unit is unknown")
                return send("heater", "set_temperature", temperature=round(v * 1.8 + 32, 1) if unit == "°F" else v + 273.15 if unit == "K" else v)
        raise No(400, "That cannot be done")
