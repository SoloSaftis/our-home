"""The page and its few questions. Every answer is cut down to what the signed-in person may see before it leaves here."""
import hashlib
import json
import math
import re
import sys
import threading
import time
import traceback
from collections import deque
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from itertools import islice
from pathlib import Path

from .demo import DAY, STEP
from .heatplan import Plans, limits
from .home import RIGHTS, TIME
from .machines import DAYS, LEVELS, Cannot
from .mcp import Mcp
from .media import LIBRARY
from .media import Wrong as NoMusic
from .people import No
from .watch import QUIET

WEB = Path(__file__).resolve().parent.parent / "web"
KINDS = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".webp": "image/webp", ".glb": "model/gltf-binary"}
# Only the files that are there when the program starts, by their full names, can be asked for.
FILES = {"/" + p.relative_to(WEB).as_posix(): p for p in sorted(WEB.rglob("*")) if p.is_file() and p.suffix in KINDS}
FILES["/"] = FILES["/index.html"]
MARKS = {}
SHOWS = {"candle": "Candlelight", "fire": "Fireplace", "sunset": "Sunset", "ocean": "Ocean",
         "polar": "Northern lights", "stars": "Starry night", "cinema": "Cinema", "party": "Garden party"}
STATES = ("open", "opening", "closed", "closing")


def mark(path):
    """A short sign for what is in a file, so that a browser need not fetch the same furniture twice."""
    was = (path.stat().st_mtime_ns, path.stat().st_size)
    if MARKS.get(path, (None,))[0] != was:
        MARKS[path] = was, '"' + hashlib.sha256(path.read_bytes()).hexdigest()[:20] + '"'
    return MARKS[path][1]


def heater(row):
    """What a heater does now. None: it does not answer. on: it does not say if it is warming."""
    s, act = row.get("state"), row.get("attributes", {}).get("hvac_action")
    if s not in ("off", "heat", "cool", "heat_cool", "auto", "dry", "fan_only"):
        return None
    return "off" if s == "off" or act == "off" else "warming" if act in ("heating", "preheating") else "cooling" if act == "cooling" else "idle" if act == "idle" else "on"


def number(v, lo, hi):
    """A reading that cannot be true is no reading."""
    if isinstance(v, bool): return None
    try:
        v = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return v if math.isfinite(v) and lo <= v <= hi else None


class App:
    def __init__(self, home, people, house, clock=time.time):
        self.home, self.people, self.house, self.clock, self.mu = home, people, house, clock, threading.RLock()
        self.raw, self.at, self.known, self.real = {}, 0, {}, getattr(house, "real", False)
        self.points, self.events = house.points, deque(maxlen=300)
        self.shows, self.saved = {}, {}
        self.rows = {"tasks": [], "shopping": [], "dates": []}
        if self.real:
            house.board.setup(people)
        self.serial = 0
        for key, rows in home.data.get("demo_board", {}).items():
            for row in rows:
                if key == "shopping":
                    self.add_row(key, row)
                else:
                    text, a, b = row
                    days = b if key == "tasks" else a
                    day = (house.first + timedelta(days=days)).isoformat() if days is not None else None
                    self.add_row(key, text, day, a if key == "tasks" else b)
        if self.real: house.shows.attach(people)
        self.fill()
        self.heating = Plans(self)
        if self.real: house.heat.plans = self.heating
        self.look()

    def fill(self):
        for ago, room, text in self.home.data.get("demo_events", []):
            self.events.append({"t": self.clock() - ago * 60, "room": room, "text": text, "kind": "home"})

    def value(self, entity, lo, hi):
        return number(self.raw.get(entity, {}).get("state"), lo, hi)

    def word(self, entity):
        v = self.raw.get(entity, {}).get("state")
        if self.real and self.home.alarm and entity == self.home.alarm["entity"] and v not in (
                "armed_away", "armed_home", "armed_night", "armed_vacation", "armed_custom_bypass",
                "disarmed", "arming", "disarming", "pending", "triggered"):
            return None
        return None if v in (None, "unknown", "unavailable", "") else v

    def temperature(self, r):
        if "temperature" not in r and r.get("heating"):  # many heaters measure the room themselves
            return number(self.raw.get(r["heating"]["entity"], {}).get("attributes", {}).get("current_temperature"), -40, 60)
        return self.value(r.get("temperature"), -40, 60)

    def look(self):
        with self.mu:
            self.raw = self.house.states()
            self.at = self.house.last
            self.events.extend(self.house.events)
            self.house.events.clear()
            if self.known:
                self.notice(self.known)
            self.known.update({e: s for e, s in self.raw.items() if s.get("state") not in (None, "unknown", "unavailable", "")})  # after a silence we compare with what was last known

    def notice(self, old):
        def turned(e):
            a, b = old.get(e, {}).get("state"), self.word(e)
            return b if b is not None and a is not None and a != b else None
        for r in self.home.rooms.values():
            for l in r.get("lights", []):
                if (v := turned(l["entity"])):
                    self.event(r["id"], f"{l['name']} turned {v}", "light")
            for o in r.get("openings", []):
                if (v := turned(o["entity"])):
                    self.event(r["id"], f"{o['name']} {'opened' if v == 'on' else 'closed'}", "home")
        for k in self.home.locks.values():
            if (v := turned(k["entity"])):
                self.event(k["room"], f"{k['name']} {v}", "locks")
        if self.home.alarm and (v := turned(self.home.alarm["entity"])):
            self.event(None, {"disarmed": "Alarm turned off", "armed_home": "Alarm set for the night", "armed_away": "Alarm set, nobody home", "triggered": "The alarm went off", "arming": "The alarm is being set", "pending": "The alarm waits for the code"}.get(v, "Alarm: " + v.replace("_", " ")), "alarm")

    def event(self, room, text, kind):
        self.events.append({"t": self.clock(), "room": room, "text": text, "kind": kind})

    def by_ai(self, who, what, fields):
        """Written down for the person it acts for and for the owner. Nobody else sees it."""
        with self.mu:
            said = ", ".join(f"{k} {v}" for k, v in fields.items() if k != "sure" and isinstance(v, (str, int, float)))[:120]
            self.events.append({"t": self.clock(), "room": None, "kind": "ai", "who": who, "text": f"AI for {self.people.person(who)['name']}: {what.lower()}" + (f" ({said})" if said else "")})

    # ---- what one person sees
    def plan(self, who):
        """The drawing and the names, without the names used inside the home."""
        mine, out = set(self.people.rooms(who)), []
        for f in self.home.data["floors"]:
            rooms = [{"id": r["id"], "name": r["name"], "kind": r["kind"], "shape": r["shape"], "windows": r.get("windows", []), "doors": r.get("doors", []), "furniture": r.get("furniture", []), "outer": r.get("outer", "render"),
                      "lights": [{"id": l["id"], "name": l["name"], "at": l["at"], "also": l.get("also", []), "fitting": l.get("fitting"), **({"ends": l["ends"]} if "ends" in l else {}), "dim": bool(l.get("dim")), "color": bool(l.get("color"))} for l in r.get("lights", [])],
                      "heating": {"at": r["heating"]["at"], "min": limits(r["heating"])[0], "max": r["heating"].get("max", 25)} if r.get("heating") else None, **{k: r[k] for k in ("posts", "beams", "poles", "gate") if k in r}}
                     for r in f["rooms"] if r["id"] in mine]
            if rooms:
                out.append({"id": f["id"], "name": f["name"], "rooms": rooms, "outside": bool(f.get("outside")),
                            "size": f.get("size"), "house": f.get("house"), "fall": f.get("fall"), "yard": len(rooms) == len(f["rooms"])})
        return out

    def state(self, who):
        with self.mu:
            p, mine = self.people.person(who), self.people.rooms(who)
            out = {"home": self.home.name, "at": self.at, "zone": str(self.home.tz), "me": {"name": p["name"], "owner": p["owner"], "rights": [r for r in RIGHTS if self.people.may(who, r)]},
                   "demo": not self.real, "contact": bool(self.raw) or not self.real, "allow": self.home.allow, "floors": self.plan(who), "rooms": {}, "lights": {}}
            for i in mine:
                r = self.home.rooms[i]
                q = {"temp": self.temperature(r), "hum": self.value(r.get("humidity"), 0, 100), "here": self.word(r.get("presence")) == "on",
                     "open": [o["name"] for o in r.get("openings", []) if self.word(o["entity"]) == "on"],
                     "watched": len(r.get("openings", [])), "silent": [o["name"] for o in r.get("openings", []) if self.word(o["entity"]) is None]}
                if r.get("heating"):
                    a = self.raw.get(r["heating"]["entity"], {}).get("attributes", {})
                    q["want"], q["warming"] = number(a.get("temperature"), 5, 35), a.get("hvac_action") == "heating"
                    q["heater"] = heater(self.raw.get(r["heating"]["entity"], {}))
                    if self.real and (self.house.say or not self.house.fresh()):
                        q.update(heater=None, temp=None, warming=False)
                    if q["heater"] is None:
                        q.update(want=None, warming=False)
                        if "temperature" not in r: q["temp"] = None
                    q["plan"] = self.heating.view(i)
                out["rooms"][i] = q
                for l in r.get("lights", []):
                    v, b = self.word(l["entity"]), number(self.raw.get(l["entity"], {}).get("attributes", {}).get("brightness"), 0, 255)
                    rgb = self.raw.get(l["entity"], {}).get("attributes", {}).get("rgb_color")
                    colour = None
                    if l.get("color") and isinstance(rgb, (list, tuple)) and len(rgb) == 3 and all(type(x) is int and 0 <= x <= 255 for x in rgb):
                        colour = "#%02x%02x%02x" % tuple(rgb)
                    out["lights"][l["id"]] = {"color": colour, "on": v == "on" if v in ("on", "off") else None, "bri": round(b / 2.55) if b is not None else None}
            if self.people.may(who, "locks"):
                rows = [{"id": k["id"], "name": k["name"], "room": k["room"], "state": self.word(k["entity"])} for k in self.home.locks.values() if k["room"] in mine]
                if rows:
                    out["locks"] = rows
            if self.home.alarm and self.people.may(who, "alarm"):
                out["alarm"] = self.word(self.home.alarm["entity"])
            if self.real:
                with self.house.lock:
                    power, now = self.house.power, {} if self.house.say else self.house.states()
                    if self.home.energy and self.people.may(who, "energy"):
                        out["energy"] = power.energy(mine, now)
                    if self.people.may(who, "machines") and (rows := power.appliances(mine, now)):
                        out["appliances"] = rows
                    if self.home.car and self.home.car["room"] in mine and self.people.may(who, "car"):
                        out["car"] = power.car_state(now)
            elif self.home.energy and self.people.may(who, "energy"):
                out["energy"] = self.electricity()
            self.watched(who, mine, out)
            if self.real and self.people.may(who, "media"):
                media = self.house.media
                players = media.view([i for i, q in media.players.items() if q["room"] in mine])
                moods = [dict(id=m["id"], name=m["name"]) for m in self.moods(who)]
                if players or moods:
                    out["media"] = dict(players=players, moods=moods)
                if players:
                    out["players"] = [dict(id=q["id"], room=q["room"], kind=q["kind"], at=media.players[q["id"]]["at"],
                                           on=("tv" if q["on"] else None) if "tv" in q else "music" if q["playing"] else None) for q in players]
            elif not self.real:
                if self.people.may(who, "media") and (players := [i for i, p in self.house.media.players.items() if p["room"] in mine]):
                    out["media"] = dict(players=self.house.media.view(players), moods=[self.mood_state(m) for m in self.moods(who)])
                places = [dict(id=p["id"], room=p["room"], kind=p["kind"], at=p["at"], on=self.sounding(i)) for i, p in self.house.media.players.items() if p["room"] in mine]
                if places:
                    out["players"] = places
            plant = self.house.plant
            if self.real:
                out.update(self.house.machines.view(set(mine), self.people.may(who, "machines")))
                if self.people.may(who, "garden"):
                    out.update(self.house.water.view(mine))
            else:
                out.update(plant.view(self.at, set(mine), self.people.may(who, "machines")))
            for key, rows in (("blinds", plant.blind_view(mine)), ("safety", plant.safety_view(mine, who) if self.real else plant.safety_view(mine))):
                if rows:
                    out[key] = rows
            if len(mine) == len(self.home.rooms) and "rain" in self.home.data:
                out["rain"] = [{k: g[k] for k in ("over", "pipes", "to")} for g in self.home.data["rain"]]
            if "weather" in self.home.data:
                source = self.house.watch if self.real and self.home.roof else self.house
                if sky := source.weather(self.at):
                    out["weather"] = sky
            if not self.real and self.home.door and self.people.may(who, "locks"):
                d = self.home.door
                v = self.word(d["entity"])
                out["garage_door"] = dict(name=d["name"], room=d["room"], state=v if v in ("open", "opening", "closed", "closing") else None)
            if not self.real and self.home.roof and self.home.roof["room"] in mine:
                d = self.home.roof
                v, auto = self.word(d["entity"]), self.word(d["auto"])
                out["sun_roof"] = dict(name=d["name"], room=d["room"], state=v if v in ("open", "opening", "closed", "closing") else None,
                                       auto=auto == "on" if auto in ("on", "off") else None, wait="Too much wind" if self.house.windy(self.at) else None)
            if not self.real and self.home.car and self.people.may(who, "car"):
                out["car"] = self.car_state()
            if not self.real and "watering" in self.home.data and self.people.may(who, "garden"):
                out["watering"] = [self.zone(i, z) for i, z in self.home.zones.items() if z["room"] in mine]
                out["watering_wait"] = self.wait(self.at)
            if self.real:
                out.update(self.house.board.view(who))
            elif "board" in self.home.data and self.people.may(who, "board"):
                out["board"] = {k: sorted(map(dict, rows), key=lambda r: (r["day"], r["time"] or "") if k == "dates" else r["done"])
                                for k, rows in self.rows.items()}
            if self.real:
                if shows := self.house.shows.view(mine, SHOWS): out["shows"] = shows
                if p["owner"] and self.house.autos.enabled(): out["autos"] = self.house.autos.view()
            if not self.real and any(l.get("color") and l["room"] in mine for l in self.home.lights.values()):
                out["shows"] = {"list": [dict(id=i, name=n) for i, n in SHOWS.items()],
                                "on": {i: dict(v) for i, v in self.shows.items() if i in mine}}
            return out

    def sounding(self, id):
        m = self.house.media
        return "tv" if id in m.tv and m.tv[id]["on"] else "music" if m.queue(id)["playing"] else None

    def watched(self, who, mine, out):
        """The cameras, the bells and the gate, for those who may."""
        w, may = self.house.watch, lambda right: self.people.may(who, right)
        if self.real:
            out.update(w.view(mine, may))
            return
        eye = lambda c: {k: c[k] for k in ("id", "name", "room", "at", "height", "turn", "tilt", "fov")}
        cams = [c for c in w.cameras.values() if c["room"] in mine] if may("cameras") else []
        if cams:
            out["cameras"] = [dict(eye(c), state=w.works(c["id"]), moved=w.moved.get(c["id"]), only_away=bool(c.get("only_away"))) for c in cams]
            ids = [c["id"] for c in cams]
            out["movement"] = [m for m in sorted(w.seen, key=lambda m: -m["t"]) if m["camera"] in ids][:20]
        bells = {i: b for i, b in w.bells.items() if b["room"] in mine} if may("bell") else {}
        if bells:
            rows = [dict({k: r[k] for k in ("id", "bell", "t", "look", "state", "by")}, sky=self.sky_at(r["t"])) for r in reversed(w.rings) if r["bell"] in bells]
            now = w.now()
            if now and now["bell"] in bells:
                out["ringing"] = next(r for r in rows if r["id"] == now["id"])
                if now["quiet"] and not may("locks"):  # at night only those who can open are asked
                    del out["ringing"]
            out["bells"] = [dict(eye(b), opens=b.get("opens"), stand=b["way"][-1], came=b["way"][-2]) for b in bells.values()]
            out["rings"], out["quiet"] = rows, dict(on=w.quiet, since=QUIET[0], until=QUIET[1], now=w.is_quiet(self.at))
        if (cams or bells) and w.visit:
            out["visitor"] = dict(look=w.visit["look"], path=w.visit["path"])
        g = self.home.gate
        if g and g["room"] in mine:
            v = self.word(g["entity"])
            if may("locks"):
                out["gate"] = dict(name=g["name"], room=g["room"], state=v if v in STATES else None, blocked=w.beam(self.at), box=self.at < w.block)

    def sky_at(self, t):
        """The light at that moment, to draw the picture again."""
        s, sun = self.house.sky(int(t // 3600)), self.house.sun(t)
        return dict(cloud=s["cloud"], rain=s["rain"], sun=dict(height=sun["height"], direction=sun["direction"]))

    def car_state(self):
        c = self.home.car
        battery, limit = self.value(c["battery"], 0, 100), self.value(c["limit"], 50, 100)
        if limit is not None and limit % 5:
            limit = None
        watts = self.value(c["power"], 0, c["watts"])
        plugged, mode = self.word(c["plugged"]), self.word(c["mode"])
        done = None
        if watts and battery is not None and limit is not None and limit > battery:
            done = self.at + round((limit-battery) * c["size_kwh"] * 36000 / watts)
        return dict(name=c["name"], room=c["room"], plugged=plugged == "on" if plugged in ("on", "off") else None,
                    battery=battery, limit=limit, watts=watts, mode=mode if mode in ("off", "sun", "ready", "now") else None,
                    km=round(battery * c["size_kwh"] * .06) if battery is not None else None, done=done,
                    ready=self.word(c["ready"]), latest=round(self.house.must_start()) if mode == "ready" else None, **self.charges())

    def charges(self):
        """What charging has cost. Only the electricity that was bought is counted."""
        e, rows = self.home.energy, list(self.house.charged)
        if self.house.charging:
            rows.append(self.house.charging)
        return dict(history=[dict(start=r["start"], end=r["end"], kwh=round(r["kwh"], 1), sun=round(100 * r["sun"] / r["kwh"]) if r["kwh"] else 0,
                                  cost=round((r["kwh"] - r["sun"]) * e["price"], 2) if "price" in e else None) for r in reversed(rows)], size=self.home.car["size_kwh"], most=self.home.car["watts"])

    def wait(self, t):
        return "It is raining" if self.house.sky(int(t // 3600))["rain"] else None

    def zone(self, i, z):
        valve = self.word(z["valve"])
        on = valve == "on" if valve in ("on", "off") else None
        return dict(id=i, name=z["name"], room=z["room"], on=on, left=math.ceil(self.house.until-self.at) if on else 0,
                    moisture=self.value(z["moisture"], 0, 100), minutes=z["minutes"], last=self.house.watered.get(i))

    def electricity(self):
        e = self.home.energy
        rows = self.house.hours if self.house.meter_day == self.house.local(self.at).date() else {}

        def total(key):
            return sum(row.get(key, 0) for row in rows.values()) / 3.6e6

        def hours(key):
            return [round(rows[h].get(key, 0) / 3.6e6, 3) if h in rows else None for h in range(24)]

        price, sell = e.get("price"), e.get("sell", 0)
        # Three hours for the front page, without asking for every room's curves.
        recent = [q["power"] for q in islice(reversed(self.points), 3 * 3600 // STEP + 1)]
        out = dict(now=self.value(e["power"], 0, 100000), recent=recent[::-1], today=round(total("power"), 2), hours=hours("power"),
                   price=price, currency=e.get("currency", ""),
                   cost=round(total("bought" if "grid" in e or "solar" in e else "power") * price - total("sold") * sell, 2) if price is not None else None,
                   machines=[dict(name=m["name"], now=self.value(m["power"], 0, 30000), today=round(total(m["power"]), 2))
                             for m in self.home.machines.values()])
        if "solar" in e:
            peak = e["solar"]["peak"]
            out.update(peak=peak, solar=self.value(e["solar"]["power"], 0, peak), made=round(total("solar"), 2),
                       own=round(total("solar") - total("sold"), 2), hours_solar=hours("solar"))
        if "grid" in e:
            out["grid"] = self.value(e["grid"], -e.get("solar", {}).get("peak", 0), 100000)
        if "solar" in e:
            out.update(self.sun_plan(total))
        if "solar" in e or "grid" in e:
            out.update(bought=round(total("bought"), 2), sold=round(total("sold"), 2),
                       hours_bought=hours("bought"), hours_sold=hours("sold"))
        return out

    def sun_plan(self, total):
        """Where the electricity goes at this moment, the groups of panels, the month, and what the sky should give."""
        h, e = self.house, self.home.energy
        solar, use = h.solar(self.at), h.watts
        car = self.raw_number(self.home.car["power"]) if self.home.car else 0
        home = use - car
        a = min(solar, home)
        b = min(solar - a, car)
        peak = e["solar"]["peak"]
        strings = [dict(name=s["name"], panels=s["panels"], peak=s["peak"], now=round(solar * s["peak"] / peak), today=round(total("solar") * s["peak"] / peak, 2)) for s in e["solar"].get("strings", [])]
        today = h.local(self.at).date()
        days = [h.day(today.replace(day=i)) for i in range(1, today.day)]
        now = dict(day=today.isoformat(), made=total("solar"), used=total("power"), bought=total("bought"), sold=total("sold"))
        month = [{k: round(d[k], 2) if k != "day" else d[k] for k in now} for d in days + [now]]
        midnight = int(h.local(self.at).replace(hour=0, minute=0, second=0, microsecond=0).timestamp())
        out = dict(flow=dict(sun_home=round(a), sun_car=round(b), sun_grid=round(solar - a - b), grid_home=round(home - a), grid_car=round(car - b)), home=round(home), car=round(car),
                   strings=strings, month=month, midnight=midnight, expect=[h.solar(t) for t in range(midnight, midnight + DAY, 1800)],
                   tomorrow=dict(day=(today + timedelta(days=1)).isoformat(), made=round(h.day(today + timedelta(days=1))["made"], 1), word=h.weather(self.at)["days"][1]["word"]))
        if e.get("price") is not None:
            out["month_cost"] = round(sum(d["bought"] for d in month) * e["price"] - sum(d["sold"] for d in month) * e.get("sell", 0), 2)
        return out

    def raw_number(self, entity):
        return self.value(entity, 0, 100000) or 0

    def curves(self, who):
        with self.mu:
            out = {"t": [q["t"] for q in self.points], "rooms": {i: [q["rooms"].get(i) for q in self.points] for i in self.people.rooms(who)}}
            if self.home.energy and self.people.may(who, "energy"):
                for k in ("power", "solar"):
                    if k in self.home.energy:
                        out[k] = [q[k] for q in self.points]
            return out

    def activity(self, who):
        if not self.people.may(who, "activity"):
            raise No(403, "Not allowed")
        mine = set(self.people.rooms(who))
        with self.mu:
            return [e for e in sorted(reversed(self.events), key=lambda e: -e["t"]) if (e["room"] in mine or e["room"] is None) and (e["kind"] != "ai" or e["who"] == who or self.people.person(who)["owner"]) and (e["kind"] not in RIGHTS or self.people.may(who, e["kind"]))][:100]

    def list_people(self, who):
        self.owner(who)
        return {"people": [{"id": i, "name": p["name"], "owner": p["owner"], "rooms": self.people.rooms(i), "rights": p["rights"], "user": p.get("user"), "key": "key" in p, "ai": {k: v for k, v in p["ai"].items() if k != "hash"} if "ai" in p else None} for i, p in self.people.all.items()], "rights": RIGHTS}

    # ---- what one person does
    def owner(self, who):
        if not self.people.person(who)["owner"]:
            raise No(403, "Only the owner can do that")

    def change(self, who, right=None):
        if not self.home.allow["change"]:
            raise No(403, "Look only: this home file does not allow changes")
        if right and not self.people.may(who, right):
            raise No(403, "Not allowed")
        if right in ("locks", "alarm") and not self.home.allow[right]:
            raise No(403, "Look only: this home file does not allow it")

    def light(self, who, id, on, bri=None):
        self.change(who)
        l = self.home.lights.get(id)
        if not l or l["room"] not in self.people.rooms(who):
            raise No(404, "There is no such lamp")
        if not isinstance(on, bool) or bri is not None and (not l.get("dim") or number(bri, 1, 100) is None or isinstance(bri, bool)):
            raise No(400, "That cannot be done")
        self.end_show(l["room"])
        self.house.call("on" if on else "off", l["entity"], **({"brightness": round(float(bri) * 2.55)} if on and bri is not None else {}))

    def all_off(self, who, floor=None):
        self.change(who)
        if floor is not None and not any(self.home.rooms[i]["floor"] == floor for i in self.people.rooms(who)):
            raise No(404, "There is no such floor")
        for l in self.home.lights.values():
            r = self.home.rooms[l["room"]]
            if r["id"] in self.people.rooms(who) and floor in (None, r["floor"]) and self.word(l["entity"]) == "on":
                self.end_show(r["id"])
                self.house.call("off", l["entity"])

    def end_show(self, room, restore=False):
        self.shows.pop(room, None)
        for entity, (state, attrs) in self.saved.pop(room, {}).items():
            if restore:
                self.house.call(state, entity, **attrs)

    def automation(self, who, **body):
        self.owner(who)
        self.change(who)
        if not self.real: raise No(400, "There are no automations here")
        self.house.autos.change(**body)

    def show(self, who, room, show, minutes=30):
        self.change(who)
        if room not in self.people.rooms(who):
            raise No(404, "There is no such room")
        if self.real: return self.house.shows.change(who, room, show, minutes)
        lamps = [l["entity"] for l in self.home.lights.values() if l["room"] == room and l.get("color")]
        if not lamps or show is not None and show not in SHOWS:
            raise No(400, "That show cannot run here")
        if show is None:
            self.end_show(room, True)
            return
        if any(self.word(e) not in ("on", "off") for e in lamps):
            raise No(400, "A lamp is unavailable")
        if room not in self.saved:
            self.saved[room] = {e: (self.word(e), self.raw[e]["attributes"].copy()) for e in lamps}
        for e in lamps:
            self.house.call("on", e)
        self.shows[room] = dict(id=show, since=self.clock())
        self.event(room, f"{SHOWS[show]} started", "light")

    def color(self, who, id, color):
        self.change(who)
        lamp = self.home.lights.get(id)
        if not lamp or lamp["room"] not in self.people.rooms(who):
            raise No(404, "There is no such lamp")
        if not lamp.get("color") or not isinstance(color, str) or not re.fullmatch("#[0-9a-fA-F]{6}", color):
            raise No(400, "That colour cannot be set")
        self.end_show(lamp["room"])
        self.house.call("on", lamp["entity"], rgb_color=list(bytes.fromhex(color[1:])))

    def garage(self, who, open):
        self.change(who, "locks")
        if not self.home.door:
            raise No(404, "There is no garage door")
        if type(open) is not bool:
            raise No(400, "Choose open or closed")
        self.house.call("garage", self.home.door["entity"], open=open)

    def gate(self, who, open=None, box=None):
        self.change(who, "locks")
        g, w = self.home.gate, self.house.watch
        if not g or g["room"] not in self.people.rooms(who):
            raise No(404, "There is no gate")
        if box is True and open is None:  # only in this demo: to try the safety stop
            with self.house.hands():
                w.block = self.clock() + 40
            return
        if type(open) is not bool or box is not None:
            raise No(400, "Choose open or closed")
        if not open and w.beam(self.clock()):
            raise No(409, "Something is in the way of the gate")
        self.house.call("gate", g["entity"], open=open)

    def bell(self, who, act, bell=None, on=None):
        w = self.house.watch
        if not self.people.may(who, "bell"):
            raise No(403, "Not allowed")
        self.change(who, "bell")
        mine, name, now = self.people.rooms(who), self.people.person(who)["name"], w.now()
        if act == "try" and on is None:
            if bell not in w.bells or w.bells[bell]["room"] not in mine:
                raise No(404, "There is no such bell")
            with self.house.hands():
                w.come(bell, near=True)
            return
        if act == "quiet" and type(on) is bool and bell is None:
            w.quiet = on
            return
        if act not in ("answer", "done") or bell is not None or on is not None:
            raise No(400, "That cannot be done")
        if not now or w.bells[now["bell"]]["room"] not in mine:
            raise No(409, "Nobody is at the door now")
        with self.house.hands():
            if not (w.answer(name) if act == "answer" else w.done(name)):
                raise No(409, "Somebody has answered already")

    def camera(self, who, id, private):
        self.change(who, "cameras")
        w = self.house.watch
        if id not in w.cameras or w.cameras[id]["room"] not in self.people.rooms(who):
            raise No(404, "There is no such camera")
        if type(private) is not bool:
            raise No(400, "Choose on or private")
        if self.real:
            return w.privacy(id, private, self.people.rooms(who))
        w.private[id] = private
        self.event(w.cameras[id]["room"], f"Camera {w.cameras[id]['name'].lower()} {'set to private' if private else 'turned on'}", "cameras")

    def media(self, who, act, id, **data):
        self.change(who, "media")
        m, mine = self.house.media, set(self.people.rooms(who))
        ids = [i for i, p in m.players.items() if p["room"] in mine]
        if id not in ids:
            raise No(404, "There is no such player")
        if self.real:
            return m.do(act, id, ids, data)
        with self.house.hands():
            try:
                m.do(act, id, ids, **data)
            except NoMusic as e:
                raise No(400, str(e)) from None

    def moods(self, who):
        """Light and sound together. Only for somebody who has all the rooms it touches."""
        mine = set(self.people.rooms(who))
        if self.real:
            return self.house.media.moods(mine, self.people.may(who, "heating"))
        return [m for m in self.home.data.get("moods", []) if m["room"] in mine and self.house.media.players[m["player"]]["room"] in mine]

    def mood_state(self, m):
        media = self.house.media
        sound = media.tv[m["player"]]["on"] if "source" in m else media.queue(m["player"])["playing"] and media.queue(m["player"])["name"] == m["play"]
        return dict(id=m["id"], name=m["name"], note=m["note"], room=m["room"], on=bool(sound and self.shows.get(m["room"], {}).get("id") == m["show"]))

    def mood(self, who, id, on):
        self.change(who, "media")
        m = next((m for m in self.moods(who) if m["id"] == id), None)
        if not m:
            raise No(404, "There is no such mood")
        if type(on) is not bool:
            raise No(400, "Choose on or off")
        if self.real:
            if not on:
                raise No(400, "A mood can only be applied")
            for lamp in m.get("lights", []):
                self.light(who, **lamp)
            for heater in m.get("heating", []):
                self.heat(who, **heater)
            return
        self.show(who, m["room"], m["show"] if on else None)
        media = self.house.media
        with self.house.hands():
            if "source" in m:
                media.do("source", m["player"], [], source=m["source"]) if on else media.do("tv", m["player"], [], on=False)
            elif on:
                media.start(m["player"], m["play"])
            else:
                media.queue(m["player"])["playing"] = False

    def machine(self, who, name, act, **data):
        """The pool, the mower, the vacuum cleaner and the air."""
        self.change(who, "machines")
        if self.real:
            return self.house.machines.change(set(self.people.rooms(who)), name, act, data)
        p, mine = self.house.plant, set(self.people.rooms(who))
        device = {"pool": p.pool, "mower": p.mower and self.home.data["mower"], "vacuum": p.vacuum and self.home.data["vacuum"], "air": p.vent}.get(name) if isinstance(name, str) else None
        if not device or device["room"] not in mine:
            raise No(404, "There is no such machine")
        if name == "mower" and not {r["id"] for r in self.home.rooms.values() if r["kind"] == "lawn"} <= mine:
            raise No(404, "There is no such machine")
        work = getattr(self, f"{name}_{act}", None) if isinstance(act, str) and act in {"pool": ("heat", "want", "hours", "cover"), "mower": ("start", "pause", "dock", "plan"), "vacuum": ("start", "pause", "dock", "empty"), "air": ("level", "filter")}[name] else None
        if not work:
            raise No(400, "That cannot be done")
        with self.house.hands():
            try:
                work(p, who=who, **data)
            except Cannot as e:
                raise No(409, str(e)) from None

    def pool_heat(self, p, who, value):
        if value not in ("off", "sun", "on"):
            raise No(400, "Choose off, sun or on")
        p.heat = value

    def pool_want(self, p, who, value):
        if type(value) not in (int, float) or not 20 <= value <= 32 or value * 2 % 1:
            raise No(400, "Choose from 20 to 32 degrees")
        p.want = value

    def pool_hours(self, p, who, value):
        if not isinstance(value, list) or len(value) != 2 or not all(type(v) is int for v in value) or not 0 <= value[0] < value[1] <= 24 or value[1] - value[0] < 2:
            raise No(400, "The filter pump needs at least two hours")
        p.pump_hours = value

    def pool_cover(self, p, who, open):
        if type(open) is not bool:
            raise No(400, "Choose open or closed")
        p.cover_to(open, self.house.last)

    def mower_start(self, p, who):
        m = p.mower
        if m.state in ("working", "waiting"):
            raise Cannot("It is mowing already")
        if (why := p.hold(self.house.last)):
            raise Cannot(why[0])
        if m.battery < 20:
            raise Cannot("The battery is too low. It is charging")
        p.start_mower()

    def mower_pause(self, p, who):
        self.pause(p.mower)

    def mower_dock(self, p, who):
        p.mower.return_()
        p.mower.why = None
        p.mower.work = []

    def mower_plan(self, p, who, days=None, at=None):
        if days is None and at is None or days is not None and (not isinstance(days, list) or not all(type(d) is int and 0 <= d < len(DAYS) for d in days) or len(set(days)) != len(days)) or at is not None and (not isinstance(at, str) or not TIME.fullmatch(at) or not "08:00" <= at <= "18:00"):
            raise No(400, "Choose days, and a time between 08:00 and 18:00")
        p.days, p.at = sorted(days) if days is not None else p.days, at or p.at

    @staticmethod
    def pause(robot):
        if robot.state not in ("working", "waiting"):
            raise Cannot("It is not working now")
        robot.state, robot.why = "paused", None

    def vacuum_start(self, p, who, rooms=None):
        v, mine = p.vacuum, set(self.people.rooms(who))
        if p.quiet(self.house.last):
            raise Cannot("It is quiet time until 08:00")
        if rooms is None and v.state == "paused":
            v.go()
            return
        rooms = [i for i in p.floor if i in mine] if rooms is None else rooms
        if not isinstance(rooms, list) or not rooms or not all(isinstance(i, str) and i in p.floor and i in mine for i in rooms):
            raise No(400, "Choose rooms on this floor")
        p.clean(rooms)

    def vacuum_pause(self, p, who):
        self.pause(p.vacuum)

    def vacuum_dock(self, p, who):
        p.vacuum.return_()
        p.vacuum.why, p.vacuum.work, p.todo, p.room = None, [], [], None

    def vacuum_empty(self, p, who):
        if p.vacuum.state not in ("docked", "charging"):
            raise Cannot("Wait until it is back in its dock")
        p.bin, p.vacuum.why = 0.0, None

    def air_level(self, p, who, value):
        if value != "auto" and value not in LEVELS:
            raise No(400, "Choose by itself, low, normal or high")
        p.level = value

    def air_filter(self, p, who):
        p.filter = 100
        self.event(p.vent["room"], "New filter in the ventilation", "machines")

    def blind(self, who, id, shut):
        self.change(who)
        p = self.house.plant
        if id not in p.blinds or p.blinds[id]["room"] not in self.people.rooms(who):
            raise No(404, "There is no such blind")
        if type(shut) is not int or not 0 <= shut <= 100:
            raise No(400, "Choose from 0 (up) to 100 (down)")
        if self.real:
            if any(d and d["entity"] == p.blinds[id]["blind"] for d in self.house.watch.covers.values()):
                raise No(403, "Use the cover controls for this")
            return self.house.call("blind", p.blinds[id]["blind"], value=shut)
        with self.house.hands():
            p.to[id] = shut

    def warning(self, who, act, id):
        """Try a warning, or say that you have seen it. It also ends by itself."""
        if not self.real:  # to have seen a warning changes nothing at home
            self.change(who)
        p = self.house.plant
        s = p.safety.get(id)
        if not s or s["room"] not in self.people.rooms(who):
            raise No(404, "There is no such sensor")
        if self.real:  # a warning of a real home is never made up
            if act != "seen":
                raise No(400, "That cannot be done")
            if not self.house.seen(id, who):
                raise No(409, "It is not warning now")
            return
        with self.house.hands():
            if act == "try":
                p.warn[id] = self.house.last + 90
                p.seen.discard(id)
                p.say(s, "water on the floor" if s["kind"] == "water" else "smoke", "safety")
            elif act == "seen" and id in p.warn:
                p.seen.add(id)
            else:
                raise No(400, "That cannot be done")

    def library(self, who):
        if not self.people.may(who, "media"):
            raise No(403, "Not allowed")
        return {} if self.real else LIBRARY

    def roof(self, who, **choice):
        self.change(who)
        if not self.home.roof or self.home.roof["room"] not in self.people.rooms(who):
            raise No(404, "There is no sun roof")
        if len(choice) != 1 or type(value := next(iter(choice.values()))) is not bool or not choice.keys() <= {"open", "auto"}:
            raise No(400, "Choose out, in or by itself")
        if choice.get("open") and self.house.windy(self.clock()):
            raise No(409, "There is too much wind for the sun roof")
        self.house.call("roof", self.home.roof["entity"], **({"auto": value} if "auto" in choice else {"open": value}))

    def car(self, who, **choice):
        self.change(who, "car")
        if not self.home.car or self.real and self.home.car["room"] not in self.people.rooms(who):
            raise No(404, "There is no car")
        if len(choice) != 1:
            raise No(400, "Choose a mode or a limit")
        key, value = next(iter(choice.items()))
        if self.real:
            return self.house.power.change(key, value)
        mode = key == "mode" and value in ("off", "sun", "ready", "now") or key == "ready" and isinstance(value, str) and TIME.fullmatch(value)
        limit = key == "limit" and type(value) is int and value in range(50, 101, 5)
        if not mode and not limit:
            raise No(400, "Choose a charging mode, a time, or a limit from 50 to 100 in steps of 5")
        self.house.call("car", self.home.car[key], value=value)

    def water(self, who, id, on):
        self.change(who, "garden")
        zone = self.home.zones.get(id)
        if not zone or zone["room"] not in self.people.rooms(who):
            raise No(404, "There is no such zone")
        if type(on) is not bool:
            raise No(400, "Choose on or off")
        if self.real:
            return self.house.water.change(id, on)
        if on and (reason := self.wait(self.clock())):
            raise No(409, reason)
        self.house.call("water", id, on=on)

    def add_row(self, key, text, day=None, detail=None):
        self.serial += 1
        row = dict(id=str(self.serial), text=text)
        if key == "dates":
            row.update(day=day, time=detail)
        else:
            row.update(done=False)
            if key == "tasks":
                row.update(day=day, who=detail)
        self.rows[key].append(row)

    def board(self, actor, list, act, **data):
        self.change(actor, "board")
        if self.real and list == "person" and act == "share" and data.keys() == {"on"}:
            return self.house.board.share(actor, **data)
        if "board" not in self.home.data or list not in self.rows:
            raise No(404, "There is no such list")
        rows = self.rows[list]
        if act == "add":
            allowed = {"tasks": {"text", "who", "day"}, "dates": {"text", "day", "time"}, "shopping": {"text"}}
            text, day = data.get("text"), data.get("day")
            if data.keys() - allowed[list] or not isinstance(text, str) or not text.strip() or len(text) > 80:
                raise No(400, "Check the fields and write 1 to 80 characters")
            if len(rows) >= 100:
                raise No(400, "The list is full")
            if day is not None or list == "dates":
                try:
                    if date.fromisoformat(day).isoformat() != day:
                        raise ValueError
                except (ValueError, TypeError):
                    raise No(400, "Write a date as YYYY-MM-DD") from None
            person, at = data.get("who"), data.get("time")
            if not self.real and person is not None and not any(p["name"] == person for p in self.people.all.values()):
                raise No(400, "Choose a person from this home")
            if at is not None and (not isinstance(at, str) or not TIME.fullmatch(at)):
                raise No(400, "Write a time as HH:MM")
            if self.real:
                return self.house.board.change(actor, list, act, data)
            self.add_row(list, text.strip(), day, person if list == "tasks" else at)
            return
        tick = act == "tick" and list != "dates" and data.keys() == {"id", "done"} and type(data["done"]) is bool
        if not tick and not (act == "remove" and data.keys() == {"id"}):
            raise No(400, "That cannot be done")
        if self.real:
            return self.house.board.change(actor, list, act, data)
        row = next((r for r in rows if r["id"] == data["id"]), None)
        if row is None:
            raise No(404, "That row is not here")
        if tick:
            row["done"] = data["done"]
        else:
            rows.remove(row)

    def heat(self, who, room, target):
        self.change(who, "heating")
        r = self.home.rooms.get(room)
        if not r or room not in self.people.rooms(who) or not r.get("heating"):
            raise No(404, "There is no such heating")
        v = number(target, limits(r["heating"])[0], r["heating"].get("max", 25))
        if v is None or isinstance(target, bool) or v * 2 % 1:
            raise No(400, "That temperature is not allowed here")
        self.house.call("temperature", r["heating"]["entity"], value=v)
        self.heating.manual(room, v)

    def lock(self, who, id, locked):
        self.change(who, "locks")
        if id not in self.home.locks or self.home.locks[id]["room"] not in self.people.rooms(who) or not isinstance(locked, bool):
            raise No(404, "There is no such lock")
        self.house.call("locked" if locked else "unlocked", self.home.locks[id]["entity"])

    def alarm(self, who, mode):
        self.change(who, "alarm")
        if not self.home.alarm or mode not in ("disarmed", "armed_home", "armed_away"):
            raise No(400, "That cannot be done")
        self.house.call(mode, self.home.alarm["entity"])

    def person(self, who, act, id=None, name=None, rooms=None, rights=None, user=None, password=None, may=None):
        self.owner(who)
        P = self.people
        if act == "add": return {"id": P.add(name)}
        if act == "access": P.access(id, rooms, rights)
        elif act == "password": P.password(id, user, password)
        elif act == "key": return {"key": P.new_key(id)}
        elif act == "ai":
            if not isinstance(may, list) or not all(m in ("change", "doors", "pictures") for m in may): raise No(400, "That cannot be done")
            return {"key": P.ai_key(id, **{m: True for m in may})}
        elif act == "ai_off": P.ai_off(id)
        elif act == "remove": P.remove(id)
        else: raise No(400, "That cannot be done")

    def do(self, who, body):
        if not isinstance(body, dict) or not isinstance(body.get("do"), str):
            raise No(400, "That cannot be done")
        body = dict(body)
        kind = body.pop("do")
        act = {"heatplan": self.heating.edit, "automation": self.automation,
               "show": self.show, "color": self.color, "garage": self.garage, "roof": self.roof, "car": self.car, "water": self.water, "board": self.board,
               "gate": self.gate, "bell": self.bell, "camera": self.camera, "media": self.media, "mood": self.mood, "machine": self.machine, "blind": self.blind, "warning": self.warning,
               "light": self.light, "all_off": self.all_off, "heat": self.heat, "lock": self.lock, "alarm": self.alarm, "person": self.person}.get(kind)
        if not act:
            raise No(400, "That cannot be done")
        jobs = []
        with self.mu:
            if self.real:
                self.house.collect()
            try:
                if self.real and kind in ("gate", "garage", "roof"):
                    self.change(who, None if kind == "roof" else "locks")
                    extra = self.house.watch.move(kind, self.people.rooms(who), **body)
                elif self.real and kind == "bell":
                    raise No(400, "Doorbell alerts are for viewing only")
                else:
                    extra = act(who, **body)
            except TypeError:
                raise No(400, "That cannot be done") from None
            finally:
                if self.real:
                    jobs = self.house.collected()
        try:
            if jobs and kind == "board":
                self.house.board.send(jobs, *extra)
                extra = None
            elif jobs:
                self.house.send(jobs)  # a slow lamp keeps nobody else waiting
        finally:
            self.look()
        return {"ok": True, **(extra or {})}


def bare(host):
    """The name without the port, in small letters."""
    return re.sub(r":[0-9]+$", "", host).lower()


def handler(app, hosts, demo_people=(), secure=()):
    if app.real:
        from .real_live import Live
        live = Live(app.house.watch)

    cookies = "ourhome" if app.real else "ourhomedemo"
    # The public demo gives its people fresh account numbers on every restart.
    seats = {who: n for n, (who, _, _) in enumerate(demo_people)}
    robot = Mcp(app)

    class Page(BaseHTTPRequestHandler):
        server_version, sys_version, protocol_version = "OurHome", "", "HTTP/1.1"
        timeout = 15  # an idle line is closed, so that nobody can fill the program with them

        def log_message(self, *a): pass

        def send(self, code, data, kind="application/json; charset=utf-8", cookie=None, sign=None, bearer=False):
            body = data if isinstance(data, bytes) else json.dumps(data).encode()
            self.send_response(code)
            for k, v in {"Content-Type": kind, "Content-Length": str(len(body)), "Cache-Control": "no-cache" if sign else "no-store", **({"ETag": sign} if sign else {}), "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
                         "Content-Security-Policy": "default-src 'self'; media-src 'self' blob:; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"}.items():
                self.send_header(k, v)
            if self.unread:  # what is left on this line must never be taken for a new question
                self.close_connection = True
                self.send_header("Connection", "close")
            if bearer:
                self.send_header("WWW-Authenticate", "Bearer")
            if cookie is not None:
                self.send_header("Set-Cookie", f"{cookies}={cookie}; Path=/; HttpOnly; SameSite=Strict{'; Secure' if bare(self.headers.get('Host', '')) in secure else ''}; Max-Age={30 * DAY if cookie else 0}")
            self.end_headers()
            self.wfile.write(body)

        def token(self):
            m = re.search(rf"(?:^|;)\s*{cookies}=([A-Za-z0-9_-]{{1,100}})\s*(?:;|$)", self.headers.get("Cookie", ""))  # other programs on this address may have odd ones
            return m[1] if m else ""

        def answer(self, work):
            long = self.headers.get_all("Content-Length") or []
            self.unread = "Transfer-Encoding" in self.headers or long not in ([], ["0"])
            try:
                if "Transfer-Encoding" in self.headers or len(long) > 1 or long and not re.fullmatch("[0-9]{1,12}", long[0]):
                    raise No(400, "That cannot be read")
                host = self.headers.get("Host", "")
                if host.lower() not in hosts and bare(host) not in secure:
                    raise No(403, "Wrong address")
                work()
            except No as e:
                self.send(e.code, {"error": e.text})
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception:
                traceback.print_exc()
                self.send(500, {"error": "Something went wrong"})

        def mcp(self):
            """An AI with a key of its own. No cookie is read here, and no web page may ask."""
            if self.headers.get("Origin"):
                raise No(403, "Not for web pages")
            key = app.people.ai(re.sub(r"^Bearer +", "", self.headers.get("Authorization", ""), flags=re.I).strip())
            if not key:
                self.close_connection = True
                return self.send(401, {"error": "This AI key is not known. The owner makes one under People"}, bearer=True)
            if self.command != "POST":
                return self.send(405, {"error": "Only POST"})
            n = int(self.headers.get("Content-Length") or 0)
            if n > 60000:
                raise No(413, "Too much")
            if (self.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":
                raise No(415, "Send application/json")
            raw = self.rfile.read(n)
            self.unread = False
            try:
                m = json.loads(raw)
            except (ValueError, RecursionError):
                return self.send(400, {"jsonrpc": "2.0", "error": {"code": -32700, "message": "That cannot be read"}})
            code, out = robot.answer(key, m, self.headers)
            self.send(code, b"" if out is None else out)

        def do_DELETE(self): self.answer(self.mcp if self.path == "/mcp" else self.nothing)

        def nothing(self): raise No(404, "There is nothing here")

        def do_GET(self): self.answer(self.mcp if self.path == "/mcp" else self.get)
        def do_POST(self): self.answer(self.mcp if self.path == "/mcp" else self.post)

        def get(self):
            path = self.path.split("?")[0]
            if path in FILES:
                file, sign = FILES[path], mark(FILES[path])
                if self.headers.get("If-None-Match") == sign:
                    return self.send(304, b"", KINDS[file.suffix], sign=sign)
                return self.send(200, file.read_bytes(), KINDS[file.suffix], sign=sign)
            if path == "/api/start":
                return self.send(200, {"home": app.home.name, "demo": [{"id": i, "name": n, "note": t} for i, n, t in demo_people]})
            who = app.people.who(self.token())
            if not who:
                raise No(401, "Sign in first")
            if app.real and path.startswith(("/api/camera/", "/api/video/")):
                def allowed(c, bell):
                    with app.mu:
                        if app.people.who(self.token()) != who or not app.people.may(who, "cameras"):
                            return False
                        mine = app.people.rooms(who)
                        return (c["room"] in mine and (not bell or app.people.may(who, "bell"))
                                and app.house.watch.shared(c, mine))
                if path.startswith("/api/video/"):
                    kind, raw = live.get(self.path[len("/api/video/"):], who, allowed)
                    return self.send(200, raw, kind)
                kind, raw = app.house.watch.picture(path[len("/api/camera/"):], allowed)
                return self.send(200, raw, kind)
            work = {"/api/state": app.state, "/api/curves": app.curves, "/api/activity": app.activity, "/api/people": app.list_people, "/api/library": app.library}.get(path)
            if not work:
                raise No(404, "There is nothing here")
            data = work(who)
            if path == "/api/state":
                data["me"]["seat"] = seats.get(who, who)
            self.send(200, data)

        def post(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n > 20000:
                raise No(413, "Too much")
            raw = self.rfile.read(n)
            self.unread = False
            # Another web page can neither send this header nor this kind of content without being asked first.
            if self.headers.get("X-Our-Home") != "1" or (self.headers.get("Content-Type") or "").split(";")[0] != "application/json":
                raise No(403, "Wrong kind of question")
            try:
                body = json.loads(raw or b"{}")
                assert isinstance(body, dict)
            except (ValueError, AssertionError):
                raise No(400, "That cannot be read") from None
            path = self.path
            if path == "/api/sign-in":
                if "demo" in body:
                    if body["demo"] not in [i for i, *_ in demo_people]:
                        raise No(404, "That person is not here")
                    token = app.people.open(body["demo"])
                elif "key" in body:
                    token = app.people.sign_in(key=body["key"])
                else:
                    token = app.people.sign_in(body.get("user"), body.get("password"))
                return self.send(200, {"ok": True}, cookie=token)
            if path == "/api/sign-out":
                app.people.sign_out(self.token())
                return self.send(200, {"ok": True}, cookie="")
            who = app.people.who(self.token())
            if not who:
                raise No(401, "Sign in first")
            if path != "/api/do":
                raise No(404, "There is nothing here")
            self.send(200, app.do(who, body))
    return Page


class Server(ThreadingHTTPServer):
    """At most MOST lines at a time. The rest are turned away, and the home is still looked after."""
    MOST = 100
    daemon_threads = True

    def __init__(self, *a):
        self.places = threading.BoundedSemaphore(self.MOST)
        super().__init__(*a)

    def process_request(self, request, address):
        if not self.places.acquire(blocking=False):
            return self.shutdown_request(request)
        try:
            super().process_request(request, address)
        except BaseException:
            self.places.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.places.release()

    def handle_error(self, request, address):
        if not isinstance(sys.exception(), OSError):  # a phone that went away is no fault
            super().handle_error(request, address)


def serve(app, port, demo_people=(), names=()):
    """Only this computer can reach it. names: what it is called behind a program of your own that adds https."""
    hosts, names = {f"127.0.0.1:{port}", f"localhost:{port}"}, {bare(n.strip()) for n in names}
    server = Server(("127.0.0.1", port), handler(app, hosts, demo_people, names))
    if app.real: app.house.shows.shutdown_hook()

    def watch():
        while True:
            time.sleep(5)
            try:
                app.look()
                if not app.real: app.heating.demo()
            except Exception:
                traceback.print_exc()
    threading.Thread(target=watch, daemon=True).start()
    return server
