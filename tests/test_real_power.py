"""Invented readings and a local copy of the service calls."""
import json
from datetime import datetime, timezone

from test_real import Base, KEY
from ourhome.home import mistakes


def devices(d):
    d["energy"].update(solar=dict(power="sensor.sun", peak=4000), grid="sensor.grid", sell=.1,
                       strings=[dict(name="West", power="sensor.west", panels=4, peak=1800)],
                       machines=[dict(id="washer", name="Washer", room="lounge", power="sensor.wash", appliance=True)])
    d["car"] = dict(id="ev", name="Electric car", room="lounge", watts=7400, size_kwh=60, battery="sensor.battery",
                    plugged="binary_sensor.plug", power="sensor.charge", mode="select.ev", limit="number.ev",
                    ready="time.ev", mode_names=dict(off="Stop", ready="Timed", sun="Green", now="Boost"))


class Power(Base):
    def setUp(self):
        super().setUp()
        self.f.s.update({"sensor.grid": ("-1", {"unit_of_measurement": "kW"}), "sensor.sun": ("2200", {}),
                         "sensor.west": ("900", {}), "sensor.wash": ("0", {}), "sensor.battery": ("63", {}),
                         "binary_sensor.plug": ("on", {}), "sensor.charge": ("0.4", {"unit_of_measurement": "kW"}),
                         "select.ev": ("Timed", {"options": ["Timed", "Stop", "Boost", "secret"]}),
                         "number.ev": ("80", {"min": 30, "max": 95, "step": 2.5}), "time.ev": ("08:30:00", {})})

    def look(self, seconds=3):
        self.t += seconds
        self.house.poll()
        self.app.look()
        return self.app.state(self.owner)

    def test_readings_and_history(self):
        self.t = 12 * 3600 - datetime.now(timezone.utc).timestamp() % 86400
        def row(e, hour, v):
            at = datetime.now(timezone.utc).replace(hour=hour, minute=0, second=0, microsecond=0)
            return dict(entity_id=e, last_changed=at.isoformat(), state=v)
        self.f.history = [[row("sensor.grid", 9, "2"), row("sensor.grid", 10, "-1")],
                          [row("sensor.sun", 9, "1000")], [row("sensor.west", 10, "500")]]
        s = self.make(devices).state(self.owner)
        self.assertEqual(mistakes(self.home.data), [])
        e, c = s["energy"], s["car"]
        self.assertEqual((e["now"], e["solar"], e["grid"], e["made"], e["bought"], e["sold"], e["cost"]), (1200, 2200, -1000, 3, 2, 2, .4))
        self.assertEqual((e["strings"][0]["now"], e["strings"][0]["today"]), (900, 1))
        self.assertEqual(self.app.curves(self.owner)["solar"][-2:], [1000, 2200])
        self.assertFalse({"month", "expect", "tomorrow"} & e.keys())
        self.assertEqual((c["battery"], c["plugged"], c["watts"], c["limit"], c["mode"], c["ready"]), (63, True, 400, 80, "ready", "08:30"))
        self.assertEqual(c["modes"], ["off", "ready", "now"])
        self.f.s["sensor.grid"] = ("3.6", {"unit_of_measurement": "kW"})
        self.look(10)
        self.assertEqual(self.look(10)["energy"]["bought"], 2.01)

    def test_no_grid(self):
        def roof(d):
            devices(d)
            del d["energy"]["grid"]
        e = self.make(roof).state(self.owner)["energy"]
        self.assertIsNone(e["cost"])
        self.assertIsNone(e["made"])
        self.assertFalse({"grid", "bought", "sold", "own", "flow"} & e.keys())

    def test_commands(self):
        self.make(devices)
        for choice in (dict(mode="sun"), dict(mode="Boost"), dict(ready="25:00"), dict(limit=81), dict(limit=100), dict(limit=True)):
            self.no(400, do="car", **choice)
        self.do(do="car", mode="now")
        self.do(do="car", limit=82.5)
        self.do(do="car", ready="07:15")
        self.assertEqual(self.f.done(), [
            ("/api/services/select/select_option", dict(entity_id="select.ev", option="Boost")),
            ("/api/services/number/set_value", dict(entity_id="number.ev", value=82.5)),
            ("/api/services/time/set_value", dict(entity_id="time.ev", time="07:15:00"))])
        self.f.says = 500
        self.no(502, do="car", mode="off")

    def test_guest(self):
        self.make(devices)
        self.no(403, self.guest, do="car", mode="now")
        self.people.access(self.guest, ["hall"], ["car", "energy", "machines"])
        self.no(404, self.guest, do="car", mode="now")
        s = self.app.state(self.guest)
        self.assertNotIn("car", s)
        self.assertNotIn("appliances", s)
        self.assertEqual(s["energy"]["machines"], [])
        self.people.access(self.guest, ["lounge"], ["car"])
        s = self.app.state(self.guest)
        self.assertNotIn("energy", s)
        self.assertNotIn("solar", self.app.curves(self.guest))
        for word in ("sensor.", "time.ev", "select.", "number.", "secret", "Timed", KEY, self.f.url):
            self.assertNotIn(word, json.dumps(s))
        self.do(self.guest, do="car", mode="now")

    def test_look_only(self):
        self.make(lambda d: (devices(d), d.update(allow={})))
        for choice in (dict(mode="now"), dict(ready="07:00"), dict(limit=85)):
            self.no(403, do="car", **choice)
        self.assertFalse(self.f.done())

    def test_appliance(self):
        self.make(devices)
        def status(w, seconds=3):
            self.f.s["sensor.wash"] = (w, {})
            return self.look(seconds)["appliances"][0]["status"]
        self.assertEqual(status("0"), "idle")
        self.assertEqual(status("35"), "running")
        self.assertIsNone(status("unavailable"))
        self.assertEqual(status("0"), "idle")
        status("50")
        self.assertEqual(status("0", 30), "idle")
        status("50")
        self.assertEqual(status("1"), "running")
        for _ in range(11): self.assertEqual(status("1", 10), "running")
        self.assertEqual(status("1", 10), "done")

    def test_a_failed_poll_breaks_a_cycle(self):
        self.f.s["sensor.wash"] = ("100", {})
        self.make(devices)
        self.f.says = 500
        self.assertIsNone(self.look()["appliances"][0]["status"])
        self.f.says = 200
        self.f.s["sensor.wash"] = ("0", {})
        self.assertEqual(self.look()["appliances"][0]["status"], "idle")

    def test_hour_and_midnight(self):
        self.make(devices)
        h = self.house
        start = h.local(h.last).replace(hour=22, minute=59, second=55, microsecond=0).timestamp()
        h.power.add(start, start + 10, {"sensor.grid": -3600})
        self.assertEqual([h.hours[i]["sold"] for i in (22, 23)], [18000, 18000])
        h.power.add(start + 3600, start + 3610, {"sensor.grid": 3600})
        self.assertEqual(h.hours, {0: {"bought": 18000, "sold": 0}})

    def test_lost_contact(self):
        self.make(devices)
        self.f.says = 500
        s = self.look(30)
        for k in ("grid", "solar", "now", "made", "bought", "sold"): self.assertIsNone(s["energy"][k])
        for k in ("battery", "limit", "mode", "ready", "watts", "plugged"): self.assertIsNone(s["car"][k])
        self.no(409, do="car", mode="now")

    def test_odd_answers(self):
        self.f.history = [42, [None], [{"entity_id": [], "state": 1}], [{"entity_id": "sensor.grid", "last_changed": []}]]
        self.f.s.update({"sensor.grid": ("5", {"unit_of_measurement": "kWh"}), "sensor.sun": ("inf", {}),
                         "sensor.west": ("1", {"unit_of_measurement": []}), "sensor.wash": ([], None),
                         "sensor.battery": (101, {}), "number.ev": ("80", {"step": [], "min": 5, "max": 95}),
                         "select.ev": (["Timed"], {"options": "Timed"}), "time.ev": ("1" * 5000, {})})
        s = self.make(devices).state(self.owner)
        self.assertIsNone(s["energy"]["solar"])
        self.assertIsNone(s["energy"]["grid"])
        self.assertIsNone(s["energy"]["strings"][0]["now"])
        self.assertIsNone(s["appliances"][0]["status"])
        self.assertEqual(s["car"]["modes"], [])
        self.assertIsNone(s["car"]["ready"])
        self.assertIsNone(s["car"]["battery"])
        self.no(400, do="car", limit=90)
        json.dumps(s, allow_nan=False)
