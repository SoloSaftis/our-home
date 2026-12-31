"""A real home, seen through Home Assistant. It takes the place of the made-up one in demo.py, so the page and the rights are the same.

What this version understands is in PARTS. The rest of a home file is set aside and said aloud, never guessed at.
When Home Assistant does not answer, there are no readings: an old one is never shown as if it were new.
"""
import math
import threading
import time
import traceback
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from .link import NoContact
from .people import No
from .real_board import Board
from .real_machines import Machines
from .real_heat import Heat
from .real_media import Media
from .real_power import Power
from .real_watch import Watch
from .real_autos import Autos
from .real_shows import Shows
from .real_water import Water

PARTS = {"_about", "name", "time_zone", "allow", "floors", "rain", "locks", "alarm", "weather", "energy", "blinds", "safety"}
FEATURES = (Media, Watch, Power, Machines, Water, Heat, Board, Shows, Autos)  # each in its own file, on top of real_part.py
PARTS |= {p for f in FEATURES for p in f.parts}
EVERY, OLD, STEP, DAY = 3, 20, 600, 86400  # seconds: between two looks, until a reading is too old, between two points of a curve
WORD = {"sunny": "Clear", "clear-night": "Clear", "partlycloudy": "Partly cloudy", "cloudy": "Cloudy", "windy": "Windy", "windy-variant": "Windy", "fog": "Fog", "rainy": "Rain", "pouring": "Heavy rain",
        "snowy": "Snow", "snowy-rainy": "Sleet", "hail": "Hail", "lightning": "Thunder", "lightning-rainy": "Thunder", "exceptional": "Unusual weather"}
CLOUD = {"Clear": 5, "Partly cloudy": 45, "Windy": 50}
WET = {"Rain", "Heavy rain", "Snow", "Sleet", "Hail"}
WIND = {"m/s": 1, "km/h": 1 / 3.6, "mph": .44704, "kn": .514444, "ft/s": .3048}
DOORS = ("garage", "door", "gate")
BLINDS = ("blind", "shade", "curtain", "shutter", "awning")
GONE = (None, "", "unknown", "unavailable")


def fit(data):
    """The home file cut down to what this version can do with a real home, and the names of what was set aside."""
    out = {k: v for k, v in data.items() if k in PARTS}
    aside = [k for k in data if k not in PARTS and not k.startswith("demo_")]
    e = dict(out.get("energy") or {})
    if "solar" in e and not e["solar"]:
        aside.append("energy: solar")
        del e["solar"]
    if e:
        e["machines"] = [{k: v for k, v in m.items() if k not in ("by", "with", "demo_watts")} for m in e.get("machines", [])]
        out["energy"] = e
    return out, aside


def figure(v):
    try:
        v = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return v if math.isfinite(v) else None


def celsius(v, unit):
    return None if v is None else (v - 32) / 1.8 if unit == "°F" else v - 273.15 if unit == "K" else v


def when(text):
    try:
        return datetime.fromisoformat(text).timestamp()
    except (TypeError, ValueError):
        return None


def sun(t, lat, lon):
    """Where the sun stands, and when it comes and goes. Good to a few minutes."""
    d = datetime.fromtimestamp(t).timetuple().tm_yday
    b = 2 * math.pi * (d - 81) / 364
    dec = math.radians(23.44) * math.sin(2 * math.pi * (d - 81) / 365)
    noon = 43200 - lon * 240 - 60 * (9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b))  # seconds after midnight in Greenwich
    noon += round((t - noon) / DAY) * DAY
    lat = math.radians(max(-89, min(89, lat)))
    c = (math.sin(math.radians(-.83)) - math.sin(lat) * math.sin(dec)) / (math.cos(lat) * math.cos(dec))
    span = math.acos(max(-1, min(1, c))) * 43200 / math.pi
    a = (t - noon) * math.pi / 43200
    height = math.asin(math.sin(lat) * math.sin(dec) + math.cos(lat) * math.cos(dec) * math.cos(a))
    turn = math.atan2(math.sin(a), math.cos(a) * math.sin(lat) - math.tan(dec) * math.cos(lat))
    return dict(up=round(noon - span), down=round(noon + span), height=round(math.degrees(height), 2), direction=round(180 + math.degrees(turn), 2) % 360)


class Plant:
    """The blinds and the water and smoke sensors of a real home."""
    pool = mower = vacuum = vent = None

    def __init__(self, real):
        self.real, d = real, real.home.data
        self.blinds, self.safety = {b["id"]: b for b in d.get("blinds", [])}, {s["id"]: s for s in d.get("safety", [])}
        self.on, self.seen = set(), set()  # sensors that warned last, and (person, sensor) for each who has seen it

    def view(self, t, mine, may): return {}

    def blind_view(self, mine):
        out, now = [], self.real.states()
        for i, b in self.blinds.items():
            s = now.get(b["blind"], {})
            v = figure(s.get("attributes", {}).get("current_position"))
            v = v if v is not None else {"open": 100, "closed": 0}.get(s.get("state"))
            if b["room"] in mine and v is not None and s.get("state") not in GONE:
                out.append(dict(id=i, name=b["name"], room=b["room"], shut=round(100 - v), to=round(100 - v)))
        return out

    def heard(self, now):
        """After every look: which sensors warn. Only a sensor that says it is dry or clear ends a warning, never silence."""
        for i, s in self.safety.items():
            v = now.get(s["sensor"], {}).get("state")
            if v == "on":
                self.on.add(i)
            elif v == "off":
                self.on.discard(i)
                self.seen = {q for q in self.seen if q[1] != i}

    def safety_view(self, mine, who=None):
        now = self.real.states()
        return [dict(id=i, name=s["name"], room=s["room"], kind=s["kind"], warn=i in self.on, seen=(who, i) in self.seen, lost=now.get(s["sensor"], {}).get("state") not in ("on", "off"))
                for i, s in self.safety.items() if s["room"] in mine]


class Real:
    real = True

    def __init__(self, home, link, clock=time.time):
        self.home, self.link, self.clock, self.lock = home, link, clock, threading.RLock()
        self.now, self.last, self.good, self.say = {}, clock(), 0, None
        self.good_mono, self.told, self.work = 0, {}, threading.local()  # told: when a device last answered a change of ours
        self.events, self.points, self.hours, self.meter_day = deque(maxlen=300), deque(maxlen=DAY // STEP), {}, self.local(self.last).date()
        self.plant, self.forecast, self.forecast_at, self.counted = Plant(self), dict(hours=[], days=[]), 0, None
        self.first, self.watts, self.charged, self.charging = self.meter_day, 0, [], None
        self.features = [f(self) for f in FEATURES]
        self.media, self.watch, self.power, self.machines, self.water, self.heat, self.board, self.shows, self.autos = self.features
        self.names = self.used()
        for f in self.features:
            for e, where in f.names().items():
                self.names.setdefault(e, where)
        link.watering(self.water.valves, self.water.limited.values() if home.allow["change"] else ())
        self.climates = {r["heating"]["entity"] for r in home.rooms.values() if r.get("heating")}
        self.thermometers = {r["temperature"] for r in home.rooms.values() if "temperature" in r}
        self.meters = [x for x in [home.energy.get("power"), *(m["power"] for m in home.machines.values())] if x]
        c = link.config()
        self.place = figure(c.get("latitude")) or 0, figure(c.get("longitude")) or 0
        units = c.get("unit_system")
        self.unit = units.get("temperature") if isinstance(units, dict) else None
        self.poll()
        if not self.good:
            raise NoContact(self.say)
        self.look_ahead()
        self.slowly()
        self.past()

    def used(self):
        """Every name in the home file, and where it stands."""
        out = {}
        def add(e, where): out.setdefault(e, where)
        for r in self.home.rooms.values():
            for l in r.get("lights", []): add(l["entity"], f"{r['name']}, {l['name']}")
            if r.get("heating"): add(r["heating"]["entity"], f"{r['name']}, heating")
            for k in ("temperature", "humidity", "presence"):
                if k in r: add(r[k], f"{r['name']}, {k}")
            for o in r.get("openings", []): add(o["entity"], f"{r['name']}, {o['name']}")
        d = self.home.data
        for k in self.home.locks.values(): add(k["entity"], f"Lock {k['name']}")
        for b in d.get("blinds", []): add(b["blind"], f"Blind {b['name']}")
        for s in d.get("safety", []): add(s["sensor"], f"Sensor {s['name']}")
        if self.home.alarm: add(self.home.alarm["entity"], "Alarm")
        if "weather" in d: add(d["weather"]["entity"], "Weather")
        if self.home.energy:
            add(self.home.energy["power"], "Electricity")
            for m in self.home.machines.values(): add(m["power"], f"Machine {m['name']}")
        return out

    def local(self, t): return datetime.fromtimestamp(t, self.home.tz)

    # ---- looking
    def neat(self, row):
        """The same units everywhere: Celsius and watts."""
        a, s = row.get("attributes"), row.get("state")
        a = dict(a) if isinstance(a, dict) else {}
        unit = a.get("unit_of_measurement")
        if row.get("entity_id") in self.thermometers and (unit not in ("°C", "°F", "K") or isinstance(s, bool)):
            s = None
        if unit in ("°F", "K") and figure(s) is not None:
            s = str(round(celsius(figure(s), unit), 1))
        if unit in ("kW", "MW") and figure(s) is not None:
            s = str(round(figure(s) * {"kW": 1e3, "MW": 1e6}[unit], 1))
        if row.get("entity_id") in self.climates:
            a["own"] = None if isinstance(a.get("temperature"), bool) else figure(a.get("temperature"))  # in the unit of Home Assistant, not rounded
            for k in ("temperature", "current_temperature", "min_temp", "max_temp"):
                if k not in a: continue
                v = celsius(figure(a[k]), self.unit)
                if isinstance(a[k], bool) or v is None or not -100 <= v <= 150 or self.unit not in ("°C", "°F", "K"):
                    a[k] = None
                else:
                    a[k] = round(v * 2) / 2 if k == "temperature" else round(v, 1)
        if row.get("entity_id") in self.water.valves:
            a["_changed"] = row.get("last_changed")
        return {"state": s, "attributes": a}

    def take(self, rows):
        with self.lock:
            self.now = {**self.now, **{e: self.neat(r) for e, r in rows.items() if e in self.names}}  # a new table each time: others may be reading the old one
            self.plant.heard(self.now)

    def poll(self):
        t, began = self.clock(), time.monotonic()
        try:
            rows = self.link.states()
        except NoContact as e:
            self.say = str(e)
            self.shows.lost()
            self.counted = None
            return
        with self.lock:
            self.autos.discover(rows)
            new = {e: self.neat(r) for e, r in rows.items() if e in self.names}
            for e, at in self.told.items():
                if at > began and e in self.now:  # this look began before our change was done, so it may show how it was
                    new[e] = self.now[e]
            was, self.now = self.now, new
            self.plant.heard(new)
            for f in self.features:
                f.poll(t, new, was)
            self.good, self.good_mono, self.last, self.say = t, began, t, None
            self.count(t)

    def fresh(self): return abs(self.clock() - self.good) <= OLD and time.monotonic() - self.good_mono <= OLD  # also when the clock is moved

    def states(self):
        with self.lock:
            if not self.fresh():
                return {}
            return {e: {"state": s["state"], "attributes": dict(s["attributes"])} for e, s in self.now.items()}

    def watch_for_ever(self):
        while True:
            time.sleep(EVERY)
            try:
                self.poll()
                self.water.close_due()
            except Exception:  # one strange answer must not end the looking
                traceback.print_exc()

    def slowly(self):
        """What takes longer, or changes seldom. One part that fails does not stop the others."""
        for f in self.features:
            try:
                f.slow()
            except NoContact:
                pass
            except Exception:
                traceback.print_exc()

    def slow_for_ever(self):
        while True:
            time.sleep(60)
            self.slowly()

    def weather_for_ever(self):
        """By itself, so that a slow weather service never holds up the rest."""
        while True:
            time.sleep(60)
            try:
                if abs(self.clock() - self.forecast_at) > (1800 if self.forecast["hours"] or self.forecast["days"] else 300):
                    self.look_ahead()
            except Exception:
                traceback.print_exc()

    def reading(self, e):
        s = self.now.get(e, {}).get("state")
        return None if s in GONE else figure(s)

    # ---- the curves and the electricity
    def add(self, t, seconds, watts):
        d = self.local(t)
        if d.date() != self.meter_day:
            if d.date() < self.meter_day:
                return
            self.hours.clear()
            self.meter_day = d.date()
        row = self.hours.setdefault(d.hour, {})
        for i, w in watts.items():
            if w is not None and seconds > 0:
                k = "power" if i == self.home.energy.get("power") else i
                row[k] = row.get(k, 0) + max(0, w) * seconds

    def count(self, t):
        if self.power.meters:
            if self.counted and 0 < t - self.counted[0] <= OLD:
                self.power.add(self.counted[0], t, self.counted[1])
            self.counted = t, {e: self.power.read(self.now, e) for e in self.power.meters}
            self.watts = self.counted[1][self.home.energy["power"]]
        k = int(t // STEP) * STEP
        if not self.points or self.points[-1]["t"] < k:
            if self.points:
                for gap in range(max(k - DAY + STEP, self.points[-1]["t"] + STEP), k, STEP):
                    self.points.append(self.point(gap, lambda e: None))
            self.points.append(self.point(k, self.reading))

    def point(self, t, read):
        def room(r):
            if "temperature" in r:
                return read(r["temperature"])
            return figure(self.now.get(r["heating"]["entity"], {}).get("attributes", {}).get("current_temperature")) if r.get("heating") and read == self.reading else None
        rooms = {i: None if (v := room(r)) is None else round(v, 1) for i, r in self.home.rooms.items()}
        def power(e):
            if e: return self.power.read(self.now, e) if read == self.reading else read(e)
        return dict(t=t, rooms=rooms, power=power(self.home.energy.get("power")), solar=power(self.power.solar))

    def past(self):
        """The last day and night from Home Assistant's own history. Without it the curves simply begin now."""
        want = sorted({r["temperature"] for r in self.home.rooms.values() if "temperature" in r} | self.power.meters)
        if not want:
            return
        end = self.last
        begin = int(end // STEP) * STEP - DAY + STEP
        midnight = self.local(end).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        rows = {}
        try:
            for i in range(0, len(want), 40):
                batch = want[i:i + 40]
                for r in self.link.history(self.local(min(begin, midnight)).isoformat(), batch):
                    if not isinstance(r, list) or not r or not isinstance(r[0], dict): continue
                    e = r[0].get("entity_id")
                    if e not in batch: continue
                    unit, line = self.raw_unit(e), []
                    for q in r:
                        if not isinstance(q, dict): continue
                        try:
                            at = when(q.get("last_changed") or q.get("last_updated"))
                            if at is None or at > end: continue
                            if e in self.power.meters:
                                v = self.power.history(e, q, unit)
                            else:
                                v = self.to_units(figure(q.get("state")), unit)
                        except (TypeError, OverflowError, OSError, ValueError):
                            continue
                        line.append((at, v))
                    rows[e] = sorted(line, key=lambda q: q[0])
        except NoContact:
            return
        with self.lock:
            newest = self.points[-1]
            self.points.clear()
            at = dict.fromkeys(rows, 0)
            for t in range(begin, int(end // STEP) * STEP + 1, STEP):
                def read(e):
                    line = rows.get(e, [])
                    while at.get(e, 0) < len(line) and line[at[e]][0] <= t:
                        at[e] += 1
                    return line[at[e] - 1][1] if at.get(e) else None
                self.points.append(self.point(t, read))
            self.points[-1] = newest  # as it is now, not as it was at the last change
            for e in self.power.meters & rows.keys():
                line = rows[e] + [(end, None)]
                for (a, w), (b, _) in zip(line, line[1:]):
                    self.power.add(max(a, midnight), b, {e: w})

    def raw_unit(self, e): return self.units.get(e)

    @property
    def units(self):
        return {e: s["attributes"].get("unit_of_measurement") for e, s in self.now.items()}

    @staticmethod
    def to_units(v, unit): return None if v is None else celsius(v, unit) if unit in ("°F", "K") else v * {"kW": 1e3, "MW": 1e6}.get(unit, 1)

    # ---- the weather
    def look_ahead(self):
        if "weather" not in self.home.data:
            return
        self.forecast_at = self.clock()
        e, out = self.home.data["weather"]["entity"], dict(hours=[], days=[])
        a = self.now.get(e, {}).get("attributes", {})
        unit, wet = a.get("temperature_unit", self.unit), 25.4 if a.get("precipitation_unit") == "in" else 1
        for kind in ("hourly", "daily"):
            try:
                rows = self.link.do("weather", "get_forecasts", e, type=kind)
            except NoContact:
                continue  # many services give only one of the two
            for q in rows if isinstance(rows, list) else []:
                if not isinstance(q, dict):
                    continue
                t, temp = when(q.get("datetime")), celsius(figure(q.get("temperature")), unit)
                if t is None or temp is None:
                    continue
                word, rain = WORD.get(q.get("condition"), "Unusual weather"), round((figure(q.get("precipitation")) or 0) * wet, 1)
                if kind == "hourly":
                    out["hours"].append(dict(t=round(t), temp=round(temp, 1), word=word, rain=rain))
                else:
                    low = celsius(figure(q.get("templow")), unit)
                    out["days"].append(dict(day=self.local(t).date().isoformat(), high=round(temp, 1), low=round(temp if low is None else low, 1), rain=rain, word=word))
        self.forecast = out

    def weather(self, t):
        s = self.states().get(self.home.data["weather"]["entity"], {})
        a, state = s.get("attributes", {}), s.get("state")
        word = WORD.get(state) if isinstance(state, str) else None
        unit = a.get("temperature_unit", self.unit)
        temp = celsius(figure(a.get("temperature")), unit)
        if word is None or unit not in ("°C", "°F", "K") or temp is None or not -100 <= temp <= 100:
            return None
        cloud, wind, today = figure(a.get("cloud_coverage")), figure(a.get("wind_speed")), self.local(t).date().isoformat()
        if not isinstance(a.get("wind_speed_unit", ""), str):
            wind = None
        return dict(temp=round(temp, 1), word=word, cloud=CLOUD.get(word, 95) if cloud is None else round(cloud), rain=0, wet=word in WET, wind=None if wind is None else round(wind * WIND.get(a.get("wind_speed_unit"), 1), 1),
                    sun=sun(t, *self.place), hours=[h for h in self.forecast["hours"] if h["t"] > t - 3600][:12], days=[d for d in self.forecast["days"] if d["day"] >= today][:5])

    # ---- doing
    def act(self, entity, act, **data):
        """For the parts in FEATURES: one thing with one device of the home file. Checked now, and sent by do() in server.py after the lock is let go."""
        domain = "rainmachine" if act == "start_zone" else entity.split(".")[0]
        if entity not in self.names or not self.link.permits(domain, act, entity, data):
            raise No(403, "That cannot be done from here")
        if not self.fresh():
            raise No(409, "There is no contact with Home Assistant now")
        if self.now.get(entity, {}).get("state") in (None, "", "unavailable") and not (act == "turn_off" and entity in self.water.valves):
            raise No(409, "That device does not answer")
        waiting = getattr(self.work, "list", None)
        if waiting is None:
            self.send([(entity, (domain, act, data))])
        else:
            waiting.append((entity, (domain, act, data)))

    def call(self, what, entity, **data):
        if entity not in self.names or not self.fresh():
            raise No(409, "There is no contact with Home Assistant now")
        s = self.now.get(entity, {})
        if s.get("state") in GONE and entity.split(".")[0] != "light":
            raise No(409, "That device does not answer")
        domain = entity.split(".")[0]
        if what in ("on", "off") and domain in ("light", "switch"):
            job = domain, "turn_" + what, data
        elif what == "temperature":
            if s.get("state") == "off":
                raise No(409, "That heater is turned off in Home Assistant")
            if s.get("attributes", {}).get("own") is None:
                raise No(409, "That heater has no single temperature to set. Use Home Assistant for it")
            v = self.heat.hand(entity, s["attributes"], data["value"])
            job = domain, "set_temperature", {"temperature": v}
        elif what == "blind":
            if s.get("attributes", {}).get("device_class") in DOORS:
                raise No(403, "That is a door or a gate, not a blind. It cannot be moved from here")
            if self.unsure(entity):
                raise No(403, 'Home Assistant does not say what this moves. If it is a blind, the owner can write "sure": true beside it in the home file')
            if "current_position" in s.get("attributes", {}):
                job = domain, "set_cover_position", {"position": 100 - data["value"]}
            elif data["value"] in (0, 100):
                job = domain, "close_cover" if data["value"] else "open_cover", {}
            else:
                raise No(400, "This blind can only go all the way up or down")
        elif what in ("locked", "unlocked"):
            job = domain, "lock" if what == "locked" else "unlock", {}
        elif what in ("disarmed", "armed_home", "armed_away"):
            a = s.get("attributes", {})
            if a.get("code_format") and (what == "disarmed" or a.get("code_arm_required", True)):
                raise No(409, "This alarm asks for a code. Use Home Assistant for it")
            job = domain, {"disarmed": "alarm_disarm", "armed_home": "alarm_arm_home", "armed_away": "alarm_arm_away"}[what], {}
        else:
            raise No(400, "That cannot be done")
        waiting = getattr(self.work, "list", None)
        if waiting is None:
            self.send([(entity, job)])
        else:
            waiting.append((entity, job))

    def collect(self):
        """From now on this thread's changes are only checked and written down. They are sent afterwards, while nobody waits."""
        self.work.list = []

    def collected(self):
        jobs, self.work.list = self.work.list, None
        return jobs

    def one(self, item):
        e = item[0]
        if e in self.shows.rooms and threading.current_thread() is not self.shows.thread:
            with self.shows.serial[e]:
                self.shows.leave(e)
                return self.deliver(item)
        return self.deliver(item)

    def deliver(self, item):
        entity, (domain, act, data) = item
        try:
            rows = self.link.do(domain, act, entity, **data)
            with self.lock:
                self.told[entity] = time.monotonic()
                self.take(rows)
        except NoContact as e:
            return str(e)

    def send(self, jobs):
        """All of them are tried, also when one fails."""
        if len(jobs) < 2:
            wrong = [self.one(j) for j in jobs]
        else:
            with ThreadPoolExecutor(8) as crew:
                wrong = list(crew.map(self.one, jobs))
        bad = [w for w in wrong if w]
        if bad:
            raise No(502, bad[0] if len(jobs) == 1 else f"{len(bad)} of {len(jobs)} did not work. {bad[0]}")

    def doors(self):
        """Blinds in the home file that are really doors or gates."""
        return [e for b in self.plant.blinds.values() if self.now.get(e := b["blind"], {}).get("attributes", {}).get("device_class") in DOORS]

    def unsure(self, entity):
        """A cover that does not say that it is a blind may be a garage door."""
        b = next((b for b in self.plant.blinds.values() if b["blind"] == entity), {})
        return b.get("sure") is not True and self.now.get(entity, {}).get("attributes", {}).get("device_class") not in BLINDS

    def unknown(self):
        doors = self.doors()
        return [e for b in self.plant.blinds.values() if (e := b["blind"]) in self.now and e not in doors and self.unsure(e)]

    def switches(self): return [l["entity"] for l in self.home.lights.values() if l["entity"].startswith("switch.")]

    def seen(self, id, who):
        """Only a warning that is there now can be seen, never one that comes later."""
        with self.lock:
            if id not in self.plant.on:
                return False
            self.plant.seen.add((who, id))
            return True
