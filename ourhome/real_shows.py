"""One queue for the whole home, including putting lamps back."""
import atexit
import json
import math
import os
import signal
import tempfile
import threading
import time

from .people import No
from .real_part import Part

FADE = 3
COLOURS = ("rgb", "rgbw", "rgbww", "hs", "xy")
PALETTES = {
    "candle": ("ff540f", "ffa840"), "fire": ("ff1914", "ffa840"),
    "sunset": ("ffa840", "ff540f", "ff4757", "8029bf"),
    "ocean": ("122499", "80d1ff"), "polar": ("6b33ff", "0d6bd9", "80d1ff", "ff339e"),
    "stars": ("122499", "ffedd1"), "cinema": ("122499", "8029bf"),
    "party": ("ff339e", "ffa840", "0d6bd9", "6b33ff", "ff540f")}


def scene(show, i, t):
    def wave(period, phase): return .5 + .5 * math.sin(math.tau * t / period + phase)
    w, v = wave(11, i * 1.3), wave(17, i)
    star = max(0, w - .72) / .28
    k, strength = {
        "candle": (.45 + .3 * w, .42 + .4 * v), "fire": (.15 + .75 * v, .35 + .65 * w),
        "sunset": (4 * (t / 70 + i * .09), .75), "ocean": (.1 + .62 * w * v, .55 + .35 * w),
        "polar": (4 * (t / 32 + i * .17), .4 + .6 * wave(13, i * 2)),
        "stars": (star, .3 + .7 * star), "cinema": (wave(18, i), .28),
        "party": (t / 5 + i * 1.55, .45 + .55 * v)}[show]
    palette = PALETTES[show]
    a, b = [bytes.fromhex(palette[j % len(palette)]) for j in (int(k), int(k) + 1)]
    return dict(brightness=round(255 * strength), rgb_color=[round(x + (y - x) * (k % 1)) for x, y in zip(a, b)])


def colour(a):
    modes = a.get("supported_color_modes")
    if isinstance(modes, list): return any(m in COLOURS for m in modes[:16])
    return a.get("color_mode") in COLOURS or rgb(a) is not None


def rgb(a):
    v = a.get("rgb_color")
    if isinstance(v, list) and len(v) == 3 and all(type(x) is int and 0 <= x <= 255 for x in v): return v


def original(s):
    if s.get("state") == "off": return {}
    a = s.get("attributes", {})
    b, mode = a.get("brightness"), a.get("color_mode")
    if s.get("state") != "on" or type(b) is not int or not 1 <= b <= 255: return None
    if a.get("effect") not in (None, "off", "none"): return None
    if mode == "color_temp":
        k = a.get("color_temp_kelvin")
        if type(k) is int and 1000 <= k <= 40000: return dict(brightness=b, color_temp_kelvin=k)
        return None
    if mode in COLOURS:
        v = a.get(mode + "_color")
        limits = {"hs": (360, 100), "xy": (1, 1)}.get(mode, (255,) * len(mode))
        if isinstance(v, list) and len(v) == len(limits) and all(type(x) in (float, int) and 0 <= x <= hi for x, hi in zip(v, limits)):
            return {"brightness": b, mode + "_color": v}
    if rgb(a): return dict(brightness=b, rgb_color=rgb(a))


def valid_target(target):
    return isinstance(target, dict) and rgb(target) and type(target.get("brightness")) is int and 1 <= target["brightness"] <= 255


def matches(s, target):
    if not target or s.get("state") != "on": return False
    a = s.get("attributes", {})
    b, c = a.get("brightness"), rgb(a)
    # Bridges round brightness and convert colours to the lamp's gamut.
    return (type(b) is int and abs(b - target["brightness"]) <= 2 and c is not None
            and max(abs(x - y) for x, y in zip(c, target["rgb_color"])) <= 12
            and a.get("color_mode") != "color_temp" and a.get("effect") in (None, "off", "none"))


class Shows(Part):
    def __init__(self, real):
        super().__init__(real)
        self.rooms = {l["entity"]: l["room"] for l in self.home.lights.values()
                      if l.get("color") and l["entity"].startswith("light.")}
        self.on, self.saved, self.notes, self.due = {}, {}, {}, {}
        self.wake = threading.Condition(real.lock)
        self.serial = {e: threading.Lock() for e in self.rooms}
        self.thread, self.closing, self.blocked = None, False, False
        self.next = 0

    def attach(self, people):
        self.people, self.file = people, people.path.with_name("shows.json")
        if not self.home.allow["change"] or not self.file.exists(): return
        try:
            rows = json.loads(self.file.read_text())
            for e, d in rows.items():
                if e not in self.rooms or d["room"] != self.rooms[e]: continue
                old, target = d["old"], d["target"]
                mode = next((m for m in (*COLOURS, "color_temp") if m + ("_kelvin" if m == "color_temp" else "_color") in old), None)
                if not isinstance(old, dict) or old != {} and original(dict(state="on", attributes={**old, "color_mode": mode})) != old: raise ValueError
                previous = d.get("previous")
                if not valid_target(target) or previous is not None and not valid_target(previous): raise ValueError
                self.saved[e] = dict(room=d["room"], old=old, target=target, previous=previous)
                self.due[e] = time.monotonic() + FADE
        except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
            self.saved.clear()
            self.blocked = True
            return
        with self.wake: self.start()

    def shutdown_hook(self):
        atexit.register(self.close)
        if threading.current_thread() is threading.main_thread() and signal.getsignal(signal.SIGTERM) == signal.SIG_DFL:
            def stop(*_): raise SystemExit
            signal.signal(signal.SIGTERM, stop)

    def save(self):
        try:
            if not self.saved:
                self.file.unlink(missing_ok=True)
                return
            with tempfile.NamedTemporaryFile(dir=self.file.parent, delete=False, mode="w") as f:
                try:
                    json.dump({e: {k: d.get(k) for k in ("room", "old", "target", "previous")}
                               for e, d in self.saved.items() if d["target"] is not None}, f)
                    f.flush()
                    os.fsync(f.fileno())
                except Exception:
                    os.unlink(f.name)
                    raise
            os.replace(f.name, self.file)
        except OSError:
            self.blocked = True
            self.on.clear()
            raise No(500, "Could not save the lamp settings. Check the lamps.") from None

    def start(self):
        if self.saved and self.thread is None:
            self.thread = threading.Thread(target=self.run, daemon=True)
            self.thread.start()
        self.wake.notify_all()

    def lost(self):
        with self.wake:
            for room in self.on: self.notes[room] = "Contact lost. The show stopped."
            self.on.clear()
            self.wake.notify_all()

    def poll(self, t, now, was):
        self.wake.notify_all()

    def view(self, mine, shows):
        with self.wake:
            offline = self.real.say or not self.real.fresh()
            if offline: self.lost()
            rooms = {r for e, r in self.rooms.items() if r in mine and colour(self.real.now.get(e, {}).get("attributes", {}))}
            rooms.update(r for r in (*self.on, *self.notes) if r in mine)
            if self.blocked: rooms.update(r for r in self.rooms.values() if r in mine)
            if not rooms: return
            return dict(list=[dict(id=i, name=n) for i, n in shows.items()], rooms=sorted(rooms),
                        on={r: dict(id=q["id"], since=q["since"], until=q["until"]) for r, q in self.on.items() if r in mine},
                        notes={r: "No contact with Home Assistant." if offline else "Check the lamps. Their saved settings could not be read or written." if self.blocked else self.notes.get(r) for r in rooms})

    def change(self, who, room, show, minutes):
        with self.wake:
            if show is None:
                self.on.pop(room, None)
                self.wake.notify_all()
                return
            if not self.home.allow["change"] or room not in self.people.rooms(who): raise No(403, "Not allowed")
            if self.blocked or self.closing: raise No(409, "Shows are unavailable. Check the saved lamp settings.")
            if not isinstance(show, str) or show not in PALETTES or type(minutes) is not int or not 1 <= minutes <= 240:
                raise No(400, "Choose a show and between 1 and 240 minutes")
            if self.real.say or not self.real.fresh(): raise No(409, "No contact with Home Assistant")
            if room not in self.on:
                if any(d["room"] == room for d in self.saved.values()): raise No(409, "Wait for the lamps to be put back")
                for i, (e, r) in enumerate(self.rooms.items()):
                    if r != room: continue
                    s = self.real.now.get(e, {})
                    old = original(s)
                    if colour(s.get("attributes", {})) and old is not None:
                        self.saved[e] = dict(room=r, old=old, i=i, target=None)
                if not any(d["room"] == room for d in self.saved.values()): raise No(400, "No colour lamp is ready here")
            t = self.real.clock()
            self.on[room] = dict(id=show, who=who, since=t, until=t + minutes * 60, end=time.monotonic() + minutes * 60)
            self.notes.pop(room, None)
            self.start()

    def leave(self, e):
        with self.wake:
            d = self.saved.pop(e, None)
            if d:
                if not any(v["room"] == d["room"] for v in self.saved.values()): self.on.pop(d["room"], None)
                self.save()
                self.wake.notify_all()

    def close(self):
        with self.wake:
            self.closing = True
            self.on.clear()
            self.wake.notify_all()
        if self.thread: self.thread.join()

    def run(self):
        while True:
            with self.wake:
                now = time.monotonic()
                if self.blocked or not self.home.allow["change"] or not self.saved:
                    self.thread = None
                    return
                if self.real.say or not self.real.fresh():
                    self.lost()
                    if self.closing: return
                    self.wake.wait(1)
                    continue
                for r, q in list(self.on.items()):
                    p = self.people.all.get(q["who"], {})
                    if now >= q["end"] or self.real.clock() >= q["until"] or not (p.get("owner") or r in p.get("rooms", [])):
                        del self.on[r]
                e = min(self.saved, key=lambda e: self.due.get(e, 0))
                wait = max(self.next, self.due.get(e, 0)) - now
                if wait > 0:
                    self.wake.wait(min(wait, 1))
                    continue
            with self.serial[e]:
                try:
                    self.step(e)
                except No:
                    with self.wake:
                        r = self.rooms[e]
                        self.notes[r] = "A lamp did not answer. Check the lamps."
                        self.on.pop(r, None)
                        if self.closing: return
                        self.due[e] = time.monotonic() + 15
                finally:
                    self.next = time.monotonic() + .26

    def step(self, e):
        with self.wake:
            d = self.saved.get(e)
            if not d or self.real.say or not self.real.fresh() or not self.home.allow["change"]: return
            r, s = d["room"], self.real.now.get(e, {})
            q = self.on.get(r)
            if d["target"] is None and not q: return self.leave(e)
            if s.get("state") not in ("on", "off"):
                raise No(409, "No reading")
            if d["target"] is None:
                if original(s) != d["old"]: return self.leave(e)
            elif not matches(s, d["target"]) and not matches(s, d.get("previous")):
                # A service can reply before the lamp finishes fading.
                if not self.closing and self.real.good_mono < d.get("settled", 0) and s.get("state") == "on":
                    self.due[e] = time.monotonic() + .5
                    return
                self.notes[r] = "A lamp changed or did not report its colour. It has left the show."
                return self.leave(e)
            if q:
                data = scene(q["id"], d["i"], self.real.clock() - q["since"])
                d["previous"], d["target"] = d["target"], data
                self.save()
            else:
                data = d["old"]
        self.real.act(e, "turn_on" if data else "turn_off", transition=FADE, **data)
        with self.wake:
            self.due[e] = time.monotonic() + FADE
            if not q:
                self.leave(e)
            else:
                d["settled"] = self.due[e]
                d.pop("previous", None)
                self.save()
