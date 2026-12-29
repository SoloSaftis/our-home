"""Cameras, the two doorbells, the drive gate, and people who come to the house. All of them are made up.

A picture is never kept here. The page draws what a camera would see, in the browser of the person who looks."""
from collections import deque

from .demo import chance

QUIET = ("21:30", "07:00")
LONG = 45  # seconds until nobody has answered
WHO = {"parcel": "Somebody with a parcel", "neighbour": "A neighbour", "friend": "A friend of the family"}
SEEN = ("A person", "A cat", "A blackbird", "A fox")


class Watch:
    def __init__(self, house, home):
        self.house, self.home = house, home
        self.cameras = {c["id"]: c for c in home.data.get("cameras", [])}
        self.bells = {b["id"]: b for b in home.data.get("doorbells", [])}
        self.gate = home.gate
        self.private = {i: False for i in self.cameras}
        self.moved, self.seen = {}, deque(maxlen=60)
        self.rings, self.visit, self.quiet, self.serial = deque(maxlen=30), None, True, 0
        self.block, self.lamp = 0, {}
        t = house.last
        for ago, cam, what in home.data.get("demo_movement", []):
            self.movement(cam, what, t - ago * 60)
        for ago, bell, who in home.data.get("demo_rings", []):
            self.serial += 1
            self.rings.append(dict(id=str(self.serial), bell=bell, t=t - ago * 60, look=who, state="missed", by=None, until=0, quiet=False))

    # ---- what is seen
    def movement(self, cam, what, t):
        if cam in self.cameras and self.works(cam) == "on":
            self.moved[cam] = dict(t=round(t), what=what)
            self.seen.append(dict(t=round(t), camera=cam, what=what))

    def works(self, cam):
        c = self.cameras[cam]
        if self.private[cam]:
            return "private"
        if c.get("only_away") and self.house.s.get(self.home.alarm["entity"]) != "armed_away":
            return "home"
        return "on"

    def cams_at(self, bell):
        return [i for i, c in self.cameras.items() if bell in c.get("sees", [])]

    # ---- somebody comes
    def way(self, bell, near):
        """From where, and to which place in front of the bell. The places are on the plot."""
        b = self.bells[bell]
        path = [list(p) for p in b["way"]]
        return path[-2:] if near else path

    def come(self, bell, look=None, near=False):
        """near: for trying the bell, somebody who is already almost there."""
        self.leave_at_once()
        t = self.house.last
        self.serial += 1
        look = look or list(WHO)[int(chance("who", self.serial) * len(WHO))]
        path = self.walk(self.way(bell, near), t)
        self.visit = dict(id=str(self.serial), look=look, bell=bell, path=path, next=("ring", path[-1][0] + 1.5))
        for cam in self.cams_at(bell):
            self.movement(cam, "A person", t + 2)

    @staticmethod
    def walk(points, t, speed=1.25):
        out = [[round(t, 1), *points[0]]]
        for a, b in zip(points, points[1:]):
            t += ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** .5 / speed
            out.append([round(t, 1), *b])
        return out

    def leave_at_once(self):
        r = self.now()
        if r:
            self.close(r, "missed" if r["state"] == "ringing" else "answered")
        self.visit = None

    def now(self):
        return next((r for r in reversed(self.rings) if r["state"] in ("ringing", "talking")), None)

    def ring(self):
        v, t, bell = self.visit, self.house.last, self.bells[self.visit["bell"]]
        self.serial += 1
        self.rings.append(dict(id=str(self.serial), bell=v["bell"], t=round(t), look=v["look"], state="ringing", by=None, until=t + LONG, quiet=self.is_quiet(t)))
        v["next"] = ("wait", t + LONG)
        self.house.event(bell, "rang", "bell")
        if (lamp := bell.get("lamp")) and self.house.sun(t)["height"] < 0:
            e = self.home.lights[lamp]["entity"]
            if self.house.s[e] == "off":
                self.house.s[e] = "on"
                self.lamp[e] = t + 180

    def is_quiet(self, t):
        h = self.house.local(t).strftime("%H:%M")
        return self.quiet and (h >= QUIET[0] or h < QUIET[1])

    def close(self, ring, state, by=None):
        ring.update(state=state, by=by or ring["by"], until=0)

    def go(self, seconds=2):
        if self.visit and self.visit["next"][0] != "gone":
            t = self.house.last + seconds
            way = self.way(self.visit["bell"], False)
            here = self.place(self.house.last)
            path = self.walk([here] + way[::-1][1:], t)
            self.visit.update(path=path, next=("gone", path[-1][0]))

    def place(self, t):
        """Where the visitor stands."""
        p = self.visit["path"]
        if t <= p[0][0]:
            return p[0][1:]
        for (t0, *a), (t1, *b) in zip(p, p[1:]):
            if t < t1:
                k = (t - t0) / (t1 - t0)
                return [round(a[0] + (b[0] - a[0]) * k, 2), round(a[1] + (b[1] - a[1]) * k, 2)]
        return p[-1][1:]

    def beam(self, t):
        """The light beam across the gate: is something in the way of the leaves?"""
        if t < self.block:
            return True
        if not self.visit or not self.gate:
            return False
        x, y = self.place(t)
        a, b = self.gate["leaves"]
        return a[0] - .1 < x < b[0] + .1 and a[1] - .7 < y < a[1] + (b[0] - a[0]) / 2 + .4

    def times(self):
        """When the program must stop and look again."""
        out = list(self.lamp.values())
        if self.visit:
            out.append(self.visit["next"][1])
        if self.gate and self.house.s[self.gate["entity"]] == "closing" and (self.visit or self.block > self.house.last):
            out.append(self.house.last + 1)
        return [t for t in out if t > self.house.last]

    def advance(self, t):
        h = self.house
        for e, until in list(self.lamp.items()):
            if t >= until:
                del self.lamp[e]
                h.s[e] = "off"
        if self.gate and h.s[self.gate["entity"]] == "closing" and self.beam(t):
            h.event(self.gate, "stopped and opened again, something is in the way", "locks")
            h.move(self.gate, True, 14, GATE, "locks")
        v = self.visit
        if not v:
            return
        what, when = v["next"]
        r = self.now()
        if what == "wait" and self.gate and v["bell"] == self.gate.get("bell") and h.s[self.gate["entity"]] == "open" and "way_in" in self.gate:
            if r:
                self.close(r, "answered", r["by"])
            door = self.gate["door_bell"]
            path = self.walk([self.place(t)] + self.gate["way_in"] + [self.bells[door]["way"][-1]], t + 1)
            v.update(bell=door, path=path, next=("ring", path[-1][0] + 1.5))
            for cam in self.cams_at(door):
                self.movement(cam, "A person", t + 5)
        elif t >= when:
            if what == "ring":
                self.ring()
            elif what == "wait":
                if r and r["state"] == "ringing":
                    self.close(r, "missed")
                elif r:
                    self.close(r, "answered")
                self.go()
            elif what == "gone":
                self.visit = None

    def minute(self, t):
        """Once a minute: does anybody come, or does something move?"""
        d = self.house.local(t)
        if not self.visit and self.bells and 9 <= d.hour < 20:
            slot = f"{d.date()} {(d.hour * 60 + d.minute) // 90}"
            if (d.hour * 60 + d.minute) % 90 == 20 + int(55 * chance("when", slot)) and chance("comes", slot) < .6:
                self.come(list(self.bells)[int(chance("bell", slot) * len(self.bells))])
        for cam, c in self.cameras.items():
            if "sees" in c and chance("moves", cam, int(t // 60)) < .006:
                night = not 6 <= d.hour < 21
                self.movement(cam, SEEN[(1 if chance("s", t) < .5 else 3) if night else 1 if chance("s", t) < .4 else 2], t)

    # ---- what people do
    def answer(self, name):
        r = self.now()
        if not r or r["state"] != "ringing":
            return False
        r.update(state="talking", by=name, until=self.house.last + 120)
        self.visit["next"] = ("wait", self.house.last + 120)
        self.house.event(self.bells[r["bell"]], f"answered by {name}", "bell")
        return True

    def done(self, name):
        r = self.now()
        if not r:
            return False
        self.close(r, "answered" if r["state"] == "talking" else "declined", name)
        self.go()
        return True


GATE = dict(opening="opening", closing="closing", open="open", closed="closed")
