"""Still pictures, doorbells and covers of a real home."""
import threading
import time
from collections import deque
from datetime import datetime

from .link import NoContact
from .people import No
from .real_part import Part

POSITIONS = ("open", "closed", "opening", "closing")


def state(rows, entity):
    return rows.get(entity, {}).get("state")


def bell_time(value):
    if isinstance(value, str) and 16 <= len(value) <= 48 and value[10] in "T ":
        try:
            return datetime.fromisoformat(value).timestamp()
        except (ValueError, OSError, OverflowError):
            pass


def wind(rows, weather):
    from .real import WIND
    row = rows.get(weather, {})
    a = row.get("attributes", {})
    speed, unit = a.get("wind_speed"), a.get("wind_speed_unit")
    if not isinstance(row.get("state"), str) or row["state"] in ("", "unknown", "unavailable"):
        return None
    if not isinstance(unit, str) or unit not in WIND or type(speed) not in (float, int, str):
        return None
    if isinstance(speed, str) and len(speed) > 32:
        return None
    try:
        v = float(speed) * WIND[unit]
        return v if 0 <= v <= 150 else None
    except (ValueError, OverflowError):
        return None


class Watch(Part):
    parts = {"cameras", "doorbells", "gate", "garage_door", "sun_roof"}

    def __init__(self, real):
        super().__init__(real)
        self.cameras = {c["id"]: c for c in self.data.get("cameras", [])}
        self.bells = {b["id"]: b for b in self.data.get("doorbells", [])}
        self.covers = dict(gate=self.home.gate, garage=self.home.door, roof=self.home.roof)
        self.rings, self.serial, self.last_gap = deque(maxlen=30), 0, 0
        self.eyes = {**self.cameras, **self.bells}
        self.picture_locks = {c["camera"]: threading.Lock() for c in self.eyes.values()}
        self.hidden = set()  # stop pictures as soon as privacy is requested
        self.cache, self.version = {}, dict.fromkeys(self.picture_locks, 0)

    def names(self):
        out = {}
        for c in self.eyes.values():
            for k in ("camera", "private", "bell"):
                if k in c:
                    out[c[k]] = f"{c['name']}, {k}"
        for d in self.covers.values():
            if d:
                for k in ("entity", "auto", "safety"):
                    if k in d:
                        out[d[k]] = f"{d['name']}, {k}"
        return out

    def rows(self):
        return {} if self.real.say is not None else self.real.states()

    def poll(self, t, now, was):
        for e in list(self.hidden):
            if state(now, e) == "on":
                self.hidden.remove(e)  # the switch has taken over
        for e in self.picture_locks:
            if self.works(e, now) != "on":
                self.forget(e)
        if self.real.say is not None or not self.real.fresh():
            self.last_gap = self.serial
            return  # first look, or the first after a gap
        for i, b in self.bells.items():
            e = b["bell"]
            old, new = state(was, e), state(now, e)
            if e.startswith("event."):
                before, after = bell_time(old), bell_time(new)
                if before is None or after is None or after <= before:
                    continue
            elif old != "off" or new != "on":
                continue
            self.serial += 1
            self.rings.append(dict(id=str(self.serial), bell=i, t=int(t), look=None, by=None))

    def works(self, e, rows):
        # A bell may share a camera. All its privacy rules still apply.
        for c in self.eyes.values():
            if c["camera"] != e:
                continue
            if "private" in c:
                v = state(rows, c["private"])
                if c["private"] in self.hidden and v == "off":
                    return "private"
                if v != "off":
                    return "private" if v == "on" else None
            if c.get("only_away"):
                mode = state(rows, (self.home.alarm or {}).get("entity"))
                if mode != "armed_away":
                    return "home" if mode in ("disarmed", "armed_home", "armed_night") else None
        return "on" if state(rows, e) in ("idle", "streaming", "recording", "on") else None

    def forget(self, e):
        self.cache.pop(e, None)
        self.version[e] += 1

    def shared(self, c, mine):
        return all(other["room"] in mine for other in self.cameras.values() if other["camera"] == c["camera"])

    def picture(self, i, allowed):
        def check():
            c = self.eyes.get(i)
            if not c or not allowed(c, i in self.bells):
                raise No(404, "There is no such camera")
            return c["camera"]

        e = check()
        with self.picture_locks[e]:  # other cameras need not wait
            check()
            with self.real.lock:
                if self.works(e, self.rows()) != "on":
                    raise No(403, "No picture is available")
                version = self.version[e]
                if e in self.cache and time.monotonic() < self.cache[e][0]:
                    return self.cache[e][1]
            try:
                picture = self.real.link.picture(e)
            except NoContact:
                raise No(502, "The camera gave no picture") from None
            check()
            with self.real.lock:
                if self.version[e] != version or self.works(e, self.rows()) != "on":
                    raise No(403, "No picture is available")
                self.cache[e] = time.monotonic() + 2, picture
                timer = threading.Timer(2, self.expire, (e, version))
                timer.daemon = True
                timer.start()
            return picture

    def expire(self, e, version):
        with self.real.lock:
            if self.version[e] == version and e in self.cache and time.monotonic() >= self.cache[e][0]:
                self.cache.pop(e)

    def privacy(self, i, private, mine):
        c = self.cameras[i]
        if not self.shared(c, mine):
            raise No(404, "There is no such camera")
        if "private" not in c:
            raise No(400, "This camera has no privacy switch")
        with self.real.lock:
            if state(self.rows(), c["private"]) not in ("on", "off"):
                raise No(409, "No contact with the privacy switch")
            self.real.act(c["private"], "turn_on" if private else "turn_off")
            self.forget(c["camera"])
            if private:
                self.hidden.add(c["private"])
            else:
                self.hidden.discard(c["private"])

    def weather(self, t):
        # The weather page must not assume metres per second for an unknown unit.
        try:
            sky = self.real.weather(t)
        except (TypeError, ValueError, OverflowError):
            return None
        if sky:
            speed = wind(self.rows(), self.data["weather"]["entity"])
            sky["wind"] = None if speed is None else round(speed, 1)
        return sky

    def cover(self, key, rows):
        d = self.covers[key]
        v = state(rows, d["entity"])
        out = dict(name=d["name"], room=d["room"], state=v if v in POSITIONS else None)
        if key == "gate":
            beam = state(rows, d.get("safety"))
            out["blocked"] = beam == "on" if beam in ("on", "off") else None
            out["unsure"] = "safety" in d and out["blocked"] is None
        if key == "roof":
            auto = state(rows, d.get("auto"))
            speed = wind(rows, self.data.get("weather", {}).get("entity"))
            limit = d.get("wind_limit", 8)
            wait = None
            if type(limit) not in (int, float) or not 0 < limit <= 150:
                wait = "Check the wind limit"
            elif speed is None and "wind_limit" in d:
                wait = "No wind reading"
            elif speed is not None and speed >= limit:
                wait = "Too much wind"
            out.update(wait=wait, auto=auto == "on" if auto in ("on", "off") else None,
                       wind=None if speed is None else round(speed, 1))
        return out

    def move(self, key, mine, open=None, stop=False, confirm=False):
        d = self.covers[key]
        if not d or d["room"] not in mine:
            raise No(404, "There is no such cover")
        if type(stop) is not bool or stop and open is not None or not stop and type(open) is not bool:
            raise No(400, "Choose open, close or stop")
        with self.real.lock:
            rows = self.rows()
            q = self.cover(key, rows)
            if not q["state"]:
                raise No(409, "No contact with the cover")
            if open and confirm is not True:
                raise No(409, "Please confirm before opening")
            if open and q.get("wait"):
                raise No(409, q["wait"])
            if open is False and q.get("blocked"):
                raise No(409, "Something is in the way of the gate")
            if open is False and q.get("unsure") and confirm is not True:
                raise No(409, "The safety sensor of the gate does not answer. Close it only if you can see that nobody is in the way")
            if key == "roof" and (rows[d["entity"]]["attributes"].get("device_class") in ("door", "garage", "gate")
                                  or any(other and other["entity"] == d["entity"] for other in (self.home.door, self.home.gate))):
                raise No(403, "This is a door or gate")
            self.real.act(d["entity"], "stop_cover" if stop else "open_cover" if open else "close_cover")

    def view(self, mine, may):
        with self.real.lock:
            rows, rings, gap = self.rows(), list(reversed(self.rings)), self.last_gap
        out = {}

        def eye(c):
            return {k: c[k] for k in ("id", "name", "room", "at", "height", "turn", "tilt", "fov")}
        if may("cameras"):
            cams = [dict(eye(c), state=self.works(c["camera"], rows), moved=None, can_hide="private" in c, only_away=bool(c.get("only_away")))
                    for c in self.cameras.values() if c["room"] in mine and self.shared(c, mine)]
            if cams:
                out["cameras"] = cams
        if may("bell"):
            bells = {i: b for i, b in self.bells.items() if b["room"] in mine}
            if bells:
                out["bells"] = []
                for b in bells.values():
                    v = state(rows, b["bell"])
                    known = bell_time(v) is not None if b["bell"].startswith("event.") else v in ("on", "off")
                    out["bells"].append(dict(eye(b), contact=known, state=self.works(b["camera"], rows) if may("cameras") and self.shared(b, mine) else None))
                out["rings"] = []
                for r in rings:
                    if r["bell"] in bells:
                        active = rows and int(r["id"]) > gap and 0 <= self.real.clock() - r["t"] < 45
                        row = dict(r, state="ringing" if active else "rang")
                        out["rings"].append(row)
                        if active:
                            out.setdefault("ringing", row)
        for key, d in self.covers.items():
            if d and d["room"] in mine and (key == "roof" or may("locks")):
                out[{"gate": "gate", "garage": "garage_door", "roof": "sun_roof"}[key]] = self.cover(key, rows)
        return out
