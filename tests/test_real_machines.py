"""Only the invented Home Assistant in test_real."""
import json

from test_real import Base, KEY
from ourhome.home import Wrong


def devices(h):
    h.update(pool=dict(id="pool", name="Swimming pool", room="lounge", water="sensor.water", pump="switch.pump", heater="climate.water",
                       cover="cover.pool", heat_watts=2000, pump_watts=300, m3=55),
             mower=dict(id="cut", name="Grass cutter", room="lounge", mower="lawn_mower.cut", battery="sensor.cut", dock=[1, 2, 90]),
             vacuum=dict(id="clean", name="Cleaner", room="lounge", vacuum="vacuum.floor", battery="sensor.clean", bin="sensor.bin", dock=[1, 1, 180]),
             ventilation=dict(id="vent", name="Extractor", room="lounge", fan="fan.house", filter="sensor.filter", watts=140),
             air=[dict(room="hall", co2="sensor.hall_air"), dict(room="lounge", co2="sensor.air")],
             watering=[dict(id="beds", name="Rose bed", room="lounge", valve="switch.bed", moisture="sensor.soil", minutes=15)])


class Machines(Base):
    def setUp(self):
        super().setUp()
        self.f.s.update({"sensor.water": ("77", {"unit_of_measurement": "°F"}), "switch.pump": ("on", {}),
                         "climate.water": ("heat", {"temperature": 27, "hvac_action": "heating"}), "cover.pool": ("open", {"current_position": 63}),
                         "lawn_mower.cut": ("mowing", {}), "vacuum.floor": ("docked", {}), "fan.house": ("on", {"percentage": 55}),
                         "sensor.hall_air": ("500", {"unit_of_measurement": "ppm"}), "sensor.air": ("1210", {"unit_of_measurement": "ppm"}),
                         "switch.bed": ("on", {})})
        for key, v in zip(("cut", "clean", "bin", "filter", "soil"), (77, 89, 60, 35, 0)):
            self.f.s["sensor." + key] = (str(v), {"unit_of_measurement": "%"})

    def test_readings(self):
        s = self.make(devices).state(self.owner)
        self.assertEqual(set(self.f.s) - self.house.names.keys(), {"sensor.not_in_the_file"})
        p = s["pool"]
        self.assertEqual((p["water"], p["want"], p["mode"], p["heating"], p["pump"], p["state"], p["cover"]), (25, 27, "on", True, True, "open", .63))
        self.assertEqual((s["mower"]["battery"], s["vacuum"]["bin"], s["vacuum"]["battery"]), (77, 60, 89))
        a = s["air"]
        self.assertEqual((a["level"], a["percentage"], a["filter"], a["rooms"][1]["co2"]), ("normal", 55, 35, 1210))
        z = s["watering"][0]
        self.assertEqual((z["on"], z["left"], z["moisture"]), (True, None, 0))
        for m, v, expected in (("mowing", "cleaning", "working"), ("paused", "paused", "paused"), ("docked", "docked", "docked"),
                               ("returning", "returning", "returning"), ("error", "error", "error")):
            self.f.s.update({"lawn_mower.cut": (m, {}), "vacuum.floor": (v, {})})
            self.house.poll()
            for k in ("mower", "vacuum"):
                r = self.app.state(self.owner)[k]
                self.assertEqual((r["state"], r["track"], r["trail"]), (expected, [], []))
        self.assertFalse(self.f.done())

    def test_services(self):
        self.make(devices)
        for name, act, data, entity, service, args in (
                ("pool", "heat", dict(value="on"), "climate.water", "set_hvac_mode", dict(hvac_mode="heat")),
                ("pool", "heat", dict(value="off"), "climate.water", "set_hvac_mode", dict(hvac_mode="off")),
                ("pool", "want", dict(value=25.5), "climate.water", "set_temperature", dict(temperature=25.5)),
                ("pool", "pump", dict(on=True), "switch.pump", "turn_on", {}),
                ("pool", "pump", dict(on=False), "switch.pump", "turn_off", {}),
                ("pool", "cover", dict(open=True), "cover.pool", "open_cover", {}),
                ("pool", "cover", dict(open=False, confirm=True), "cover.pool", "close_cover", {}),
                ("pool", "stop", {}, "cover.pool", "stop_cover", {}),
                ("mower", "start", {}, "lawn_mower.cut", "start_mowing", {}),
                ("mower", "pause", {}, "lawn_mower.cut", "pause", {}),
                ("mower", "dock", {}, "lawn_mower.cut", "dock", {}),
                ("vacuum", "start", {}, "vacuum.floor", "start", {}),
                ("vacuum", "pause", {}, "vacuum.floor", "pause", {}),
                ("vacuum", "dock", {}, "vacuum.floor", "return_to_base", {}),
                ("air", "level", dict(value="low"), "fan.house", "set_percentage", dict(percentage=30)),
                ("air", "level", dict(value="normal"), "fan.house", "set_percentage", dict(percentage=55)),
                ("air", "level", dict(value="high"), "fan.house", "set_percentage", dict(percentage=100)),
                ("air", "level", dict(value="off"), "fan.house", "turn_off", {})):
            self.do(do="machine", name=name, act=act, **data)
            self.assertEqual(self.f.done(), [(f"/api/services/{entity.split('.')[0]}/{service}", dict(entity_id=entity, **args))])
            self.f.asked.clear()

    def test_guests(self):
        self.make(devices)
        self.assertFalse({"pool", "mower", "air", "vacuum", "watering"} & self.app.state(self.guest).keys())
        self.no(403, self.guest, do="machine", name="air", act="level", value="high")
        self.people.access(self.guest, ["hall"], ["machines", "garden"])
        s = self.app.state(self.guest)
        self.assertEqual(s["air"]["rooms"], [dict(id="hall", name="Hall", co2=500)])
        for text in ("1210", "Lounge", "Extractor", "Swimming pool", "Grass cutter", "Cleaner", "Rose bed", "sensor.", "fan.", KEY, "127.0.0.1"):
            self.assertNotIn(text, json.dumps(s))
        for name in ("air", "vacuum", "pool", "mower"):
            self.no(404, self.guest, do="machine", name=name, act="start")
        self.people.access(self.guest, ["lounge"], ["machines"])
        self.no(404, self.guest, do="machine", name="vacuum", act="start")
        self.assertFalse(self.f.done())
        self.do(self.guest, do="machine", name="pool", act="pump", on=False)
        self.assertEqual(len(self.f.done()), 1)

    def test_look_only(self):
        self.make(lambda h: (devices(h), h.update(allow={})))
        for name, act in (("air", "level"), ("mower", "dock"), ("vacuum", "pause"), ("pool", "cover")):
            self.no(403, do="machine", name=name, act=act)
        self.assertFalse(self.f.done())

    def test_water_and_cover(self):
        self.make(devices)
        for on in (True, False):
            self.no(403, do="water", id="beds", on=on)
        for data in (dict(open=False), dict(open=False, confirm=1), dict(open=0, confirm=True), dict(open=False, auto=True)):
            self.no(400, do="machine", name="pool", act="cover", **data)
        for kind in ("gate", "door", "garage", ["gate"]):
            self.f.s["cover.pool"] = ("open", {"device_class": kind})
            self.house.poll()
            self.no(403, do="machine", name="pool", act="cover", open=False, confirm=True)
        self.assertFalse(self.f.done())

    def test_no_second_control(self):
        with self.assertRaises(Wrong):
            self.make(lambda h: (devices(h), h["pool"].update(cover="cover.shade")))

    def test_no_contact(self):
        self.make(devices)
        self.f.says = 500
        self.no(502, do="machine", name="mower", act="dock")
        self.house.poll()
        for seconds in (0, 21):
            self.t = seconds
            s = self.app.state(self.owner)
            for v in (s["pool"]["water"], s["pool"]["pump"], s["pool"]["cover"], s["mower"]["state"], s["vacuum"]["battery"],
                      s["air"]["rooms"][0]["co2"], s["air"]["percentage"], s["watering"][0]["on"]):
                self.assertIsNone(v)
            self.no(409, do="machine", name="pool", act="pump", on=True)

    def test_odd_data(self):
        self.f.s.update({"cover.pool": ("opening", {"current_position": 110}), "sensor.air": ("600", {"unit_of_measurement": "%"}),
                         "climate.water": ("heat", {"temperature": [], "hvac_action": []}), "sensor.water": ("22", {"unit_of_measurement": ["°C"]}),
                         "lawn_mower.cut": (["mowing"], None), "vacuum.floor": ("private" * 2000, {}), "fan.house": ("on", {"percentage": "NaN"}),
                         "switch.bed": ("unknown", {}), "sensor.bin": ("102", {"unit_of_measurement": "%"})})
        s = self.make(devices).state(self.owner)
        self.assertNotIn("private", json.dumps(s))
        for v in (s["pool"]["cover"], s["pool"]["want"], s["pool"]["water"], s["pool"]["heating"], s["air"]["rooms"][1]["co2"],
                  s["air"]["percentage"], s["mower"]["state"], s["vacuum"]["state"], s["vacuum"]["bin"], s["watering"][0]["on"]):
            self.assertIsNone(v)
        for name, act, data in (("pool", "want", dict(value=33)), ("pool", "pump", dict(on=1)), ("pool", "heat", dict(value="sun")),
                                ("air", "level", dict(value=[])), ("vacuum", "start", dict(rooms=["hall"])), ("mower", "plan", {})):
            self.no(400, do="machine", name=name, act=act, **data)
        self.assertFalse(self.f.done())

    def test_fahrenheit(self):
        self.f.unit = "°F"
        self.f.s["climate.water"] = ("heat", {"temperature": 77})
        self.assertEqual(self.make(devices).state(self.owner)["pool"]["want"], 25)
        self.do(do="machine", name="pool", act="want", value=26)
        self.assertEqual(self.f.done()[0][1], dict(entity_id="climate.water", temperature=78.8))

    def test_air_without_a_fan(self):
        self.make(lambda h: (devices(h), h.pop("ventilation")))
        a = self.app.state(self.owner)["air"]
        self.assertFalse(a["fan"])
        self.assertEqual(a["rooms"][0]["co2"], 500)
        self.no(404, do="machine", name="air", act="level", value="low")

    def test_all_lawns_and_the_dock(self):
        def lawn(h):
            devices(h)
            h["floors"][0]["rooms"][0]["kind"] = "lawn"
        self.make(lawn)
        for room in ("hall", "lounge"):
            self.people.access(self.guest, [room], ["machines"])
            self.assertNotIn("mower", self.app.state(self.guest))
            self.no(404, self.guest, do="machine", name="mower", act="start")

    def test_send_after_both_locks_are_free(self):
        self.make(devices)
        send = self.house.link.do

        def check(*args, **kwargs):
            self.assertFalse(self.app.mu._is_owned())
            self.assertFalse(self.house.lock._is_owned())
            return send(*args, **kwargs)

        self.house.link.do = check
        self.do(do="machine", name="mower", act="dock")
