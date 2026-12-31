"""Only the invented server in test_real."""
import json
import threading
import unittest
from datetime import datetime, timezone

from test_real import Base
from ourhome.home import Wrong


def garden(h):
    h["watering"] = [dict(id="bed", name="Roses", room="hall", minutes=1, valve="switch.roses", moisture="sensor.roses",
                          limit="script", script="script.roses", automation="automation.guard"),
                     dict(id="grass", name="Secret lawn", room="lounge", minutes=3, valve="switch.lawn", moisture="sensor.lawn",
                          limit="rainmachine", automation="automation.lawn")]


class Water(Base):
    def setUp(self):
        super().setUp()
        self.f.s.update({"switch.roses": ("off", {}), "switch.lawn": ("off", {}), "script.roses": ("off", {}),
                         "automation.guard": ("on", {}), "automation.lawn": ("on", {}), "sensor.roses": ("33.4", {"unit_of_measurement": "%"}),
                         "sensor.lawn": ("66", {"unit_of_measurement": "%"}), "weather.home": ("sunny", {"temperature": 45, "temperature_unit": "°F"})})
        self.start = dict(do="water", id="bed", on=True)
        self.stop = dict(do="water", id="bed", on=False)

    def zone(self):
        return self.app.state(self.owner)["watering"][0]

    def test_script_and_extra_stop(self):
        self.make(garden)
        self.assertEqual(self.zone()["moisture"], 33.4)
        self.do(**self.start)
        self.no(409, **self.start)
        self.no(409, do="water", id="grass", on=True)
        self.assertEqual(self.f.done(), [("/api/services/script/turn_on", dict(entity_id="script.roses", variables=dict(minutes=1)))])
        self.assertFalse(self.zone()["on"])
        self.f.s["switch.roses"] = ("on", {})
        since = int(self.house.clock())
        rows = self.f.rows
        self.f.rows = lambda: [dict(r, last_changed=datetime.fromtimestamp(since, timezone.utc).isoformat()) for r in rows()]
        self.t = 5
        self.house.poll()
        z = self.zone()
        self.assertTrue(z["on"])
        self.assertEqual(z["since"], since)
        self.assertAlmostEqual(z["left"], 55, delta=1)
        self.t = 61
        self.house.poll()
        self.assertTrue(self.zone()["overdue"])
        done = threading.Event()
        close = self.house.water.close
        def finish(*args):
            close(*args)
            done.set()
        self.house.water.close = finish
        self.house.water.close_due()
        self.assertTrue(done.wait(3))
        self.assertEqual(self.f.done()[-1], ("/api/services/switch/turn_off", dict(entity_id="switch.roses")))
        self.f.s["switch.roses"] = ("off", {})
        self.house.poll()
        self.assertIsNone(self.zone()["end"])

    def test_safety_stop_among_the_automations(self):
        """The owner's list of automations must not switch off what closes a forgotten valve."""
        self.make(lambda h: (garden(h), h["allow"].update(automations=True)))
        row = next(q for q in self.app.state(self.owner)["autos"] if "water" in q["warn"])
        self.no(403, do="automation", id=row["id"], act="turn_off", confirm=True)
        self.assertEqual(self.f.done(), [])
        self.do(do="automation", id=row["id"], act="turn_on", confirm=True)

    def test_device_and_stop(self):
        self.make(garden)
        self.do(do="water", id="grass", on=True)
        self.f.s["automation.lawn"] = ("off", {})
        self.f.s["switch.lawn"] = ("unavailable", {})
        self.f.s["weather.home"] = ("rainy", {})
        self.house.poll()
        self.do(do="water", id="grass", on=False)
        self.assertEqual(self.f.done(), [("/api/services/rainmachine/start_zone", dict(entity_id="switch.lawn", zone_run_time=180)),
                                         ("/api/services/switch/turn_off", dict(entity_id="switch.lawn"))])

    def test_rights(self):
        self.make(garden)
        self.no(403, self.guest, **self.start)
        self.people.access(self.guest, ["hall"], ["garden"])
        self.no(404, self.guest, do="water", id="grass", on=False)
        s = json.dumps(self.app.state(self.guest))
        for word in ("Secret lawn", "switch.", "sensor.", "automation.", "script.", self.f.url, "a-secret-key"):
            self.assertNotIn(word, s)
        self.do(self.guest, **self.start)
        self.home.allow["change"] = False
        for action in (self.start, self.stop):
            self.no(403, **action)
        self.assertEqual(len(self.f.done()), 1)

    def test_guards(self):
        self.make(garden)
        for e, state in (("automation.guard", "off"), ("automation.guard", []), ("script.roses", "on"),
                         ("switch.lawn", "unknown"), ("switch.lawn", "on"), ("switch.roses", "on")):
            old = self.f.s[e]
            self.f.s[e] = state, {}
            self.house.poll()
            self.no(409, **self.start)
            self.f.s[e] = old
        del self.f.s["automation.guard"]
        self.house.poll()
        self.no(409, **self.start)
        self.assertFalse(self.f.done())
        self.do(**self.stop)
        self.assertEqual(self.f.done(), [("/api/services/switch/turn_off", dict(entity_id="switch.roses"))])

    def test_weather(self):
        self.make(garden)
        for state, unit, temp in (("rainy", "°C", 20), ("lightning-rainy", None, None), ("sunny", "°F", 32),
                                  ("clear-night", "K", 272), ("cloudy", "°C", -1)):
            self.f.s["weather.home"] = state, dict(temperature=temp, temperature_unit=unit)
            self.house.poll()
            self.no(409, **self.start)
        self.assertFalse(self.f.done())

    def test_contact_and_bad_data(self):
        self.make(garden)
        self.f.s["switch.roses"] = [], None
        self.f.s["sensor.roses"] = "9" * 2000, {"unit_of_measurement": "%"}
        self.f.s["weather.home"] = [], {"temperature": [], "temperature_unit": []}
        self.house.poll()
        self.assertIsNone(self.zone()["on"])
        self.assertIsNone(self.zone()["moisture"])
        self.no(409, **self.start)
        self.f.s["switch.roses"] = "off", {}
        self.house.poll()
        self.f.says = 500
        self.no(502, **self.start)
        self.house.poll()
        self.assertIsNone(self.zone()["on"])
        self.no(409, **self.stop)

    def test_only_fixed_calls(self):
        self.make(garden)
        self.no(400, **self.start, minutes=50)
        self.no(400, do="water", id="bed", on=1)
        for e, v in (("script.elsewhere", 1), ("script.roses", 60)):
            self.assertRaises(PermissionError, self.house.link.do, "script", "turn_on", e, variables={"minutes": v})
        self.assertRaises(PermissionError, self.house.link.do, "rainmachine", "start_zone", "switch.roses", zone_run_time=60)
        self.assertFalse(self.f.done())

    def test_no_limit(self):
        def bad(h):
            garden(h)
            for key in ("limit", "script", "automation"):
                del h["watering"][0][key]
        self.make(bad)
        self.assertIn("Look only", self.zone()["wait"])
        self.no(403, **self.start)
        self.no(403, **self.stop)

    def test_shared_switch(self):
        def bad(h):
            garden(h)
            h["watering"][1]["valve"] = "switch.roses"
        self.assertRaises(Wrong, self.make, bad)

    def test_independent_zones(self):
        def independent(h):
            garden(h)
            h["watering_one"] = False
        self.make(independent)
        self.do(**self.start)
        self.do(do="water", id="grass", on=True)
        self.assertEqual(len(self.f.done()), 2)

    def test_slow_start(self):
        self.make(garden)
        entered, release = threading.Event(), threading.Event()
        send = self.house.link.do
        def slow(*args, **kwargs):
            entered.set()
            release.wait(4)
            return send(*args, **kwargs)
        self.house.link.do = slow
        worker = threading.Thread(target=self.do, kwargs=self.start)
        worker.start()
        try:
            self.assertTrue(entered.wait(2))
            self.assertIsNotNone(self.zone()["end"])
            self.no(409, do="water", id="grass", on=True)
            self.assertFalse(self.f.done())
        finally:
            release.set()
            worker.join(5)
        self.assertEqual(len(self.f.done()), 1)

    def test_start_not_confirmed(self):
        self.make(garden)
        self.do(**self.start)
        self.t = 18
        self.house.poll()
        self.assertIn("unconfirmed", self.zone()["warning"])
        self.assertFalse(self.zone()["on"])
        self.assertRaises(PermissionError, self.house.link.do, "switch", "turn_on", "switch.roses")

    def test_wet_during_run(self):
        self.make(garden)
        self.do(**self.start)
        self.f.s["switch.roses"] = "on", {}
        self.f.s["weather.home"] = "pouring", {}
        self.house.poll()
        self.assertTrue(self.house.water.runs["bed"]["stop"])
        self.assertIsNone(self.zone()["since"])
        self.f.says = 500
        self.house.water.close("bed", self.house.water.runs["bed"])
        self.assertIn("Stop failed", self.zone()["warning"])


class Both(unittest.TestCase):
    def test_automations_do_not_loosen_the_watering(self):
        """Both parts keep a list of what the connection may do. Neither may wipe or widen the other's."""
        from ourhome.link import Link
        for turned in (False, True):
            q = Link("http://127.0.0.1:1", "k")
            steps = [lambda: q.automations(True), lambda: q.watering({"switch.v"}, [dict(limit="script", script="script.w", minutes=10, valve="switch.v")])]
            for f in steps[::-1] if turned else steps:
                f()
            for yes in (("automation", "trigger", "automation.a", {}), ("script", "turn_on", "script.w", {"variables": {"minutes": 10}}), ("switch", "turn_off", "switch.v", {})):
                self.assertTrue(q.permits(*yes), yes)
            for no in (("switch", "turn_on", "switch.v", {}), ("script", "turn_on", "script.other", {}), ("script", "turn_on", "script.w", {"variables": {"minutes": 99}}), ("automation", "reload", "automation.a", {})):
                self.assertFalse(q.permits(*no), no)
