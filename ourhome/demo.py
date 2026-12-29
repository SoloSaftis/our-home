"""A made-up house behind the page. Nothing here can reach a network or a real home: it only changes numbers in this program's own memory."""
import hashlib
import math
import threading
import time
from collections import deque
from contextlib import contextmanager
from datetime import datetime, timedelta
from functools import lru_cache

DAY, STEP = 86400, 300
LAMP_W, HEATER_W, BASE_W = 9, 700, 180
WINDY = 8  # metres a second. The sun roof is not out in more than this


def chance(*words):
    """The same number between 0 and 1 for the same words, so that the demo looks alike every time."""
    return int.from_bytes(hashlib.sha256("|".join(map(str, words)).encode()).digest()[:4], "big") / 2**32


class DemoClock:
    def __init__(self, tz):
        self.offset = datetime(2027, 6, 12, 10, 40, tzinfo=tz).timestamp() - time.time()

    def __call__(self):
        return int(time.time() + self.offset)


def word(cloud, rain):
    if rain:
        return "Light rain" if rain < 1 else "Rain"
    return "Clear" if cloud < 25 else "Partly cloudy" if cloud < 70 else "Cloudy"


class Demo:
    def __init__(self, home, clock=time.time):
        self.home, self.clock, self.lock, self.last = home, clock, threading.Lock(), clock()
        self.s, self.a = {}, {}
        for r in home.rooms.values():
            for l in r.get("lights", []):
                self.s[l["entity"]] = "on" if chance(l["id"]) > {"kitchen": .1, "living": .3, "garden": 0, "work": .6, "hall": .7}.get(r["kind"], 1) else "off"
                self.a[l["entity"]] = {"brightness": round(110 + 140 * chance(l["id"], "b"))} if l.get("dim") else {}
                if l.get("color"):
                    self.a[l["entity"]]["rgb_color"] = [255, 230, 190]
            want = {"bath": 22, "bed": 18.5, "store": 17, "hall": 19}.get(r["kind"], 21)
            t = want + round(2 * chance(r["id"], "t") - .9, 1)
            if r.get("heating"):
                e = r["heating"]["entity"]
                self.s[e] = "heat"
                self.a[e] = {"temperature": want}
            if "temperature" in r:
                self.s[r["temperature"]] = t
            if "humidity" in r:
                self.s[r["humidity"]] = 38 + 14 * chance(r["id"], "h") + (10 if r["kind"] == "bath" else 0)
            if "presence" in r:
                self.s[r["presence"]] = "off"
            for o in r.get("openings", []):
                self.s[o["entity"]] = "off"
        for k in home.locks.values():
            self.s[k["entity"]] = "locked"
        if home.alarm:
            self.s[home.alarm["entity"]] = "disarmed"

        if home.gate:
            self.s[home.gate["entity"]] = "closed"
        self.start = self.last
        self.first = self.local(self.start).date()
        self.events = deque(maxlen=300)
        self.finish, self.position = {}, {}  # of the garage door and the sun roof
        if home.door:
            self.s[home.door["entity"]] = "closed"
        if home.roof:
            out = bool(self.roof_wish(self.start))
            self.s.update({home.roof["entity"]: "open" if out else "closed", home.roof["auto"]: "on"})
            self.position[home.roof["entity"]] = int(out)
        self.running, self.until, self.watered = None, 0, {}
        for i, z in home.zones.items():
            self.s[z["valve"]] = "off"
            self.s[z["moisture"]] = 35 + 25 * chance(i)
        if (c := home.car):
            self.s.update({c["plugged"]: "on", c["mode"]: "sun", c["limit"]: 80, c["battery"]: 58, c["power"]: 0, c["ready"]: "07:00"})
            self.event(c, "plugged in", "car")
        self.media, self.watch = Media(home, self.start), Watch(self, home)
        self.plant = Machines(self, home)
        self.charging = None  # the charging that goes on now, in watt seconds
        self.charged = deque(maxlen=12)
        self.points = deque(maxlen=DAY // STEP)
        self.hours = {}
        self.meter_day = self.first
        end = int(self.start // STEP) * STEP
        for t in range(end - DAY + STEP, end + 1, STEP):
            self.sample(t, self.past_power(t), True)
        midnight = self.local(self.start).replace(hour=0, minute=0, second=0, microsecond=0)
        for t in range(int(midnight.timestamp()), math.ceil(self.start), 60):
            self.count(t, min(60, self.start - t), self.past_power(t))
        self.power()
        for i in range(1, 9):
            if (s := self.day(self.first - timedelta(days=i))["session"]):
                self.charged.appendleft(s)

    def local(self, t):
        return datetime.fromtimestamp(t, self.home.tz)

    def event(self, device, action, kind):
        self.events.append(dict(t=self.last, room=device["room"], text=f"{device['name']} {action}", kind=kind))

    @lru_cache(256)
    def sky(self, hour):
        d = self.local(hour * 3600)
        h = d.hour
        wet = 14 <= h < 16 if d.date() == self.first else chance("shower", hour // 2) < .025
        rain = round(.4 + 3 * chance("rain", hour), 1) if wet else 0
        cloud = 93 if wet else round(8 + 62 * chance("cloud", hour))
        temp = 18 + 5 * math.cos((h - 15) * math.pi / 12) + 3 * chance(d.date()) - cloud / 40
        return dict(temp=round(temp, 1), cloud=cloud, rain=rain, wind=round(1 + 5 * chance("wind", hour) + (4.5 + 3 * chance("gust", hour) if chance("storm", hour // 3) > .9 and d.date() != self.first else 0), 1), word=word(cloud, rain))

    def sun(self, t):
        d = self.local(t)
        lat = math.radians(51.5)
        dec = math.radians(23.44) * math.sin(2 * math.pi * (d.timetuple().tm_yday - 81) / 365)
        noon = d.replace(hour=12, minute=0, second=0, microsecond=0).timestamp() + d.dst().total_seconds()
        span = math.acos(-math.tan(lat) * math.tan(dec)) * 43200 / math.pi
        angle = (t - noon) * math.pi / 43200
        height = math.asin(math.sin(lat)*math.sin(dec) + math.cos(lat)*math.cos(dec)*math.cos(angle))
        az = math.atan2(math.sin(angle), math.cos(angle)*math.sin(lat) - math.tan(dec)*math.cos(lat))
        return dict(up=round(noon-span), down=round(noon+span), height=round(math.degrees(height), 2),
                    direction=round(180 + math.degrees(az), 2) % 360)

    def weather(self, t):
        hour = int(t // 3600)
        hours, days = [], []
        for h in range(hour, hour + 12):
            sky = self.sky(h)
            hours.append(dict(t=h*3600, temp=sky["temp"], word=sky["word"], rain=sky["rain"]))
        midnight = self.local(t).replace(hour=0, minute=0, second=0, microsecond=0)
        for i in range(5):
            d = midnight + timedelta(days=i)
            rows = [self.sky(int((d + timedelta(hours=h)).timestamp() // 3600)) for h in range(24)]
            temps = [r["temp"] for r in rows]
            rain = sum(r["rain"] for r in rows)
            days.append(dict(day=d.date().isoformat(), high=max(temps), low=min(temps), rain=round(rain, 1),
                             word=word(sum(r["cloud"] for r in rows)/24, max(r["rain"] for r in rows))))
        return dict(self.sky(hour), sun=self.sun(t), hours=hours, days=days)

    @lru_cache(2048)
    def sunshine(self, minute):
        sun = self.sun(minute * 60)
        if sun["down"] < (minute + 1) * 60:
            return 0
        height = sun["height"]
        return max(0, math.sin(math.radians(height))) * (1 - .85 * self.cloud(minute) / 100)

    def cloud(self, minute):
        """Clouds come and go slowly: from the middle of one hour to the middle of the next."""
        h, k = divmod(minute / 60 - .5, 1)
        a, b = self.sky(int(h))["cloud"], self.sky(int(h) + 1)["cloud"]
        return a + (b - a) * k * k * (3 - 2 * k)

    def solar(self, t):
        peak = self.home.energy.get("solar", {}).get("peak", 0)
        return min(peak, round(peak * self.sunshine(int(t // 60))))

    def outdoors(self, r, t):
        extra = 2 if r["kind"] == "garage" else 8 * self.sunshine(int(t // 60)) if r["kind"] == "beds" else 0
        return round(self.sky(int(t // 3600))["temp"] + extra, 1)

    def machine(self, m, t):
        """A machine runs now and then, for whole periods of 45 minutes."""
        if "by" in m:
            return self.plant.watts(m["by"], t) if t >= self.start else self.plant.before(m["by"], t)
        if "with" in m and t >= self.start:
            tv = self.media.tv[m["with"]]
            return m["demo_watts"] if tv["on"] else 0
        hour = self.local(t).hour
        return round(m.get("demo_watts", 600) * (.9 + .2 * chance(m["id"], int(t // 60)))) if 7 <= hour < 22 and chance(m["id"], int(t // 2700)) > .72 else 0

    def past_power(self, t):
        """Electricity at a time before the demo was started."""
        hour = (t % 86400) / 3600
        warm = 900 + 500 * math.cos((hour - 6) / 24 * 2 * math.pi)
        return round(BASE_W + warm + (60 if hour > 16 or hour < 8 else 10) + sum(self.machine(m, t) for m in self.home.machines.values()) + 60 * chance("noise", int(t // 300)))

    @lru_cache(64)
    def day(self, date, step=600):
        """The electricity of one whole day that this program did not count itself, in kWh. A day to come has only its sun."""
        t0 = int(datetime(date.year, date.month, date.day, tzinfo=self.home.tz).timestamp())
        c, sums = self.home.car, dict(made=0, used=0, bought=0, sold=0, car=0, car_sun=0)
        want = 1000 * (8 + 22 * chance("trip", date)) if c and chance("charges", date) < .7 else 0
        first = last = None
        for t in range(t0, t0 + DAY, step):
            sun, home, h = self.solar(t), self.past_power(t), step / 3.6e6
            spare = min(c["watts"], sun - home) if c else 0
            if spare < 1400 and self.local(t).hour >= 18:
                spare = c["watts"] if want else 0  # what is left is charged from the grid in the evening
            car = min(spare, want * 3600 / step) if want > 0 and spare >= 1400 else 0
            want -= car * step / 3600
            if car:
                first, last = first or t, t + step
            sums["made"] += sun * h
            sums["used"] += (home + car) * h
            sums["bought"] += max(0, home + car - sun) * h
            sums["sold"] += max(0, sun - home - car) * h
            sums["car"] += car * h
            sums["car_sun"] += min(car, max(0, sun - home)) * h
        session = dict(start=first, end=last, kwh=sums["car"], sun=sums["car_sun"]) if first else None
        return dict(sums, day=date.isoformat(), session=session)

    def past_temperature(self, room, t):
        now = self.s.get(room.get("temperature"))
        if now is None:
            return None
        if room["id"] in self.home.outside:
            return self.outdoors(room, t)
        def day(at):  # cooler at night, and a little restless, with its own pace in every room
            k = 6 * chance(room["id"])
            return .8 * math.cos((at / 3600 - 15 - k / 2) / 12 * math.pi) + .22 * math.sin(at / 2300 + k) + .12 * math.sin(at / 870 + 2 * k)
        return round(now + day(t) - day(self.start), 2)

    def sample(self, t, watts, past=False):
        rooms = {}
        for i, r in self.home.rooms.items():
            temp = self.s.get(r.get("temperature"))
            rooms[i] = self.past_temperature(r, t) if past else None if temp is None else round(temp, 1)
        self.points.append(dict(t=t, rooms=rooms, power=watts, solar=self.solar(t)))

    def count(self, t, seconds, watts):
        """Keep the watt seconds for each hour, splitting at changes of load."""
        d = self.local(t)
        if d.date() != self.meter_day:
            self.hours.clear()
            self.meter_day = d.date()
        row = self.hours.setdefault(d.hour, {})
        solar = self.solar(t)
        loads = dict(power=watts, solar=solar, bought=max(0, watts-solar), sold=max(0, solar-watts))
        if self.home.car:
            car = self.s[self.home.car["power"]] if t >= self.start else 0
            loads.update(car=car, car_sun=min(car, max(0, solar - (watts - car))))
            if car and self.charging:
                self.charging["kwh"] += car * seconds / 3.6e6
                self.charging["sun"] += loads["car_sun"] * seconds / 3.6e6
        loads.update({m["power"]: self.machine(m, t) for m in self.home.machines.values()})
        for key, load in loads.items():
            row[key] = row.get(key, 0) + load * seconds

    def heat(self, dt):
        watts = 0
        for r in self.home.rooms.values():
            h, t = r.get("heating"), self.s.get(r.get("temperature"))
            if not h or t is None:
                continue
            a = self.a[h["entity"]]
            want = a["temperature"]
            if dt:
                t += dt * ((want + .1 - t) / 1500 if a.get("hvac_action") == "heating" else (max(want - .3, 14) - t) / 9000)
                self.s[r["temperature"]] = t
            a["hvac_action"] = "heating" if t < want - .05 else "idle"
            if t < want - .05:
                watts += HEATER_W * min(1, max(.25, (want - t) / 2))
        return round(watts)

    def power(self, asked=False):
        t = self.last
        watts = BASE_W + self.heat(0) + (60 if self.running else 0)
        watts += sum(LAMP_W for l in self.home.lights.values() if self.s[l["entity"]] == "on")
        for i in self.home.outside:
            r = self.home.rooms[i]
            if "temperature" in r:
                self.s[r["temperature"]] = self.outdoors(r, t)
        solar = self.solar(t)
        for m in self.home.machines.values():
            self.s[m["power"]] = self.machine(m, t)
            watts += self.s[m["power"]]
        if (c := self.home.car):
            mode, charge = self.s[c["mode"]], 0
            free = solar - watts + (self.plant.watts("pool_heat", t) if self.plant.pool and self.plant.heat == "sun" else 0)  # the car comes before the pool
            if self.s[c["plugged"]] == "on" and self.s[c["battery"]] < self.s[c["limit"]]:
                if mode == "now" or mode == "ready" and t >= self.must_start():
                    charge = c["watts"]
                elif mode in ("sun", "ready") and min(c["watts"], free) >= 1400:
                    charge = min(c["watts"], free)
            if bool(charge) != bool(self.s[c["power"]]):
                self.event(c, "charging started" if charge else "charging finished", "car")
                if charge:
                    self.charging = dict(start=t, end=None, kwh=0, sun=0)
                elif self.charging:
                    self.charged.append(dict(self.charging, end=t))
                    self.charging = None
            self.s[c["power"]] = charge
            watts += charge
        if self.plant.pool and (asked or t % 60 == 0):  # after the car, with what is left
            was = self.plant.watts("pool_heat", t) + self.plant.watts("pool_pump", t)
            self.plant.spare(watts - self.plant.watts("pool_heat", t), solar, t)
            watts += self.plant.watts("pool_heat", t) + self.plant.watts("pool_pump", t) - was
            for m in self.home.machines.values():
                if m.get("by", "").startswith("pool"):
                    self.s[m["power"]] = self.machine(m, t)
        e = self.home.energy
        if e:
            self.s[e["power"]] = watts
            if "solar" in e:
                self.s[e["solar"]["power"]] = solar
            if "grid" in e:
                self.s[e["grid"]] = watts - solar
        self.watts = watts
        if t % STEP == 0:
            t = int(t)
            if self.points[-1]["t"] == t:
                self.points.pop()
            self.sample(t, watts)

    def ready_at(self):
        """The next time the clock shows what was chosen."""
        d = self.local(self.last)
        h, m = map(int, self.s[self.home.car["ready"]].split(":"))
        at = d.replace(hour=h, minute=m, second=0, microsecond=0)
        return (at if at > d else at + timedelta(days=1)).timestamp()

    def must_start(self):
        """The latest moment to begin with full power and still be ready. A quarter of an hour is kept in hand."""
        c = self.home.car
        need = max(0, self.s[c["limit"]] - self.s[c["battery"]]) * c["size_kwh"] * 36000 / c["watts"]
        return self.ready_at() - need - 900

    def water(self, i, on):
        if self.running and (on or i == self.running):
            z = self.home.zones[self.running]
            self.s[z["valve"]] = "off"
            self.event(z, "watering stopped", "garden")
            self.running = None
        if on:
            z = self.home.zones[i]
            self.running, self.until = i, self.last + 60 * z["minutes"]
            self.watered[i] = self.last
            self.s[z["valve"]] = "on"
            self.event(z, "watering started", "garden")

    def move(self, device, opened, seconds, words, kind):
        """The garage door and the sun roof take their time, and can turn round on the way."""
        entity = device["entity"]
        state = "opening" if opened else "closing"
        if self.s[entity] == state:
            return
        distance = abs(int(opened) - self.position.get(entity, 0))
        if not distance:
            self.finish.pop(entity, None)
            self.s[entity] = "open" if opened else "closed"
            return
        self.finish[entity] = (self.last + seconds * distance, seconds, device, words, kind)
        self.s[entity] = state
        self.event(device, words[state], kind)

    def garage(self, opened):
        self.move(self.home.door, opened, 12, dict(opening="opening", closing="closing", open="open", closed="closed"), "locks")

    def drive_gate(self, opened):
        self.move(self.home.gate, opened, 14, GATE, "locks")

    def windy(self, t):
        return self.sky(int(t // 3600))["wind"] >= WINDY

    def roof_wish(self, t):
        """Out in rain and strong sun, in when it blows or the sun is low. None is neither: it stays as it is."""
        if self.windy(t):
            return False
        sun = self.sunshine(int(t // 60))
        return True if self.sky(int(t // 3600))["rain"] or sun >= .5 else False if sun < .35 else None

    def move_roof(self, out):
        self.move(self.home.roof, out, 20, dict(opening="goes out", closing="goes in", open="is out", closed="is in"), "home")

    def watch_roof(self):
        roof, wish = self.home.roof, self.roof_wish(self.last)
        if wish is None or self.s[roof["auto"]] != "on" and not self.windy(self.last):
            return
        if wish != (self.s[roof["entity"]] in ("open", "opening")):
            self.move_roof(wish)

    def advance(self, now):
        c = self.home.car
        while self.last < now:
            t = self.last
            minute = (t // 60 + 1) * 60
            end = min(now, minute, self.until if self.running else now, *(f[0] for f in self.finish.values()), *self.watch.times(), *self.plant.times())
            rate = self.s[c["power"]] / (36000 * c["size_kwh"]) if c else 0
            if rate:
                full = t + (self.s[c["limit"]] - self.s[c["battery"]]) / rate
                end = min(full, end)
                self.s[c["battery"]] = self.s[c["limit"]] if end == full else self.s[c["battery"]] + rate * (end-t)
            dt = end - t
            self.count(t, dt, self.watts)
            self.last = end
            self.media.advance(end)
            for entity, (finish, seconds, device, words, kind) in list(self.finish.items()):
                opening = self.s[entity] == "opening"
                self.position[entity] = int(opening) + (finish - end) / seconds * (-1 if opening else 1)
                if end == finish:
                    del self.finish[entity]
                    self.s[entity] = "open" if opening else "closed"
                    self.event(device, words[self.s[entity]], kind)
            rain = self.sky(int(t // 3600))["rain"]
            dry = .35 + 1.5 * self.sunshine(int(t // 60))
            for i, z in self.home.zones.items():
                v = z["moisture"]
                gain = (95 if self.running == i else 0) + 6 * rain - dry
                self.s[v] = min(100, max(0, self.s[v] + gain * dt / 3600))
            if self.running and end == self.until:
                self.water(self.running, False)
            self.watch.advance(end)
            self.plant.tick(end, dt)
            if end == minute:
                self.watch.minute(end)
                self.plant.minute(end)
                self.heat(min(60, end - self.start))
                if self.home.roof:
                    self.watch_roof()
            self.power()

    chance = staticmethod(chance)

    def here(self, r, t):
        """Is somebody there? Outside only by day and when it is dry, and not so often."""
        k = chance("who", r["id"], int(t // 240))
        if r["id"] not in self.home.outside:
            return k > .82
        return k > .93 and 8 <= self.local(t).hour < 22 and not self.sky(int(t // 3600))["rain"]

    def states(self):
        with self.lock:
            self.advance(self.clock())
            for r in self.home.rooms.values():
                if "presence" in r:
                    self.s[r["presence"]] = "on" if self.here(r, self.last) else "off"
            return {e: {"state": str(round(v, 1)) if isinstance(v, float) else str(v), "attributes": dict(self.a.get(e, {}))}
                    for e, v in self.s.items()}

    @contextmanager
    def hands(self):
        """For what changes the state directly: first up to this moment, and then the electricity again."""
        with self.lock:
            self.advance(self.clock())
            yield
            self.power(True)

    def call(self, what, entity, **data):
        with self.lock:
            self.advance(self.clock())
            if what == "water":
                self.water(entity, data["on"])
            elif what == "garage":
                self.garage(data["open"])
            elif what == "gate":
                self.drive_gate(data["open"])
            elif what == "roof":
                self.s[self.home.roof["auto"]] = "on" if data.get("auto") else "off"
                if "open" in data:
                    self.move_roof(data["open"])
                self.watch_roof()
            elif entity not in self.s:
                raise KeyError(entity)
            elif what == "car":
                self.s[entity] = data["value"]
            elif what in ("on", "off"):
                self.s[entity] = what
                self.a[entity].update(data)
            elif what == "temperature":
                self.a[entity]["temperature"] = data["value"]
            elif what in ("locked", "unlocked", "disarmed", "armed_home", "armed_away"):
                self.s[entity] = what
            else:
                raise KeyError(what)
            self.power(True)


from .machines import Machines  # noqa: E402  these three use the numbers above
from .media import Media  # noqa: E402
from .watch import GATE, Watch  # noqa: E402
