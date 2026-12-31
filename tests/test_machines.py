"""The pool, the robots, the blinds, the air and the sensors that warn."""
import copy
import math
import unittest

from test_demo import FILE
from test_watch import Case
from ourhome import ways
from ourhome.building import box
from ourhome.home import Home, inside, mistakes

ROOMS = [r["id"] for f in FILE["floors"] for r in f["rooms"]]


class Ways(unittest.TestCase):
    """The robots can get everywhere they should, and nowhere else."""

    def setUp(self):
        self.home = Home(copy.deepcopy(FILE))
        self.plan = ways.of(self.home)

    def points(self, line, step=.1):
        for a, b in zip(line, line[1:]):
            n = max(1, round(math.dist(a, b) / step))
            for i in range(n + 1):
                yield a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n

    def test_mower_stays_on_the_grass(self):
        p = self.plan["mower"]
        plot = next(f for f in FILE["floors"] if f.get("outside"))
        grass = [r["shape"] for r in plot["rooms"] if r["kind"] == "lawn"]
        solid = [box(q) for r in plot["rooms"] for q in r["furniture"] if q["kind"] not in ("path", "tree", "rug")]
        trunks = [(q["at"][0] + q["size"][0] / 2, q["at"][1] + q["size"][1] / 2) for r in plot["rooms"] for q in r["furniture"] if q["kind"] == "tree"]
        for x, y in self.points(p["ground"].metres(p["line"])):
            self.assertTrue(any(inside((x, y), s) for s in grass), (x, y))
            self.assertFalse(any(b[0] - .2 < x < b[2] + .2 and b[1] - .2 < y < b[3] + .2 for b in solid), (x, y))
            self.assertTrue(all(math.dist((x, y), t) > .7 for t in trunks), (x, y))
        self.assertGreater(p["area"], 400)

    def test_vacuum_goes_round_the_furniture_and_reaches_every_room(self):
        p = self.plan["vacuum"]
        floor = FILE["floors"][0]
        want = {r["id"] for r in floor["rooms"] if r["kind"] != "garage"}
        self.assertEqual(set(p["rooms"]), want)
        solid = [box(q) for r in floor["rooms"] for q in r["furniture"] if q["kind"] not in ("rug", "picture")]
        for line in p["rooms"].values():
            for x, y in self.points(p["ground"].metres(line)):
                self.assertFalse(any(b[0] - .1 < x < b[2] + .1 and b[1] - .1 < y < b[3] + .1 for b in solid), (x, y))

    def test_docks_have_a_level_way(self):
        for name, plan in self.plan.items():
            g = plan["ground"]
            self.assertLess(math.dist(g.at(plan["start"]), FILE[name]["dock"][:2]), .6, name)

    def test_the_file_is_checked(self):
        for change, words in ((lambda d: d["mower"].update(dock=[1]), "dock needs"), (lambda d: d["pool"].update(heat_watts=1), "heat_watts"), (lambda d: d["safety"][0].update(kind="fire"), "water or smoke"),
                              (lambda d: d["blinds"][0].update(room="attic"), "room does not exist"), (lambda d: d.pop("ventilation"), "by must be")):
            d = copy.deepcopy(FILE)
            change(d)
            self.assertTrue(any(words in m for m in mistakes(d)), words)


class Machines(Case):
    def nobody(self, *there):
        """Decides who is outside, so that chance does not."""
        self.app.house.here = lambda r, t: r["id"] in there

    def test_cover_never_closes_over_somebody(self):
        self.nobody("pool")
        self.refused(409, do="machine", name="pool", act="cover", open=False)
        self.nobody()
        self.do(do="machine", name="pool", act="cover", open=False)
        s = self.later(10)
        self.assertEqual(s["pool"]["state"], "closing")
        self.assertTrue(.6 < s["pool"]["cover"] < .85)
        self.nobody("pool")
        s = self.later(20)
        self.assertEqual(s["pool"]["state"], "stopped")
        self.assertGreater(s["pool"]["cover"], .6)
        self.do(do="machine", name="pool", act="cover", open=True)
        self.assertEqual(self.later(45)["pool"]["state"], "open")

    def test_pool_heating_is_in_the_energy(self):
        self.nobody()
        before = self.see()["pool"]["water"]
        self.do(do="machine", name="pool", act="heat", value="on")
        s = self.see()
        self.assertTrue(s["pool"]["heating"])
        self.assertEqual(next(m["now"] for m in s["energy"]["machines"] if m["name"] == "Pool heating"), 2200)
        self.assertGreaterEqual(s["energy"]["now"], 2550)
        s = self.later(3 * 3600, 60)
        self.assertGreater(s["pool"]["water"], before + .2)
        self.do(do="machine", name="pool", act="want", value=20)
        self.assertFalse(self.see()["pool"]["heating"])

    def test_sun_heating_never_buys(self):
        self.nobody()
        ran = 0
        for _ in range(3 * 1440):
            self.clock.t += 60
            self.app.look()
            h = self.app.house
            if h.plant.heating:
                ran += 1
                self.assertLessEqual(h.s["sensor.demo_grid_power"], 1200)
        self.assertGreater(ran, 20)

    def test_mower_waits_for_rain_and_people(self):
        self.nobody()
        self.assertEqual(self.see()["mower"]["state"], "working")
        self.nobody("back_lawn")
        s = self.later(2)
        self.assertEqual((s["mower"]["state"], s["mower"]["why"]), ("waiting", "Somebody is on the lawn"))
        place = s["mower"]["track"][0][1:]
        self.assertEqual(self.later(30)["mower"]["track"][0][1:], place)
        self.nobody()
        self.assertEqual(self.later(2)["mower"]["state"], "working")
        self.do(do="machine", name="mower", act="pause")
        self.assertEqual(self.later(30)["mower"]["state"], "paused")
        self.clock.t += 4 * 3600  # it rains after two o'clock
        self.refused(409, do="machine", name="mower", act="start")

    def test_vacuum_cleans_what_was_chosen(self):
        self.nobody()
        self.do(do="machine", name="vacuum", act="dock")
        self.later(300, 5)
        self.do(do="machine", name="vacuum", act="start", rooms=["study"])
        s = self.later(600, 5)
        self.assertLess(s["at"] - next(r["last"] for r in s["vacuum"]["rooms"] if r["id"] == "study"), 600)
        self.assertGreater(s["at"] - next(r["last"] for r in s["vacuum"]["rooms"] if r["id"] == "living_room"), 3600)
        self.refused(400, do="machine", name="vacuum", act="start", rooms=["garage"])
        self.refused(400, do="machine", name="vacuum", act="start", rooms=[])

    def test_vacuum_is_quiet_at_night(self):
        self.nobody()
        self.clock.t += 12 * 3600
        self.assertTrue(self.see()["vacuum"]["quiet"])
        self.refused(409, do="machine", name="vacuum", act="start")

    def test_rights(self):
        self.give(["room_nora", "bath_nora"], ["media"])
        s = self.see(self.lodger)
        for k in ("pool", "mower", "vacuum", "air", "appliances"):
            self.assertNotIn(k, s)
        self.assertEqual([b["id"] for b in s["blinds"]], ["blind_room_nora"])
        self.assertEqual({x["room"] for x in s["safety"]}, {"room_nora", "bath_nora"})
        self.refused(403, self.lodger, do="machine", name="pool", act="heat", value="on")
        self.refused(404, self.lodger, do="blind", id="blind_main_bedroom", shut=100)
        self.refused(404, self.lodger, do="warning", act="try", id="smoke_garage")
        self.do(self.lodger, do="blind", id="blind_room_nora", shut=50)
        self.assertEqual(self.later(30)["blinds"][4]["shut"], 50)
        self.give(["kitchen"], ["machines"])
        self.refused(404, self.lodger, do="machine", name="vacuum", act="start")

    def test_wrong_words(self):
        for body in (dict(name="pool", act="spare"), dict(name="pool", act="want", value=99), dict(name="pool", act="want", value=True), dict(name="pool", act="hours", value=[9, 9]), dict(name="air", act="level", value="storm"),
                     dict(name="mower", act="plan", days=[9]), dict(name="mower", act="plan", at="03:00"), dict(name="mower", act="plan")):
            self.refused(400, do="machine", **body)
        self.refused(404, do="machine", name="oven", act="start")
        for n in (-1, 101, True, "50"):
            self.refused(400, do="blind", id="blind_study", shut=n)

    def test_warnings(self):
        self.do(do="warning", act="try", id="leak_kitchen")
        s = next(x for x in self.see()["safety"] if x["id"] == "leak_kitchen")
        self.assertEqual((s["warn"], s["seen"]), (True, False))
        self.do(do="warning", act="seen", id="leak_kitchen")
        self.assertTrue(next(x for x in self.see()["safety"] if x["id"] == "leak_kitchen")["seen"])
        self.assertFalse(any(x["warn"] for x in self.later(95)["safety"]))
        self.refused(400, do="warning", act="seen", id="leak_kitchen")


if __name__ == "__main__":
    unittest.main()
