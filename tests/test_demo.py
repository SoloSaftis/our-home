"""Offline tests. Run: python3 -m unittest discover tests"""
import copy
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from ourhome.demo import Demo, DemoClock
from ourhome.home import Home, Wrong, inside, mistakes
from ourhome.people import No, People
from ourhome.server import App, handler
from http.server import ThreadingHTTPServer

FILE = json.loads((ROOT / "home.json").read_text())


class Clock:
    t = datetime.fromisoformat("2027-06-12T10:40:00+01:00").timestamp()
    def __call__(self): return self.t


def make(change=None):
    data = copy.deepcopy(FILE)
    if change: change(data)
    clock, home = Clock(), Home(data)
    people = People(Path(tempfile.mkdtemp()) / "people.json", home, clock)
    app = App(home, people, Demo(home, clock), clock)
    owner, lodger = people.add("Robin", True), people.add("Alex")
    people.access(lodger, ["room_nora", "bath_nora"], ["heating", "activity"])
    return app, owner, lodger, clock


class HomeFile(unittest.TestCase):
    def test_the_invented_home_is_right(self):
        self.assertEqual(mistakes(FILE), [])

    def test_property_checks(self):
        d = copy.deepcopy(FILE)
        d["floors"][-1]["house"] = [-1, 5]
        d["floors"][0]["rooms"][0]["lights"][0]["dim"] = False
        d["weather"]["entity"] = "light.sky"
        d["garage_door"]["room"] = "missing"
        d["car"].update(mode="switch.mode", size_kwh=-1, id="garage")
        d["watering"][0].update(minutes=True, valve="sensor.wrong")
        d["energy"]["solar"]["peak"] = float("inf")
        d["energy"].update(grid="switch.grid", sell=-1)
        d["board"]["dates"] = "todo.dates"
        d["demo_board"]["tasks"].append(["Fix", "Nobody", None])
        d["demo_board"]["dates"].append(["Tea", 1, "25:00"])
        errors = "\n".join(mistakes(d))
        for word in ("house", "color", "weather", "garage_door", "mode", "size_kwh", "used by", "minutes", "valve",
                     "peak", "grid", "sell", "calendar", "demo_board tasks", "demo_board dates"):
            self.assertIn(word, errors)

    def test_optional_parts(self):
        def strip(d):
            for k in ("weather", "car", "watering", "board", "demo_board", "garage_door"):
                del d[k]
            for k in ("solar", "grid", "sell"):
                del d["energy"][k]
        a, o, *_ = make(strip)
        s = a.state(o)
        for k in ("weather", "car", "watering", "board", "garage_door"):
            self.assertNotIn(k, s)
        self.assertNotIn("solar", s["energy"])
        self.assertNotIn("solar", a.curves(o))
        self.assertAlmostEqual(s["energy"]["cost"], s["energy"]["today"] * .27, delta=.01)

    def test_every_mistake_is_told(self):
        d = copy.deepcopy(FILE)
        d["floors"][0]["rooms"][0]["lights"][0]["at"] = [50, 50]
        d["floors"][0]["rooms"][1]["id"] = "study"
        d["time_zone"] = "Nowhere"
        text = "\n".join(mistakes(d))
        for w in ("outside its room", "is used by", "Nowhere"): self.assertIn(w, text)
        with self.assertRaises(Wrong): Home(d)

    def test_rooms_do_not_overlap(self):
        for f in FILE["floors"]:
            points = [p for r in f["rooms"] for p in r["shape"]]
            for x in range(0, round(10 * max(p[0] for p in points)), 3):
                for y in range(0, round(10 * max(p[1] for p in points)), 3):
                    p = [x / 10 + .017, y / 10 + .013]
                    self.assertLessEqual(sum(inside(p, r["shape"]) for r in f["rooms"]), 1, (f["name"], p))

    def test_the_stairs_meet(self):
        """The same stairs stand in the same place on both floors, and nothing else stands in the hole."""
        low, high = [[(q, r) for r in f["rooms"] for q in r["furniture"] if q["kind"] == "stairs"] for f in FILE["floors"][:2]]
        self.assertEqual((len(low), len(high)), (1, 1))
        (a, _), (b, room) = low[0], high[0]
        self.assertEqual((a["at"], a["size"], a.get("turn", 0)), (b["at"], b["size"], b.get("turn", 0)))
        x0, y0, x1, y1 = b["at"][0], b["at"][1], b["at"][0] + b["size"][0], b["at"][1] + b["size"][1]
        for q in room["furniture"]:
            if q is not b and not q.get("turn"):
                self.assertFalse(q["at"][0] < x1 and q["at"][0] + q["size"][0] > x0 and q["at"][1] < y1 and q["at"][1] + q["size"][1] > y0, q)

    def test_every_door_leads_somewhere(self):
        """A door between two rooms stands on a wall that both have."""
        def on(p, shape):
            return any(abs((p[0] - a[0]) * (b[1] - a[1]) - (p[1] - a[1]) * (b[0] - a[0])) < .02 and min(a[0], b[0]) - .01 <= p[0] <= max(a[0], b[0]) + .01
                       and min(a[1], b[1]) - .01 <= p[1] <= max(a[1], b[1]) + .01 for a, b in zip(shape, shape[1:] + shape[:1]))
        for f in FILE["floors"]:
            for r in f["rooms"]:
                for x0, y0, x1, y1 in r["doors"] + r["windows"]:
                    self.assertTrue(on([x0, y0], r["shape"]) and on([x1, y1], r["shape"]), (r["id"], x0, y0))

    def test_checks_for_the_three_dimensions(self):
        def broken(change):
            d = copy.deepcopy(FILE)
            change({r["id"]: r for f in d["floors"] for r in f["rooms"]}, d)
            return mistakes(d)
        for change in (lambda r, d: r["kitchen"]["lights"][0].update(fitting="torch"), lambda r, d: r["kitchen"]["lights"][0].update(also=[[90, 90]]), lambda r, d: r["study"].update(outer="gold"),
                       lambda r, d: r["study"]["furniture"][0].update(turn="left"), lambda r, d: d["floors"][-1]["fall"].update(by=9), lambda r, d: d["sun_roof"].update(room="missing"),
                       lambda r, d: d["sun_roof"].update(entity="light.roof"), lambda r, d: d["sun_roof"].update(auto=d["sun_roof"]["entity"])):
            self.assertTrue(broken(change))

    def test_nothing_is_allowed_unless_the_file_says_so(self):
        app, owner, *_ = make(lambda d: d.pop("allow"))
        for body in ({"do": "light", "id": "arc", "on": True}, {"do": "all_off"}, {"do": "heat", "room": "cinema", "target": 20}, {"do": "lock", "id": "front_lock", "locked": False}, {"do": "alarm", "mode": "disarmed"}):
            with self.assertRaises(No) as e: app.do(owner, body)
            self.assertEqual(e.exception.code, 403)

    def test_locks_need_their_own_yes(self):
        app, owner, *_ = make(lambda d: d.update(allow={"change": True}))
        app.do(owner, {"do": "light", "id": "arc", "on": True})
        with self.assertRaises(No): app.do(owner, {"do": "lock", "id": "front_lock", "locked": False})


class Acts(unittest.TestCase):
    def setUp(self): self.app, self.owner, self.lodger, self.clock = make()

    def refused(self, who, code, /, **body):
        before = json.dumps([self.app.house.s, self.app.state(self.owner), self.app.activity(self.owner)])
        with self.assertRaises(No) as e: self.app.do(who, body)
        self.assertEqual(e.exception.code, code)
        self.assertEqual(before, json.dumps([self.app.house.s, self.app.state(self.owner), self.app.activity(self.owner)]))

    def test_lights_heat_locks_alarm(self):
        a, o = self.app, self.owner
        a.do(o, {"do": "light", "id": "arc", "on": True, "bri": 40}); self.assertEqual(a.state(o)["lights"]["arc"], {"on": True, "bri": 40, "color": "#ffe6be"})
        a.do(o, {"do": "all_off"}); self.assertFalse(any(l["on"] for l in a.state(o)["lights"].values()))
        a.do(o, {"do": "heat", "room": "cinema", "target": 19.5}); self.assertEqual(a.state(o)["rooms"]["cinema"]["want"], 19.5)
        a.do(o, {"do": "lock", "id": "front_lock", "locked": False}); self.assertEqual(a.state(o)["locks"][0]["state"], "unlocked")
        a.do(o, {"do": "alarm", "mode": "armed_home"}); self.assertEqual(a.state(o)["alarm"], "armed_home")
        self.assertEqual(a.activity(o)[0]["text"], "Alarm set for the night")

    def test_bad_wishes(self):
        for t in (99, 23.3, None, True, float("nan")): self.refused(self.owner, 400, do="heat", room="cinema", target=t)
        self.refused(self.owner, 400, do="light", id="arc", on="yes"); self.refused(self.owner, 400, do="light", id="arc", on=True, bri=0)
        self.refused(self.owner, 400, do="light", id="stair_lamp", on=True, bri=50); self.refused(self.owner, 400, do="explode"); self.refused(self.owner, 400, do="light", id="arc", on=True, more=1)

    def test_the_lodger_stays_in_their_rooms(self):
        a, w = self.app, self.lodger
        s = a.state(w)
        self.assertEqual(set(s["rooms"]), {"room_nora", "bath_nora"})
        for k in ("locks", "alarm", "energy"): self.assertNotIn(k, s)
        text = json.dumps([s, a.curves(w), a.activity(w)])
        for word in ("Pottery", "Family room", "Front door", "Garden door", "light.demo", "sensor.demo"): self.assertNotIn(word, text)
        self.refused(w, 404, do="light", id="arc", on=True); self.refused(w, 404, do="heat", room="cinema", target=20)
        self.refused(w, 403, do="lock", id="front_lock", locked=False); self.refused(w, 403, do="alarm", mode="disarmed"); self.refused(w, 403, do="person", act="add", name="X")
        a.do(self.owner, {"do": "light", "id": "arc", "on": True}); a.do(w, {"do": "all_off"}); self.assertTrue(a.state(self.owner)["lights"]["arc"]["on"])

    def test_a_reading_that_cannot_be_true(self):
        a = self.app
        for v in ("unavailable", "nan", "900", "-300"):
            a.raw["sensor.demo_cinema_temperature"] = {"state": v, "attributes": {}}; a.raw["sensor.demo_power"] = {"state": v if v != "900" else "-5", "attributes": {}}
            s = a.state(self.owner); self.assertIsNone(s["rooms"]["cinema"]["temp"]); self.assertIsNone(s["energy"]["now"])

    def test_bad_property_readings(self):
        a = self.app
        for key in (FILE["car"]["battery"], FILE["car"]["power"], FILE["energy"]["solar"]["power"],
                    FILE["energy"]["grid"], FILE["watering"][0]["moisture"]):
            a.raw[key]["state"] = "100001"
        a.raw["light.demo_arc"]["attributes"]["rgb_color"] = [255, -1, 0]
        s = a.state(self.owner)
        for v in (s["car"]["battery"], s["car"]["watts"], s["car"]["km"], s["car"]["done"],
                  s["energy"]["solar"], s["energy"]["grid"], s["watering"][0]["moisture"], s["lights"]["arc"]["color"]):
            self.assertIsNone(v)

    def test_the_day_adds_up(self):
        a = self.app
        for _ in range(400): self.clock.t += 300; a.look()
        e = a.state(self.owner)["energy"]; self.assertEqual(len(a.points), 288)
        self.assertAlmostEqual(e["today"], sum(h or 0 for h in e["hours"]), places=1); self.assertAlmostEqual(e["cost"], e["bought"] * e["price"] - e["sold"] * FILE["energy"]["sell"], places=1)
        self.assertLess(e["today"], 120)
        for i, r in a.state(self.owner)["rooms"].items():
            if i not in a.home.outside:
                self.assertTrue(10 < r["temp"] < 27)
            elif "temperature" not in a.home.rooms[i]:
                self.assertIsNone(r["temp"])


    def test_plan_weather_and_rights(self):
        a, o, w = self.app, self.owner, self.lodger
        s = a.state(o)
        self.assertEqual(datetime.fromtimestamp(DemoClock(a.home.tz)(), a.home.tz).strftime("%F %H:%M"), "2027-06-12 10:40")
        floor = s["floors"][-1]
        self.assertTrue(floor["outside"] and floor["yard"])
        self.assertEqual((floor["size"], floor["house"]), ([40, 40], [4, 11]))
        self.assertTrue(s["floors"][0]["rooms"][0]["lights"][0]["color"])
        self.assertIsNone(s["lights"]["mirror"]["color"])
        weather = s["weather"]
        self.assertEqual((len(weather["hours"]), len(weather["days"])), (12, 5))
        self.assertTrue(all(q["rain"] == 0 for q in weather["hours"][:4]))
        self.assertGreater(weather["hours"][4]["rain"], 0)
        self.assertEqual(s["rooms"]["terrace"]["temp"], weather["temp"])
        for room in ("garage", "kitchen_garden"):
            self.assertGreater(s["rooms"][room]["temp"], weather["temp"])
            self.assertNotIn("want", s["rooms"][room])
        a.do(o, dict(do="show", room="cinema", show="polar"))
        a.do(o, dict(do="garage", open=True))
        a.do(o, dict(do="water", id="water_back", on=True))
        guest = a.state(w)
        self.assertEqual(guest["weather"], weather)
        self.assertFalse(guest["floors"][0]["yard"])
        for key in ("watering", "watering_wait", "car", "garage_door", "sun_roof", "board", "energy"):
            self.assertNotIn(key, guest)
        self.assertEqual(guest["shows"]["on"], {})
        self.assertEqual(set(a.curves(w)), {"rooms", "t"})
        for do in ("board", "car", "water", "garage"):
            body = dict(board=dict(list="shopping", act="add", text="Tea"), car=dict(limit=95),
                        water=dict(id="water_front", on=True), garage=dict(open=True))[do]
            self.refused(w, 403, do=do, **body)
        self.refused(w, 404, do="show", room="cinema", show=None)
        self.refused(w, 404, do="color", id="arc", color="#123456")
        a.people.access(w, ["kitchen", "front_lawn", "garage"], ["garden", "activity"])
        self.assertEqual(a.state(w)["shows"]["on"], {})
        self.assertEqual([z["id"] for z in a.state(w)["watering"]], ["water_front"])
        self.refused(w, 404, do="water", id="water_back", on=False)
        self.assertFalse(any(e["kind"] in ("car", "locks", "garden") for e in a.activity(w)))
        answers = json.dumps([a.state(o), a.curves(o), a.activity(o), a.list_people(o), a.state(w), a.curves(w), a.activity(w)])
        for entity in re.findall(r'[a-z_]+\.demo_\w+', json.dumps(FILE)):
            self.assertNotIn(entity, answers)

    def test_skipping_readings(self):
        a, o, _, c = make()
        for _ in range(4320):
            c.t += 5
            a.look()
        self.clock.t += 6 * 3600
        self.app.look()
        self.assertEqual(a.state(o), self.app.state(self.owner))
        self.assertEqual(a.curves(o), self.app.curves(self.owner))
        self.assertEqual(a.activity(o), self.app.activity(self.owner))

    def test_whole_day(self):
        a, o = self.app, self.owner
        self.clock.t += 800 * 60
        a.look()
        before = a.state(o)["energy"]
        self.assertEqual(before["today"], 0)
        for _ in range(287):
            self.clock.t += 300
            a.look()
            s = a.state(o)
            e, sun = s["energy"], s["weather"]["sun"]
            self.assertEqual(e["now"] - e["solar"], e["grid"])
            self.assertTrue(0 <= e["solar"] <= e["peak"])
            if sun["height"] <= 0:
                self.assertEqual(e["solar"], 0)
            self.assertAlmostEqual(e["today"], e["own"] + e["bought"], delta=.011)
            self.assertAlmostEqual(e["own"], e["made"] - e["sold"], delta=.011)
            self.assertAlmostEqual(e["cost"], e["bought"]*.27 - e["sold"]*.12, delta=.01)
        self.clock.t += 299
        a.look()
        e = a.state(o)["energy"]
        for key, total in (("hours", "today"), ("hours_solar", "made"), ("hours_bought", "bought"), ("hours_sold", "sold")):
            self.assertEqual(len(e[key]), 24)
            self.assertAlmostEqual(sum(e[key]), e[total], delta=.02)
        self.assertGreater(min(e["sold"], e["bought"]), 0)
        curves = a.curves(o)
        for key in ("power", "solar"):
            self.assertEqual(len(curves[key]), 288)
            self.assertEqual(curves[key][-1], s["energy"]["now" if key == "power" else key])
        self.clock.t += 1
        a.look()
        self.assertEqual(a.state(o)["energy"]["today"], 0)

    def test_alex_from_the_file(self):
        a, o, w = self.app, self.owner, self.lodger
        alex = next(p for p in FILE["demo_people"] if p["name"] == "Alex")
        a.people.access(w, alex["rooms"], alex["rights"])
        a.do(o, dict(do="show", room="cinema", show="fire"))
        a.do(w, dict(do="show", room="kitchen", show="sunset"))
        s = a.state(w)
        self.assertEqual(set(s["shows"]["on"]), {"kitchen"})
        self.assertEqual(s["me"]["rights"], ["heating", "activity", "media"])
        self.assertFalse(any(k in s for k in ("board", "garage_door", "car", "watering", "energy")))
        a.do(w, dict(do="all_off"))
        self.assertEqual(set(a.state(o)["shows"]["on"]), {"cinema"})

    def test_car(self):
        a, o = self.app, self.owner
        car = a.state(o)["car"]
        self.assertEqual((car["battery"], car["limit"], car["mode"], car["plugged"]), (58, 80, "sun", True))
        self.assertTrue(1400 <= car["watts"] <= 7400)
        self.assertEqual(a.state(o)["energy"]["grid"], 0)
        for value in (49, 51, 105, True, "60"):
            self.refused(o, 400, do="car", limit=value)
        self.refused(o, 400, do="car", mode="fast")
        self.refused(o, 400, do="car", mode="now", limit=75)
        a.do(o, dict(do="car", mode="off"))
        self.clock.t += 900
        a.look()
        self.assertEqual(a.state(o)["car"]["battery"], 58)
        self.assertEqual(a.state(o)["car"]["watts"], 0)
        a.do(o, dict(do="car", limit=65))
        a.do(o, dict(do="car", mode="now"))
        self.assertEqual(a.state(o)["car"]["watts"], 7400)
        self.assertIsNotNone(a.state(o)["car"]["done"])
        self.clock.t += 3600
        a.look()
        car = a.state(o)["car"]
        self.assertEqual((car["battery"], car["watts"], car["done"], car["km"]), (65, 0, None, 250))
        a.do(o, dict(do="car", limit=50))
        self.assertEqual(a.state(o)["car"]["battery"], 65)
        events = [e["text"] for e in a.activity(o) if e["kind"] == "car"]
        for text in ("plugged in", "charging started", "charging finished"):
            self.assertTrue(any(text in e for e in events))

    def test_garage(self):
        a, o = self.app, self.owner
        self.refused(o, 400, do="garage", open=1)
        for after, wish, state in [(0, True, "opening"), (4, False, "closing"), (4, None, "closed"),
                                   (0, True, "opening"), (11, None, "opening"), (1, None, "open")]:
            self.clock.t += after
            if wish is not None:
                a.do(o, dict(do="garage", open=wish))
            a.look()
            self.assertEqual(a.state(o)["garage_door"]["state"], state)
        self.assertTrue(any(e["kind"] == "locks" and e["room"] == "garage" for e in a.activity(o)))
        a.home.allow["locks"] = False
        self.refused(o, 403, do="garage", open=False)

    def test_sun_roof(self):
        a, o = self.app, self.owner
        roof = lambda: a.state(o)["sun_roof"]
        self.assertEqual((roof()["state"], roof()["auto"], roof()["wait"]), ("open", True, None))  # a clear morning
        self.refused(o, 400, do="roof", open=1)
        self.refused(o, 400, do="roof")
        self.refused(self.lodger, 404, do="roof", open=True)
        self.assertNotIn("sun_roof", a.state(self.lodger))
        for after, wish, state in [(0, False, "closing"), (21, None, "closed"), (600, None, "closed"), (0, True, "opening"), (21, None, "open")]:
            self.clock.t += after
            if wish is not None:
                a.do(o, dict(do="roof", open=wish))
            a.look()
            self.assertEqual(roof()["state"], state)
        self.assertFalse(roof()["auto"])  # moved by hand, so it waits for the hand
        a.do(o, dict(do="roof", auto=True))
        self.assertTrue(roof()["auto"])
        a.home.allow["change"] = False
        self.refused(o, 403, do="roof", open=False)

    def test_the_sun_roof_looks_after_itself(self):
        a, o = self.app, self.owner
        seen = {}
        for _ in range(60 * 46):
            self.clock.t += 60
            a.look()
            w, roof = a.house.sky(int(self.clock.t // 3600)), a.state(o)["sun_roof"]
            local = datetime.fromtimestamp(self.clock.t, a.home.tz)
            if roof["wait"]:
                seen["wind"] = 1
                self.assertIn(roof["state"], ("closed", "closing"))
                if "refused" not in seen:
                    seen["refused"] = 1
                    self.refused(o, 409, do="roof", open=True)
            elif w["rain"] and local.minute > 5:
                seen["rain"] = 1
                self.assertEqual(roof["state"], "open", local)
            elif local.hour in (0, 1, 2):
                seen["night"] = 1
                self.assertEqual(roof["state"], "closed", local)
        self.assertEqual(set(seen), {"wind", "refused", "rain", "night"})

    def test_water(self):
        a, o = self.app, self.owner
        self.refused(o, 400, do="water", id="water_back", on=1)
        a.do(o, dict(do="car", mode="off"))
        before = a.state(o)
        a.do(o, dict(do="water", id="water_front", on=True))
        self.assertEqual(a.state(o)["energy"]["now"], before["energy"]["now"] + 60)
        self.clock.t += 120
        a.do(o, dict(do="water", id="water_beds", on=True))
        zones = a.state(o)["watering"]
        self.assertFalse(zones[0]["on"])
        self.assertGreater(zones[0]["moisture"], before["watering"][0]["moisture"])
        self.assertEqual(zones[2]["left"], 600)
        self.clock.t += 600
        a.look()
        self.assertFalse(any(z["on"] for z in a.state(o)["watering"]))
        self.assertEqual(len([e for e in a.activity(o) if e["kind"] == "garden"]), 4)
        a.do(o, dict(do="water", id="water_front", on=True))
        a.do(o, dict(do="water", id="water_front", on=False))
        self.assertFalse(a.state(o)["watering"][0]["on"])
        self.clock.t += 4*3600
        a.look()
        self.assertEqual(a.state(o)["watering_wait"], "It is raining")
        self.refused(o, 409, do="water", id="water_back", on=True)

    def test_shows(self):
        a, o = self.app, self.owner
        a.do(o, dict(do="all_off"))
        a.do(o, dict(do="color", id="arc", color="#aa00BB"))
        initial = a.state(o)["lights"]
        self.assertEqual(initial["arc"]["color"], "#aa00bb")
        show = dict(do="show", room="living_room", show="ocean")
        a.do(o, show)
        self.refused(o, 400, do="color", id="arc", color="red")
        self.refused(o, 400, do="color", id="mirror", color="#123456")
        self.refused(o, 400, do="show", room="living_room", show="mist")
        self.assertEqual(a.state(o)["shows"]["on"]["living_room"]["id"], "ocean")
        self.assertTrue(a.state(o)["lights"]["wall_lights"]["on"])
        a.do(o, dict(show, show="stars"))
        a.do(o, dict(show, show=None))
        self.assertEqual(a.state(o)["lights"], initial)
        for body in (dict(do="light", id="arc", on=False), dict(do="color", id="arc", color="#123456"), dict(do="all_off")):
            a.do(o, show)
            a.do(o, body)
            self.assertFalse(a.state(o)["shows"]["on"])

    def test_board(self):
        a, o = self.app, self.owner
        def board(**data):
            a.do(o, dict(do="board", **data))
        def rows(key):
            return a.state(o)["board"][key]
        self.assertEqual(rows("tasks")[0]["day"], "2027-06-14")
        board(list="tasks", act="add", text="Read", who="Alex", day="2027-06-13")
        row = rows("tasks")[0]
        board(list="tasks", act="tick", id=row["id"], done=True)
        self.assertEqual(rows("tasks")[-1], dict(row, done=True))
        board(list="tasks", act="remove", id=row["id"])
        self.assertEqual(len(rows("tasks")), 3)
        board(list="dates", act="add", text="Tea", day="2027-06-12", time="14:30")
        self.assertEqual(rows("dates")[0]["text"], "Tea")
        for data in (dict(text=" "), dict(text="a"*81), dict(who="Jon"), dict(day="2027-02-29")):
            self.refused(o, 400, **dict(dict(do="board", list="tasks", act="add", text="Test"), **data))
        self.refused(o, 400, do="board", list="dates", act="add", text="Tea", day="2027-06-13", time="24:00")
        for _ in range(96):
            board(list="shopping", act="add", text="a"*80)
        self.refused(o, 400, do="board", list="shopping", act="add", text="Extra")
        self.assertEqual(len(rows("shopping")), 100)

    def test_look_only(self):
        self.app.home.allow["change"] = False
        for body in (dict(do="board", list="tasks", act="add", text="Read"), dict(do="garage", open=True),
                     dict(do="show", room="cinema", show="fire"), dict(do="color", id="arc", color="#112233"),
                     dict(do="car", mode="off"), dict(do="water", id="water_beds", on=True), dict(do="gate", open=True), dict(do="bell", act="try", bell="bell_door"),
                     dict(do="camera", id="cam_front", private=True), dict(do="media", act="toggle", id="music_kitchen"), dict(do="mood", id="garden", on=True)):
            self.refused(self.owner, 403, **body)


class SignIn(unittest.TestCase):
    def setUp(self): self.app, self.owner, self.lodger, self.clock = make(); self.p = self.app.people

    def test_password_and_key(self):
        p, w = self.p, self.lodger
        p.password(w, "Alex", "a long password"); t = p.sign_in("alex", "a long password"); self.assertEqual(p.who(t), w)
        text = p.path.read_text(); self.assertNotIn("a long password", text); self.assertEqual(p.path.stat().st_mode & 0o777, 0o600)
        key = p.new_key(w); self.assertIsNone(p.who(t)); self.assertNotIn(key.split("-", 1)[1], p.path.read_text())
        with self.assertRaises(No): p.sign_in("alex", "a long password")
        t = p.sign_in(key=key); self.assertEqual(p.who(t), w); p.remove(w); self.assertIsNone(p.who(t))

    def test_guessing_is_slowed_down(self):
        self.p.password(self.lodger, "alex", "a long password")
        for _ in range(5):
            with self.assertRaises(No) as e: self.p.sign_in("alex", "wrong")
        with self.assertRaises(No) as e: self.p.sign_in("alex", "a long password")
        self.assertEqual(e.exception.code, 429); self.clock.t += 61; self.p.sign_in("alex", "a long password")

    def test_short_or_taken(self):
        for u, q in (("al", "a long password"), ("alex", "short"), ("a b c", "a long password")):
            with self.assertRaises(No): self.p.password(self.lodger, u, q)
        self.p.password(self.owner, "robin", "a long password")
        with self.assertRaises(No): self.p.password(self.lodger, "Robin", "a long password")

    def test_a_session_ends(self):
        t = self.p.open(self.lodger); self.clock.t += 31 * 86400; self.assertIsNone(self.p.who(t))


class Web(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app, cls.owner, cls.lodger, _ = make(); hosts = set()
        cls.s = ThreadingHTTPServer(("127.0.0.1", 0), handler(cls.app, hosts, [(cls.lodger, "Alex", "")])); cls.port = cls.s.server_port; hosts.add(f"127.0.0.1:{cls.port}")
        threading.Thread(target=cls.s.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls): cls.s.shutdown(); cls.s.server_close()

    def ask(self, path, body=None, **head):
        head = {"X-Our-Home": "1", "Content-Type": "application/json", **{k.replace("_", "-"): v for k, v in head.items()}} if body is not None else {k: v for k, v in head.items()}
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", json.dumps(body).encode() if body is not None else None, head)
        try:
            with urllib.request.urlopen(r) as a: return a.status, a.headers, a.read()
        except urllib.error.HTTPError as e:
            with e: return e.code, e.headers, e.read()

    def test_the_door(self):
        for p in ("/api/state", "/api/curves", "/api/activity", "/api/people"): self.assertEqual(self.ask(p)[0], 401)
        for p in ("/../home.json", "/home.json", "/ourhome/people.py", "/%2e%2e/home.json"): self.assertIn(self.ask(p)[0], (401, 404))
        self.assertEqual(self.ask("/api/state", Host="evil.example")[0], 403)
        self.assertEqual(self.ask("/api/sign-in", {"demo": self.owner})[0], 404)
        self.assertEqual(self.ask("/api/sign-in", {"demo": self.lodger}, X_Our_Home="0")[0], 403)
        self.assertEqual(self.ask("/api/sign-in", {"demo": self.lodger}, Content_Type="text/plain")[0], 403)
        code, h, _ = self.ask("/api/sign-in", {"demo": self.lodger}); c = h["Set-Cookie"]
        self.assertEqual(code, 200); self.assertIn("HttpOnly", c); self.assertIn("SameSite=Strict", c); c = c.split(";")[0]
        self.assertEqual(self.ask("/api/state", Cookie=c)[0], 200); self.assertEqual(self.ask("/api/people", Cookie=c)[0], 403)
        self.assertEqual(self.ask("/api/do", {"do": "light", "id": "arc", "on": True}, Cookie=c)[0], 404)
        self.ask("/api/sign-out", {}, Cookie=c); self.assertEqual(self.ask("/api/state", Cookie=c)[0], 401)

    def test_pages(self):
        for p in ("/", "/app.js", "/plan.js", "/live.js", "/shows.js", "/app.css", "/icon.svg", "/live/world.js", "/live/house.js", "/live/trace.js", "/live/tree.js", "/live/fine.js", "/live/grass.js", "/vendor/three.module.js", "/vendor/three-mesh-bvh.js", "/models/vase.glb", "/textures/oak.webp"):
            code, h, _ = self.ask(p); self.assertEqual(code, 200); self.assertIn("default-src 'self'", h["Content-Security-Policy"]); self.assertNotIn("unsafe", h["Content-Security-Policy"])
        for p in ("/live/", "/files.json", "/CREDITS.md", "/../home.json", "/models/../../home.json"):
            self.assertIn(self.ask(p)[0], (401, 404), p)

    def test_a_file_is_fetched_once(self):
        sign = self.ask("/textures/oak.webp")[1]["ETag"]
        self.assertTrue(sign)
        self.assertEqual(self.ask("/textures/oak.webp", **{"If-None-Match": sign})[0], 304)


class NoRealHome(unittest.TestCase):
    def test_the_demo_cannot_reach_out(self):
        """Only link.py and mcpline.py can open a connection, and the demo never loads them."""
        run = "import sys, tempfile; sys.path.insert(0, '.'); from ourhome.house import make; make('home.json', tempfile.mkdtemp()); assert not {'ourhome.link', 'ourhome.mcpline', 'ourhome.real', 'ourhome.draft', 'urllib.request'} & set(sys.modules)"
        self.assertEqual(subprocess.run([sys.executable, "-c", run], cwd=ROOT).returncode, 0)
        for f in (ROOT / "ourhome").glob("*.py"):
            if f.name in ("link.py", "mcpline.py"): continue
            for w in ("http.client", "urllib", "socket", "requests", "subprocess", "aiohttp"): self.assertNotIn(w, f.read_text(), f.name)
        for f in (ROOT / "web").rglob("*"):
            if f.suffix not in (".js", ".html", ".css", ".svg") or "vendor" in f.parts: continue
            text = f.read_text().replace("http://www.w3.org/2000/svg", "")
            for w in ("http://", "https://", "WebSocket", "EventSource", "sendBeacon", " eval(", 'style="'): self.assertNotIn(w, text, f.name)

    def test_nobody_has_changed_what_came_from_others(self):
        """three.js, the furniture and the materials are the very files that were checked when they were taken in."""
        known = json.loads((ROOT / "web/files.json").read_text())
        found = {str(f.relative_to(ROOT / "web")): hashlib.sha256(f.read_bytes()).hexdigest() for d in ("vendor", "models", "textures") for f in (ROOT / "web" / d).rglob("*") if f.is_file()}
        self.assertEqual(found, known)


if __name__ == "__main__":
    unittest.main()
