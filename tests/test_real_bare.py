"""A home with ordinary devices: no privacy switch, no soil sensor, no beam in the gate, nothing placed in the drawing."""
import copy
import json
import tempfile
import unittest

from test_real import Base, FILE as HOME
from ourhome.home import mistakes
from ourhome.house import make


def bare(h):
    room = h["floors"][0]["rooms"][0]["id"]
    h["cameras"] = [dict(id="eye", name="Eye", room=room, camera="camera.eye")]
    h["doorbells"] = [dict(id="ding", name="Ding", room=room, camera="camera.ding", bell="event.ding")]
    h["gate"] = dict(id="gate", name="Gate", room=room, gate="cover.gate")
    h["sun_roof"] = dict(id="awning", name="Awning", room=room, entity="cover.awning")
    h["watering"] = [dict(id="bed", name="Bed", room=room, valve="switch.bed", minutes=5)]
    h["mower"] = dict(id="mow", name="Mower", room=room, mower="lawn_mower.m", dock=[1, 1, 0])
    h["vacuum"] = dict(id="vac", name="Vacuum", room=room, vacuum="vacuum.v", dock=[1, 1, 0])
    h["ventilation"] = dict(id="vent", name="Air", room=room, fan="fan.f", watts=50)


class Bare(Base):
    def setUp(self):
        super().setUp()
        self.f.s.update({"camera.eye": ("idle", {}), "camera.ding": ("idle", {}), "event.ding": ("2025-01-01T00:00:00+00:00", {}), "cover.gate": ("closed", {}), "cover.awning": ("closed", {}),
                         "switch.bed": ("off", {}), "lawn_mower.m": ("docked", {}), "vacuum.v": ("docked", {}), "fan.f": ("on", {"percentage": 55})})

    def test_shown_without_the_extras(self):
        self.make(bare)
        s = self.app.state(self.owner)
        self.assertEqual([(c["state"], c["can_hide"]) for c in s["cameras"]], [("on", False)])
        self.assertTrue(s["bells"])
        self.assertEqual((s["gate"]["state"], s["gate"]["blocked"]), ("closed", None))
        self.assertIsNone(s["watering"][0]["moisture"])
        self.assertIsNone(s["vacuum"]["bin"])
        self.assertIsNone(s["air"]["filter"])
        self.assertNotIn("pretend", json.dumps(s))
        self.assertNotIn("pretend", json.dumps(list(self.house.names)))
        self.no(400, do="camera", id="eye", private=True)
        self.no(403, do="water", id="bed", on=True)

    def test_the_demo_shows_it_too(self):
        with tempfile.TemporaryDirectory() as d:
            h = copy.deepcopy(HOME); bare(h)
            h["demo_people"] = [dict(name="Pat", owner=True, note="x", rooms=[], rights=[])]
            p = d + "/home.json"
            with open(p, "w") as f: json.dump(h, f)
            app, shown = make(p, d)
            s = app.state(shown[0][0])
            self.assertEqual(len(s["cameras"]), 1)
            self.assertEqual(s["gate"]["state"], "closed")

    def test_one_list_is_enough(self):
        def one(h):
            h["board"] = {"shopping": "todo.shop"}
            room = h["floors"][0]["rooms"][0]["id"]
            h["car"] = dict(id="car", name="Car", room=room, plugged="binary_sensor.plug", battery="sensor.car", power="sensor.carpower", mode="select.car", watts=7000, size_kwh=60)
            h["media"] = [dict(id="tv", name="TV", room=room, media="media_player.tv", kind="tv")]
        self.f.s.update({"todo.shop": ("0", {"supported_features": 15}), "binary_sensor.plug": ("off", {}), "sensor.car": ("50", {"unit_of_measurement": "%"}), "sensor.carpower": ("0", {"unit_of_measurement": "W"}),
                         "select.car": ("off", {"options": ["off", "now"]}), "media_player.tv": ("off", {})})
        self.make(one)
        s = self.app.state(self.owner)
        self.assertEqual(s["board"]["lists"], ["shopping"])
        self.assertEqual((s["car"]["limit"], s["car"]["ready"], s["car"]["mode"]), (None, None, "off"))
        self.no(409, do="car", limit=80)

    def test_somebody_can_come_in_to_a_preview(self):
        for people in (None, [], [dict(name="Kim", rooms=["gone"], rights=["heating", "old"])], [dict(name="Fern", owner=True)]):
            with tempfile.TemporaryDirectory() as d:
                h = copy.deepcopy(HOME)
                if people is not None: h["demo_people"] = people
                with open(d + "/home.json", "w") as f: json.dump(h, f)
                app, shown = make(d + "/home.json", d)
                self.assertTrue(app.people.person(shown[0][0])["owner"])
                for who, *_ in shown: app.state(who)
        h = copy.deepcopy(HOME); del h["floors"][0]["name"]; h["demo_people"] = [dict(note="x")]
        self.assertTrue(any("no name" in m for m in mistakes(h)) and any("demo_people" in m for m in mistakes(h)))

    def test_watering_mistakes_are_told(self):
        for more, word in ((dict(limit="skript"), "limit must be"), (dict(limit="script", automation="automation.a"), "script must be"), (dict(limit="rainmachine"), "automation must be"),
                           (dict(limit="rainmachine", automation="automation.a", minutes=90), "60 minutes"), (dict(moisture="switch.no"), "moisture")):
            h = copy.deepcopy(HOME); bare(h); h["watering"][0].update(more)
            self.assertTrue(any(word in m for m in mistakes(h)), (more, mistakes(h)))


if __name__ == "__main__":
    unittest.main()
