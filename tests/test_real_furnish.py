"""Drawings made only from invented areas, including very uneven floors."""
import json
import random
import subprocess
import sys
import tempfile
import unittest
from itertools import combinations
from pathlib import Path

from test_real import Base, KEY, ROOT
from ourhome.building import box, edges, faults, front, meet, on, swings, ways
from ourhome.draft import draft
from ourhome.furnish import furnish, furnish_file
from ourhome.home import Home, Wrong, inside


def areas(levels):
    floors, rooms = [], []
    for i, names in enumerate(levels):
        ids = []
        for name in names:
            key = f"area_{len(rooms)}"
            ids.append(key)
            rooms.append(dict(id=key, name=name, things=["light." + key]))
        floors.append(dict(id=f"floor_{i}", name=str(i), areas=ids))
    return dict(floors=floors, areas=rooms)


def bounds(r):
    x, y = zip(*r["shape"])
    return [min(x), min(y), max(x), max(y)]


class Drawing(unittest.TestCase):
    def check(self, h):
        Home(h)
        previous, stairs, entrances = None, [], []
        for f in h["floors"]:
            rooms = f["rooms"]
            outside = f.get("outside")
            limits = [bounds(r) for r in rooms]
            for a, b in combinations(limits, 2):
                self.assertFalse(meet(a, b, 1e-6), (a, b))
            if outside:
                x, y = f["house"]
                for a in limits:
                    self.assertFalse(meet(a, [x, y, x + ground[0], y + ground[1]]))
            else:
                w, d = max(b[2] for b in limits), max(b[3] for b in limits)
                self.assertAlmostEqual(sum((c-a)*(e-b) for a, b, c, e in limits), w*d)
                if previous:
                    self.assertLessEqual(w, previous[0])
                    self.assertLessEqual(d, previous[1])
                else:
                    ground = w, d
                previous = w, d
                links = {r["id"]: set() for r in rooms}
                for r in rooms:
                    for p in r["windows"] + r["doors"]:
                        owners = [s["id"] for s in rooms if any(on(p[:2], a, b) is not None and on(p[2:], a, b) is not None for a, b in edges(s["shape"]))]
                        self.assertIn(r["id"], owners)
                        if p in r["windows"]:
                            self.assertEqual(len(owners), 1)
                        elif len(owners) == 1:
                            entrances.append(f["id"])
                        else:
                            a, b = owners
                            links[a].add(b)
                            links[b].add(a)
                self.assertTrue(any(r["kind"] == "hall" and len(links[r["id"]]) == len(rooms)-1 for r in rooms))
            reserved = [b for s in rooms for b in ways(s)] + [b for s in rooms for b, *_ in swings(s)]
            for s in rooms:
                for x, y, a, b in s["windows"]:
                    u, v = (.75, 0) if x == a else (0, .75)
                    reserved.append([min(x,a)-u, min(y,b)-v, max(x,a)+u, max(y,b)+v])
            for r in rooms:
                self.assertTrue(r["furniture"], r)
                for l in r["lights"]:
                    self.assertTrue(l["fitting"])
                for q in r["furniture"]:
                    a, b, c, e = box(q)
                    self.assertTrue(all(inside((x, y), r["shape"]) for x in (a+.001, c-.001) for y in (b+.001, e-.001)), (q, r))
                    self.assertFalse(any(meet(box(q), o, .001) for o in reserved), (r, q))
                    if q["kind"] == "stairs":
                        stairs.append(box(q))
                    for other in r["furniture"]:
                        if other is not q:
                            self.assertFalse(meet(box(q), box(other), .001), (q, other))
                            if q["kind"] in ("sofa", "armchair", "lounge", "sunbed"):
                                self.assertFalse(meet(front(q, .88), box(other)), (q, other))
        self.assertEqual(entrances, [h["floors"][0]["id"]])
        levels = len(h["floors"]) - 1
        self.assertEqual(len(stairs), levels if levels > 1 else 0)
        self.assertTrue(all(b == stairs[0] for b in stairs))

    def test_many_lists(self):
        names = ["Kitchen", "Bedroom", "Bath", "Dressing", "Library", "Store", "Garage", "Hall",
                 "Balcony", "Lounge", "Terrace", "Garden", "Drive", "Vegetable beds", "Lawn", "台所", None]
        rng = random.Random(15)
        lists = [[[k]] for k in names] + [[names], [["Hall"], ["Bedroom"] * 39], [["?" for _ in range(40)]]]
        for count in range(1, 41):
            levels = [[] for _ in range(1 + count % 4)]
            for i in range(count):
                levels[i % len(levels)].append(rng.choice(names))
            lists.append(levels)
        for levels in lists:
            with self.subTest(levels=levels):
                data = areas(levels)
                args = ("Test", "UTC", data, {})
                h, notes, wrong = draft(*args)
                data["areas"].reverse()
                self.assertEqual((h, notes, wrong), draft(*args))
                self.assertFalse(wrong)
                self.assertTrue({r["id"] for r in data["areas"]} <= Home(h).rooms.keys())
                self.check(h)

    def test_landings_and_balcony(self):
        data = areas([["Hall", "Living room", "Kitchen", "Garden", "Garage"], ["Bedroom", "Study", "Bath", "Balcony"]])
        h, _, _ = draft("Sample", "UTC", data, {})
        self.check(h)
        # Private bathrooms and drainage are specific to Willow House.
        self.assertEqual([s for s in faults(h) if "own bathroom" not in s and "rain on its roof" not in s], [])

    def test_checker_rejects_bad_drawings(self):
        h, _, _ = draft("Test", "UTC", areas([["Lounge"]]), {})
        room = h["floors"][0]["rooms"][0]
        sofa = room["furniture"][0]
        x, y = room["doors"][0][:2]
        for at in ([-1, 0], [x - 1, y], sofa["at"]):
            room["furniture"].append(dict(kind="table", size=[.4, .4], at=at))
            with self.assertRaises(AssertionError):
                self.check(h)
            room["furniture"].pop()

    def test_bad_attributes(self):
        data = areas([["Kitchen", "Kitchen"]])
        data["areas"][0]["things"] += ["binary_sensor.bad", "light.extra", None, ["x"]]
        h, _, wrong = draft("Test", "UTC", data, {"light.area_0": {"attributes": [1]},
            "binary_sensor.bad": {"attributes": {"device_class": []}},
            "light.extra": {"attributes": {"friendly_name": "z"*500, "supported_color_modes": [None, [], "rgb"]}}})
        self.assertFalse(wrong)
        self.assertTrue(Home(h).lights["extra"]["color"])
        self.assertEqual(len(Home(h).lights["extra"]["name"]), 60)

    def test_furnish_command(self):
        h, _, _ = draft("Test", "UTC", areas([["Library", "Bedroom"]]), {})
        a, b = h["floors"][0]["rooms"][:2]
        a.pop("furniture")
        a["lights"][0]["fitting"] = "strip"
        b["lights"][0].pop("fitting")
        h["allow"]["change"] = True
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "home.json"
            source = json.dumps(h).encode()
            path.write_bytes(source)
            old = Path(folder) / "home.json.bak"
            old.write_text("older")
            subprocess.run([sys.executable, "-m", "ourhome", "furnish", str(path)], cwd=ROOT, check=True, capture_output=True)
            self.assertEqual(old.read_text(), "older")
            self.assertEqual(Path(folder, "home.json.bak.2").read_bytes(), source)
            after = Home.read(path).data
            self.check(after)
            self.assertEqual(furnish_file(path), ["Nothing to add"])
            a, b = after["floors"][0]["rooms"][:2]
            self.assertIn("desk", [q["kind"] for q in a.pop("furniture")])
            self.assertTrue(b["lights"][0].pop("fitting"))
            self.assertEqual(after, h)
            path.write_bytes(b"{")
            self.assertRaises(Wrong, furnish_file, path)
            self.assertEqual(path.read_bytes(), b"{")

    def test_recess_and_neighbours_door(self):
        r = dict(kind="living", shape=[[0,0], [2,0], [2,2], [2.1,2], [2.1,0], [4,0], [4,5], [0,5]])
        s = dict(kind="bed", doors=[[1,5,2,5]], furniture=[{"kind":"bed"}])
        furnish(dict(floors=[dict(rooms=[r, s])]))
        self.assertTrue(r["furniture"])
        for q in r["furniture"]:
            self.assertFalse(meet(box(q), [2,0,2.1,2]))
            self.assertFalse(meet(box(q), [1,4,2,5]))


class Page(Base):
    def test_drawing_does_not_grant_access(self):
        data = {"areas": [dict(id="hall", name="Hall", things=[]), dict(id="lounge", name="Lounge", things=["light.lamp", "sensor.lounge"])]}
        self.f.s["sensor.lounge"][1]["device_class"] = "temperature"
        h, _, _ = draft("Test", "UTC", data, {r["entity_id"]: r for r in self.f.rows()})
        self.make(lambda d: (d.clear(), d.update(h)))
        self.assertEqual(self.app.state(self.owner)["rooms"]["lounge"]["temp"], 20.5)
        guest = json.dumps(self.app.plan(self.guest))
        for word in ("Lounge", "light.", "sensor.", KEY, "sofa"):
            self.assertNotIn(word, guest)
        self.no(403, do="light", id="lamp", on=True)
        self.assertFalse(self.f.done())
        self.f.says = 500
        self.t = 60
        self.house.poll()
        self.app.look()
        self.assertIsNone(self.app.state(self.owner)["rooms"]["lounge"]["temp"])
