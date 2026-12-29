"""The pool, the two robots, the blinds, the air and the sensors that warn. All of it only numbers, like the rest of the made-up house."""
import math
from bisect import bisect_right

from . import ways
from .home import inside

DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
LEVELS = {"low": .3, "normal": .55, "high": 1}
DAMP, STUFFY = 65, 1000  # % and ppm. Above this the ventilation goes up by itself
AHEAD, WET = 45, 7200  # seconds of the way that are told in advance; how long the grass stays wet after rain
QUIET = (21, 8)


class Cannot(ValueError):
    """Why it cannot be done, in plain words."""


class Robot:
    """Drives along a line from its dock, and finds its own way back."""

    def __init__(self, plan, speed, last, back):
        self.g, self.dock, self.speed, self.last, self.back = plan["ground"], plan["start"], speed, last, back
        self.state, self.why, self.battery = "docked", None, 100.0
        self.work, self.done = [], 0.0  # the line to work along, in metres, and how much of it is done
        self.line, self.sums, self.s, self.lead = [self.g.at(self.dock)], [0], 0.0, 0.0
        self.home = False

    def put(self, line, home, lead=0):
        self.line, self.sums, self.s, self.home, self.lead = line, [0], 0.0, home, lead
        for a, b in zip(line, line[1:]):
            self.sums.append(self.sums[-1] + math.dist(a, b))

    def spot(self, s):
        k = min(max(bisect_right(self.sums, s) - 1, 0), len(self.line) - 1)
        if k == len(self.line) - 1:
            return self.line[-1]
        a, b, f = self.line[k], self.line[k + 1], (s - self.sums[k]) / (self.sums[k + 1] - self.sums[k] or 1)
        return a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f

    @property
    def at(self):
        return self.spot(self.s)

    def way(self, to):
        return self.g.metres(self.g.way(self.g.near(self.at), self.g.near(to)) or [self.g.near(to)])

    def left(self):
        """The part of the work that is not done yet."""
        gone, out = 0, []
        for a, b in zip(self.work, self.work[1:]):
            d = math.dist(a, b)
            if gone + d > self.done:
                if not out:
                    f = (self.done - gone) / d
                    out.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
                out.append(b)
            gone += d
        return out

    def go(self):
        rest = self.left()
        if not rest:
            self.work, self.done, rest = [], 0.0, None
            return False
        there = [self.at, *self.way(rest[0])]
        self.put(there + rest, False, ways.length(there + rest[:1]))
        self.state, self.why = "working", None
        return True

    def return_(self, why=None):
        if self.state not in ("docked", "charging"):
            self.put([self.at, *self.way(self.g.at(self.dock))], True)
            self.state, self.why = "returning", why

    def drive(self, dt):
        """How many metres were worked."""
        before = max(0, self.s - self.lead)
        self.s = min(self.sums[-1], self.s + self.speed * dt)
        worked = 0 if self.home else max(0, self.s - self.lead) - before
        self.done += worked
        self.battery = max(0, self.battery - dt / 60 / self.last * 100)
        if self.s >= self.sums[-1] - 1e-6:
            if self.home:
                self.state = "charging"
            else:
                self.work, self.done = [], 0.0
        return worked

    def rest(self, dt):
        """On the way home, or in the dock."""
        if self.state == "returning":
            self.drive(dt)
        elif self.state == "charging":
            self.battery = min(100, self.battery + dt / 60 / self.back * 100)
            if self.battery > 100 - 1e-6:
                self.battery, self.state = 100.0, "docked"

    def track(self, t):
        """Where it is, and where it will be in the next seconds, so that a drawing can move it evenly."""
        moving = self.state in ("working", "returning")
        out = [[round(t, 1), *(round(v, 2) for v in self.at)]]
        if moving:
            end = min(self.sums[-1], self.s + self.speed * AHEAD)
            for k in range(bisect_right(self.sums, self.s), len(self.line)):
                if self.sums[k] >= end:
                    break
                out.append([round(t + (self.sums[k] - self.s) / self.speed, 1), *(round(v, 2) for v in self.line[k])])
            out.append([round(t + (end - self.s) / self.speed, 1), *(round(v, 2) for v in self.spot(end))])
        return out

    def trail(self, metres=60):
        """The last part of the way, for the plan."""
        a, out = max(0, self.s - metres), []
        if self.s <= 0:
            return out
        out.append(self.spot(a))
        out += [p for p, d in zip(self.line, self.sums) if a < d < self.s]
        return [[round(v, 2) for v in p] for p in out + [self.at]]


class Machines:
    def __init__(self, demo, home):
        self.d, self.home, h = demo, home, home.data
        self.pool, self.vent = h.get("pool"), h.get("ventilation")
        self.blinds = {b["id"]: b for b in h.get("blinds", [])}
        self.safety = {s["id"]: s for s in h.get("safety", [])}
        self.air = {a["room"]: a["co2"] for a in h.get("air", [])}
        plan = ways.of(home) if h.get("mower") or h.get("vacuum") else {}
        t = demo.start
        if self.pool:
            self.water, self.want, self.heat, self.cover, self.target = 26.2, 28, "sun", 1.0, 1.0
            self.cover_state, self.pump_hours, self.heating = "open", [10, 16], False
        self.mower = self.vacuum = None
        if "mower" in plan:
            self.mower = Robot(plan["mower"], .35, 150, 70)
            self.lawn = self.mower.g.metres(plan["mower"]["line"])
            self.area, self.lawn_length = plan["mower"]["area"], ways.length(self.lawn)
            self.days, self.at, self.cut, self.cut_day, self.wet = [0, 2, 4, 5], "10:00", 0.0, demo.first, 0
            self.started = None
        if "vacuum" in plan:
            v = self.vacuum = Robot(plan["vacuum"], .3, 110, 90)
            self.floor = {i: v.g.metres(line) for i, line in plan["vacuum"]["rooms"].items()}
            self.todo, self.room, self.bin = [], None, 62.0
            self.cleaned = {i: t - 3600 * (20 + 30 * demo.chance(i, "clean")) for i in self.floor}
            self.vac_days, self.vac_at = [0, 2, 5], "10:30"
        self.shut = {i: 0.0 for i in self.blinds}  # 0 is up, 100 is down
        self.to = dict(self.shut)
        self.level, self.filter = "auto", 74
        self.warn = {}  # sensor: until when, of the warning that is being tried
        self.seen = set()
        self.humid = {}
        self.tick(t, 0)
        if self.mower and self.due(self.days, self.at, t) and not demo.sky(int(t // 3600))["rain"]:
            self.start_mower()
            hour, m = map(int, self.at.split(":"))
            gone = t - demo.local(t).replace(hour=hour, minute=m, second=0, microsecond=0).timestamp()
            for _ in range(int(gone // 10)):
                self.cut += self.mower.drive(10)
        if self.vacuum and self.due(self.vac_days, self.vac_at, t):
            self.clean(list(self.floor))
            for k in range(60, 0, -1):
                self.sweep(t - k * 10, 10)

    # ---- small helps
    def due(self, days, at, t):
        d = self.d.local(t)
        hour, minute = map(int, at.split(":"))
        return d.weekday() in days and hour * 60 + minute <= d.hour * 60 + d.minute < hour * 60 + minute + 60

    def quiet(self, t):
        hour = self.d.local(t).hour
        return hour >= QUIET[0] or hour < QUIET[1]

    def anybody(self, kinds, t):
        return next((r for r in self.home.rooms.values() if r["kind"] in kinds and r["id"] in self.home.outside and self.d.here(r, t)), None)

    def swimmers(self, t):
        return bool(self.pool and self.d.here(self.home.rooms[self.pool["room"]], t))

    def say(self, device, text, kind="machines"):
        self.d.event(device, text, kind)

    # ---- electricity
    def watts(self, by, t):
        """What a machine takes at this moment. The demo's meter counts it with all the rest."""
        if by == "pool_heat":
            return self.pool["heat_watts"] if self.heating else 0
        if by == "pool_pump":
            return self.pool["pump_watts"] if self.pumping(t) else 0
        if by == "ventilation":
            return round(self.vent["watts"] * LEVELS[self.now_level()] ** 2)
        robot = {"mower": self.mower, "vacuum": self.vacuum}.get(by)
        return (28 if by == "mower" else 24) if robot and robot.state == "charging" else 0

    def before(self, by, t):
        """The same for a time before the demo was started."""
        hour = self.d.local(t).hour
        return {"pool_pump": self.pool["pump_watts"] if self.pool and 10 <= hour < 16 else 0, "ventilation": round(self.vent["watts"] * .3) if self.vent else 0}.get(by, 0)

    def pumping(self, t):
        a, b = self.pump_hours
        return self.heating or a <= self.d.local(t).hour < b

    def spare(self, watts, solar, t):
        """The heat pump gets what is left after the house and the car. It does not start and stop all the time."""
        if not self.pool:
            return
        cold = self.water < self.want - (0 if self.heating else .2)
        enough = solar - watts >= self.pool["heat_watts"] * (.75 if self.heating else 1)
        on = cold and self.heat != "off" and (self.heat == "on" or enough)
        if on != self.heating:
            self.heating = on
            self.say(self.pool, "heating started" if on else "heating stopped")

    # ---- the air
    def damp(self, r, t):
        """Someone showers now and then, and then the bathroom is damp for a while."""
        minute, extra = int(t // 60), 0
        for k in range(4):
            block = minute // 15 - k
            if self.d.chance("shower", r["id"], block) > .955 and 6 <= self.d.local(block * 900).hour < 23:
                extra = max(extra, 34 * math.exp(-(minute - block * 15) / 22))
        return round(44 + 6 * self.d.chance(r["id"], "h") + extra, 1)

    def co2(self, room, t):
        r, m = self.home.rooms[room], t // 60 / 15
        a, b = (self.d.chance("air", room, int(m) + k) for k in (0, 1))
        busy = a + (b - a) * (m % 1)
        night = r["kind"] == "bed" and self.quiet(t)
        return round(470 + 380 * busy + (240 if night else 0))

    def now_level(self):
        if self.level != "auto":
            return self.level
        worst = max(self.humid.values(), default=0)
        air = max((self.co2(i, self.d.last) for i in self.air), default=0)
        return "high" if worst > DAMP or air > STUFFY else "low" if self.quiet(self.d.last) else "normal"

    # ---- the pool
    def cover_to(self, opened, t):
        if not opened and self.swimmers(t):
            raise Cannot("Somebody is at the pool. The cover stays open")
        self.target = 1.0 if opened else 0.0
        if self.cover != self.target:
            self.cover_state = "opening" if opened else "closing"
            self.say(self.pool, f"cover {self.cover_state}")

    # ---- the robots
    def start_mower(self):
        m = self.mower
        if not m.work:
            m.work, m.done = list(self.lawn), 0.0
        self.started = self.d.last
        m.go()
        self.say(self.home.data["mower"], "started")

    def hold(self, t):
        """Why the mower may not drive, if there is a reason."""
        if self.d.sky(int(t // 3600))["rain"]:
            return "It is raining", True
        if t < self.wet:
            return "The grass is still wet", True
        z = self.home.zones.get(self.d.running)
        if z and self.home.rooms[z["room"]]["kind"] == "lawn":
            return "The lawn is being watered", True
        if self.anybody(("lawn",), t):
            return "Somebody is on the lawn", False
        return None

    def next_room(self):
        v = self.vacuum
        if v.work or not self.todo:
            return bool(v.work)
        self.room = self.todo[0]
        v.work, v.done = list(self.floor[self.room]), 0.0
        return True

    def clean(self, rooms):
        v = self.vacuum
        if v.state in ("working", "paused", "waiting"):
            raise Cannot("It is cleaning already")
        if self.bin >= 98:
            raise Cannot("The dustbin is full. Empty it first")
        if v.battery < 20:
            raise Cannot("The battery is too low. It is charging")
        at = [i for i in self.floor if i in rooms]
        self.todo = sorted(at, key=lambda i: math.dist(self.floor[i][0], v.g.at(v.dock)))
        v.work = []
        self.next_room()
        v.go()
        self.say(self.home.data["vacuum"], "started")

    def robots(self, t, dt):
        """First what each robot does from the beginning of this step, then the driving itself."""
        if self.mower:
            self.mow(t, dt)
        if self.vacuum:
            self.sweep(t, dt)

    def mow(self, t, dt):
        m, begin = self.mower, t - dt
        if self.d.local(begin).date() != self.cut_day:
            self.cut, self.cut_day = 0.0, self.d.local(begin).date()
        if self.d.sky(int(begin // 3600))["rain"]:
            self.wet = begin + WET
        why = self.hold(begin)
        if m.state == "working":
            if why and why[1]:
                m.return_(why[0])
            elif why:
                m.state, m.why = "waiting", why[0]
            elif m.battery < 15:
                m.return_("The battery is low")
        elif m.state == "waiting" and not (why and not why[1]):
            m.go() if m.work and not why else m.return_(why and why[0])
        elif m.state == "docked" and m.why and m.work and not why and not self.quiet(begin):
            m.go()  # what stopped it is over
        if m.state == "working":
            self.cut += m.drive(dt)
            if not m.work:
                m.return_()
                self.say(self.home.data["mower"], "finished the lawns")
        else:
            m.rest(dt)

    def sweep(self, t, dt):
        v, begin = self.vacuum, t - dt
        if v.state == "working" and self.quiet(begin):
            v.return_("Quiet hours")
        elif v.state == "working" and (v.battery < 12 or self.bin >= 100):
            v.return_("The battery is low" if v.battery < 12 else "The dustbin is full")
        if v.state == "working":
            self.bin = min(100, self.bin + v.drive(dt) * .012)
            if not v.work:
                self.cleaned[self.room] = t
                self.todo = self.todo[1:]
                if self.next_room():
                    v.go()
                else:
                    self.room = None
                    v.return_()
                    self.say(self.home.data["vacuum"], "finished")
        else:
            v.rest(dt)

    def minute(self, t):
        """What only needs a look once a minute."""
        now = self.d.local(t).strftime("%H:%M")
        day = self.d.local(t).weekday()
        if self.mower and now == self.at and day in self.days and self.mower.state in ("docked", "charging") and self.mower.battery > 30:
            why = self.hold(t)
            if why and why[1]:
                self.mower.work, self.mower.done = self.mower.work or list(self.lawn), self.mower.done
                self.mower.why = why[0]
            else:
                self.start_mower()
        if self.vacuum and now == self.vac_at and day in self.vac_days and self.vacuum.state in ("docked", "charging"):
            try:
                self.clean(list(self.floor))
            except Cannot as e:
                self.vacuum.why = str(e)

    def tick(self, t, dt):
        """Time goes by."""
        if self.pool:
            r = self.home.rooms[self.pool["room"]]
            air = self.d.outdoors(r, t)
            loss = (self.water - air) * (.003 if self.cover < .5 else .0075) - .09 * self.d.sunshine(int(t // 60))
            self.water += dt / 3600 * ((self.pool["heat_watts"] * 5 / 1163 / self.pool["m3"] if self.heating else 0) - loss)
            if self.cover_state == "closing" and self.swimmers(t):
                self.cover_state, self.target = "stopped", self.cover
                self.say(self.pool, "cover stopped, somebody is there")
            if self.cover != self.target:
                step = dt / 40
                self.cover = min(self.target, self.cover + step) if self.target > self.cover else max(self.target, self.cover - step)
            if self.cover == self.target and self.cover_state in ("opening", "closing"):
                self.cover_state = "open" if self.target else "closed"
        self.robots(t, dt)
        for i in self.shut:
            gap = self.to[i] - self.shut[i]
            self.shut[i] += max(-dt * 5, min(dt * 5, gap))
        for r in self.home.rooms.values():
            if r["kind"] == "bath":
                self.humid[r["id"]] = self.damp(r, t)
                if "humidity" in r:
                    self.d.s[r["humidity"]] = self.humid[r["id"]]
        for i, until in list(self.warn.items()):
            if t >= until:
                del self.warn[i]
                self.seen.discard(i)
                self.say(self.safety[i], "all well again", "safety")

    def times(self):
        """The next moment at which something ends, so that nothing overshoots."""
        t, out = self.d.last, list(self.warn.values())
        for robot in (self.mower, self.vacuum):
            if robot and robot.state in ("working", "returning"):
                out.append(t + max(.05, (robot.sums[-1] - robot.s) / robot.speed))
            if robot and robot.state == "charging":
                out.append(t + max(.05, (100 - robot.battery) * robot.back * .6))
        if self.pool and self.cover != self.target:
            out.append(t + max(.05, abs(self.target - self.cover) * 40))
        return out

    # ---- the day of each machine
    def appliance(self, m, t):
        """How long a washing machine still runs. It works in whole periods, so the end is known."""
        block, now = int(t // 2700), self.d.machine(m, t) > 0
        if not now:
            return None
        end = (block + 1) * 2700
        while self.d.machine(m, end + 60) > 0 and end - t < 4 * 3600:
            end += 2700
        return end

    def last_run(self, m, t):
        for k in range(1, 60):
            at = int(t // 2700) * 2700 - k * 2700 + 60
            if self.d.machine(m, at) > 0:
                return (at // 2700 + 1) * 2700
        return None

    # ---- what the page is told
    def view(self, t, mine, all_of_it):
        """What the machines do. Rooms that are not mine are left out by the caller's list."""
        out = {}
        if self.pool and self.pool["room"] in mine and all_of_it:
            out["pool"] = dict(name=self.pool["name"], room=self.pool["room"], water=round(self.water, 1), want=self.want, mode=self.heat, heating=self.heating, watts=self.watts("pool_heat", t),
                               pump=self.pumping(t), hours=self.pump_hours, cover=round(self.cover, 3), state=self.cover_state, swimmers=self.swimmers(t), air=self.d.outdoors(self.home.rooms[self.pool["room"]], t))
        lawns = {r["id"] for r in self.home.rooms.values() if r["kind"] == "lawn"}
        if self.mower and lawns <= mine and all_of_it:
            m, c = self.mower, self.home.data["mower"]
            out["mower"] = dict(name=c["name"], room=c["room"], state=m.state, why=m.why, battery=round(m.battery), track=m.track(t), trail=m.trail(), dock=c["dock"], cut=round(min(self.area, self.cut * self.area / self.lawn_length)),
                                area=round(self.area), part=round(100 * m.done / self.lawn_length) if m.work else 0, days=self.days, at=self.at)
        if self.vacuum and all_of_it and self.home.data["vacuum"]["room"] in mine:
            v, c = self.vacuum, self.home.data["vacuum"]
            rooms = [dict(id=i, name=self.home.rooms[i]["name"], last=round(w)) for i, w in self.cleaned.items() if i in mine]
            out["vacuum"] = dict(name=c["name"], room=c["room"], floor=self.home.rooms[c["room"]]["floor"], state=v.state, why=v.why, battery=round(v.battery), bin=round(self.bin), track=v.track(t), trail=v.trail(), dock=c["dock"],
                                 now=self.home.rooms[self.room]["name"] if self.room and v.state != "docked" else None, todo=len(self.todo), rooms=rooms, days=self.vac_days, at=self.vac_at, quiet=self.quiet(t))
        if self.vent and all_of_it and self.vent["room"] in mine:
            out["air"] = dict(name=self.vent["name"], level=self.level, now=self.now_level(), filter=self.filter, watts=self.watts("ventilation", t),
                              rooms=[dict(id=i, name=self.home.rooms[i]["name"], co2=self.co2(i, t)) for i in self.air if i in mine],
                              baths=[dict(id=i, name=self.home.rooms[i]["name"], hum=round(v), damp=v > DAMP) for i, v in self.humid.items() if i in mine])
        if all_of_it and (rows := [m for m in self.home.machines.values() if m.get("appliance") and m["room"] in mine]):
            out["appliances"] = [dict(id=m["id"], name=m["name"], room=m["room"], end=self.appliance(m, t), last=self.last_run(m, t)) for m in rows]
        return out

    def blind_view(self, mine):
        return [dict(id=i, name=b["name"], room=b["room"], shut=round(self.shut[i]), to=self.to[i]) for i, b in self.blinds.items() if b["room"] in mine]

    def safety_view(self, mine):
        return [dict(id=i, name=s["name"], room=s["room"], kind=s["kind"], warn=i in self.warn, seen=i in self.seen) for i, s in self.safety.items() if s["room"] in mine]
