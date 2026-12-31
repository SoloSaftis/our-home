"""The connection to Home Assistant, against a small made-up one inside the test. No network outside this computer."""
import copy
import json
import re
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from ourhome.draft import draft
from ourhome.home import Home, mistakes
from ourhome.link import DOES, Link, NoContact, address, keep, kept
from ourhome.people import No, People
from ourhome.real import Real, fit, sun
from ourhome.server import App

KEY = "a-secret-key"
BOX = [[0, 0], [4, 0], [4, 3], [0, 3]]
FILE = {"name": "Birch Cottage", "time_zone": "Europe/London", "allow": {"change": True, "locks": True, "alarm": True}, "floors": [{"id": "ground", "name": "Ground", "rooms": [
    {"id": "hall", "name": "Hall", "kind": "hall", "shape": BOX, "openings": [{"id": "door", "name": "Front door", "entity": "binary_sensor.door"}]},
    {"id": "lounge", "name": "Lounge", "kind": "living", "shape": BOX, "lights": [{"id": "lamp", "name": "Lamp", "entity": "light.lamp", "at": [1, 1], "dim": True, "color": True}], "heating": {"entity": "climate.lounge", "at": [1, 1]}, "temperature": "sensor.lounge"}]}],
    "locks": [{"id": "front", "name": "Front lock", "entity": "lock.front", "room": "hall"}], "alarm": {"entity": "alarm_control_panel.home"}, "weather": {"entity": "weather.home"},
    "energy": {"power": "sensor.power", "price": .3, "currency": "£"}, "blinds": [{"id": "shade", "name": "Shade", "room": "lounge", "blind": "cover.shade"}], "safety": [{"id": "leak", "name": "Leak", "room": "hall", "kind": "water", "sensor": "binary_sensor.leak"}]}


class Fake:
    """What Home Assistant answers, and what it was asked to do."""
    def __init__(self):
        self.asked, self.says, self.unit, self.history = [], 200, "°C", []
        self.s = {"light.lamp": ("off", {}), "climate.lounge": ("heat", {"temperature": 20, "hvac_action": "idle"}), "sensor.lounge": ("20.5", {"unit_of_measurement": "°C"}), "binary_sensor.door": ("off", {}), "binary_sensor.leak": ("off", {}), "lock.front": ("locked", {}),
                  "alarm_control_panel.home": ("disarmed", {}), "sensor.power": ("1.2", {"unit_of_measurement": "kW"}), "cover.shade": ("open", {"device_class": "shade", "current_position": 100}), "weather.home": ("rainy", {"temperature": 50, "temperature_unit": "°F", "wind_speed": 36, "wind_speed_unit": "km/h"}), "sensor.not_in_the_file": ("private", {})}
        fake = self

        class Page(BaseHTTPRequestHandler):
            def log_message(self, *a): pass

            def answer(self, q, code=200):
                b = json.dumps(q).encode(); self.send_response(code); self.send_header("Content-Length", str(len(b)))
                if code == 302: self.send_header("Location", "http://127.0.0.1:1/")
                self.end_headers(); self.wfile.write(b)

            def do_GET(self):
                if self.headers["Authorization"] != "Bearer " + KEY: return self.answer({}, 401)
                if fake.says != 200: return self.answer({}, fake.says)
                if self.path == "/api/states": return self.answer(fake.rows())
                if self.path == "/api/config": return self.answer({"version": "1", "latitude": 51.5, "longitude": 0, "unit_system": {"temperature": fake.unit}})
                if self.path.startswith("/api/history/"): return self.answer(fake.history)
                self.answer({}, 404)

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if fake.says != 200: return self.answer({}, fake.says)
                fake.asked.append((self.path, body))
                if "get_forecasts" in self.path:
                    t = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
                    return self.answer({"service_response": {"weather.home": {"forecast": [{"datetime": (t + timedelta(hours=i)).isoformat(), "temperature": 50, "condition": "sunny", "precipitation": 0} for i in range(30)]}}})
                e = body["entity_id"]
                if self.path.endswith("light/turn_on"): fake.s[e] = ("on", {"brightness": body.get("brightness", 255)})
                if self.path.endswith("lock/unlock"): fake.s[e] = ("unlocked", {})
                self.answer([r for r in fake.rows() if r["entity_id"] == e])
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Page); threading.Thread(target=self.server.serve_forever, daemon=True).start(); self.url = f"http://127.0.0.1:{self.server.server_port}"

    def rows(self): return [{"entity_id": e, "state": s, "attributes": a} for e, (s, a) in self.s.items()]
    def done(self): return [q for q in self.asked if "get_forecasts" not in q[0]]
    def stop(self): self.server.shutdown(); self.server.server_close()


class Base(unittest.TestCase):
    def setUp(self): self.f = Fake(); self.addCleanup(self.f.stop); self.t = 0

    def make(self, change=None):
        import time
        data = copy.deepcopy(FILE)
        if change: change(data)
        self.home = Home(fit(data)[0]); clock = lambda: time.time() + self.t
        self.people = People(Path(tempfile.mkdtemp()) / "people.json", self.home); self.owner, self.guest = self.people.add("Sam", True), self.people.add("Lee")
        self.people.access(self.guest, ["hall"], [])
        self.house = Real(self.home, Link(self.f.url, KEY), clock); self.app = App(self.home, self.people, self.house, clock); return self.app

    def do(self, who=None, **body): return self.app.do(who or self.owner, body)
    def no(self, code, who=None, **body):
        with self.assertRaises(No) as e: self.do(who, **body)
        self.assertEqual(e.exception.code, code); return e.exception.text


class Line(Base):
    def test_where_the_key_may_go(self):
        for a, b in (("homeassistant.local:8123", "http://homeassistant.local:8123"), ("http://192.168.1.5:8123/", "http://192.168.1.5:8123"), ("https://home.example", "https://home.example"), ("http://[fd00::1]:8123", "http://[fd00::1]:8123")): self.assertEqual(address(a), b)
        for a in ("http://home.example", "http://8.8.8.8", "ftp://ha.local", "http://a:b@ha.local", "https://home.example/lovelace", "", "http://", "http://ha.local:x", "http://home.example?.local"): self.assertRaises(ValueError, address, a)

    def test_wrong_key_and_another_way(self):
        for code in (302, 307, 401, 500):
            self.f.says = code
            with self.assertRaises(NoContact) as e: Link(self.f.url, KEY).states()
            self.assertNotIn(KEY, str(e.exception))
        self.f.says = 200; self.assertRaises(NoContact, Link(self.f.url, "other").states); self.assertNotIn(KEY, repr(Link(self.f.url, KEY)))

    def test_only_these_things_can_be_done(self):
        l = Link(self.f.url, KEY)
        for d, a, e in (("homeassistant", "restart", "homeassistant.x"), ("lock", "open", "lock.front"), ("light", "turn_on", "switch.x"), ("light", "turn_on", ["light.a"]), ("light", "turn_on", "all"), ("shell_command", "x", "shell_command.x")): self.assertRaises(PermissionError, l.do, d, a, e)
        self.assertEqual(self.f.asked, []); self.assertFalse({d for d, _ in DOES} - {"light", "switch", "climate", "cover", "lock", "alarm_control_panel", "weather", "media_player", "select", "number", "time", "fan", "lawn_mower", "vacuum", "todo", "calendar"})

    def test_the_key_is_kept_from_others(self):
        d = Path(tempfile.mkdtemp()) / "my"; keep(d, self.f.url, KEY); self.assertEqual((d / "connection.json").stat().st_mode & 0o777, 0o600); self.assertEqual(kept(d).url, self.f.url)
        (d / "connection.json").chmod(0o644); self.assertRaises(NoContact, kept, d); self.assertRaises(NoContact, kept, d / "none")


class Home_(Base):
    def test_readings(self):
        s = self.make().state(self.owner); self.assertEqual((s["demo"], s["contact"], s["rooms"]["lounge"]["temp"], s["energy"]["now"], s["locks"][0]["state"]), (False, True, 20.5, 1200, "locked"))
        self.assertEqual((s["weather"]["word"], s["weather"]["temp"], s["weather"]["wind"], len(s["weather"]["hours"])), ("Rain", 10, 10, 12)); self.assertNotIn("shows", s); self.assertNotIn("media", s)

    def test_a_guest_sees_only_their_room(self):
        t = json.dumps(self.make().state(self.guest)); self.assertIn("Hall", t)
        for w in ("Lounge", "Lamp", "Front lock", "energy", "disarmed", "private", "light.", "sensor.", KEY, "latitude"): self.assertNotIn(w, t)
        self.no(404, self.guest, do="light", id="lamp", on=True); self.no(404, self.guest, do="blind", id="shade", shut=50); self.no(403, self.guest, do="lock", id="front", locked=False); self.assertEqual(self.f.done(), [])

    def test_doing(self):
        self.make(); self.do(do="light", id="lamp", on=True, bri=40); self.do(do="heat", room="lounge", target=21.5); self.do(do="blind", id="shade", shut=30); self.do(do="lock", id="front", locked=False); self.do(do="alarm", mode="armed_away")
        self.assertEqual(self.f.done(), [("/api/services/light/turn_on", {"entity_id": "light.lamp", "brightness": 102}), ("/api/services/climate/set_temperature", {"entity_id": "climate.lounge", "temperature": 21.5}), ("/api/services/cover/set_cover_position", {"entity_id": "cover.shade", "position": 70}),
                                             ("/api/services/lock/unlock", {"entity_id": "lock.front"}), ("/api/services/alarm_control_panel/alarm_arm_away", {"entity_id": "alarm_control_panel.home"})])
        s = self.app.state(self.owner); self.assertTrue(s["lights"]["lamp"]["on"]); self.assertEqual(s["locks"][0]["state"], "unlocked")

    def test_look_only(self):
        self.make(lambda d: d.pop("allow"))
        for b in (dict(do="light", id="lamp", on=True), dict(do="heat", room="lounge", target=21), dict(do="blind", id="shade", shut=0), dict(do="lock", id="front", locked=False), dict(do="alarm", mode="disarmed"), dict(do="all_off")): self.no(403, **b)
        self.make(lambda d: d.update(allow={"change": True})); self.no(403, do="lock", id="front", locked=False); self.no(403, do="alarm", mode="disarmed"); self.assertEqual(self.f.done(), [])

    def test_nothing_is_made_up(self):
        self.make(); self.no(400, do="warning", act="try", id="leak"); self.no(400, do="show", room="lounge", show="fire"); self.no(404, do="machine", name="pool", act="heat", value="on"); self.no(404, do="media", act="play", id="tv")
        self.assertFalse(self.app.state(self.owner)["safety"][0]["warn"]); self.f.s["binary_sensor.leak"] = ("on", {}); self.house.poll(); self.app.look(); self.assertTrue(self.app.state(self.owner)["safety"][0]["warn"])
        self.do(do="warning", act="seen", id="leak"); self.assertTrue(self.app.state(self.owner)["safety"][0]["seen"]); self.f.s["binary_sensor.leak"] = ("unavailable", {}); self.house.poll(); self.app.look(); self.assertTrue(self.app.state(self.owner)["safety"][0]["lost"])

    def test_no_contact(self):
        self.make(); self.f.says = 500; self.t = 60; self.house.poll(); self.app.look(); s = self.app.state(self.owner)
        self.assertEqual((s["contact"], s["rooms"]["lounge"]["temp"], s["locks"][0]["state"], s["alarm"], s["lights"]["lamp"]["on"], s["energy"]["now"]), (False, None, None, None, None, None)); self.assertNotIn("weather", s)
        self.no(409, do="light", id="lamp", on=True); n = len(self.app.events)
        self.f.says = 200; self.f.s["lock.front"] = ("unlocked", {}); self.house.poll(); self.app.look(); self.assertEqual([e["text"] for e in list(self.app.events)[n:]], ["Front lock unlocked"], "only what is different after the silence")

    def test_home_assistant_says_no(self):
        self.make(); self.f.says = 500; self.assertIn("said no", self.no(502, do="light", id="lamp", on=True))

    def test_an_alarm_with_a_code(self):
        self.f.s["alarm_control_panel.home"] = ("disarmed", {"code_format": "number", "code_arm_required": False}); self.make(); self.do(do="alarm", mode="armed_home"); self.assertIn("code", self.no(409, do="alarm", mode="disarmed")); self.assertEqual(len(self.f.done()), 1)

    def test_fahrenheit(self):
        self.f.unit = "°F"; self.f.s["climate.lounge"] = ("heat", {"temperature": 68}); self.f.s["sensor.lounge"] = ("68", {"unit_of_measurement": "°F"}); s = self.make().state(self.owner)["rooms"]["lounge"]; self.assertEqual((s["want"], s["temp"]), (20, 20))
        self.do(do="heat", room="lounge", target=21); self.assertEqual(self.f.done()[-1][1]["temperature"], 70)

    def test_doors_that_are_silent_are_not_closed(self):
        self.f.s["binary_sensor.door"] = ("unavailable", {}); r = self.make().state(self.owner)["rooms"]; self.assertEqual((r["hall"]["open"], r["hall"]["silent"], r["hall"]["watched"], r["lounge"]["watched"]), ([], ["Front door"], 1, 0))

    def test_a_heater_that_measures_the_room(self):
        self.f.s["climate.lounge"] = ("heat", {"temperature": 20, "current_temperature": 18.4}); self.make(lambda d: d["floors"][0]["rooms"][1].pop("temperature")); self.assertEqual(self.app.state(self.owner)["rooms"]["lounge"]["temp"], 18.4); self.assertEqual(self.app.curves(self.owner)["rooms"]["lounge"][-1], 18.4)

    def test_what_is_left_out_is_said(self):
        d = {**copy.deepcopy(FILE), "boat": {}, "demo_people": []}; d["energy"]["solar"] = {}; out, aside = fit(d); self.assertEqual(aside, ["boat", "energy: solar"]); self.assertNotIn("demo_people", out)

    def test_the_day_so_far(self):
        now = datetime.now(timezone.utc); self.f.history = [[{"entity_id": "sensor.power", "state": "1", "last_changed": (now - timedelta(hours=26)).isoformat()}], [{"entity_id": "sensor.lounge", "state": "19", "last_changed": (now - timedelta(hours=26)).isoformat()}, {"state": "unavailable", "last_changed": (now - timedelta(hours=1)).isoformat()}]]
        self.make(); c = self.app.curves(self.owner); self.assertEqual((len(c["t"]), c["power"][0], c["rooms"]["lounge"][0], c["rooms"]["lounge"][-2], c["rooms"]["lounge"][-1]), (144, 1000, 19, None, 20.5))
        local = now.astimezone(self.home.tz); self.assertAlmostEqual(self.app.state(self.owner)["energy"]["today"], local.hour + local.minute / 60, delta=.05)

    def test_the_sun(self):
        at = datetime(2026, 6, 21, 12, tzinfo=timezone.utc).timestamp(); s = sun(at, 51.5, 0); self.assertAlmostEqual(s["height"], 62, delta=.5); self.assertAlmostEqual(s["direction"], 180, delta=3); self.assertAlmostEqual((s["down"] - s["up"]) / 3600, 16.6, delta=.2)
        self.assertEqual(sun(at, 80, 0)["down"] - sun(at, 80, 0)["up"], 86400)


class Draft(unittest.TestCase):
    AREAS = {"floors": [{"id": "g", "name": "Ground", "areas": ["stue", "k"]}], "areas": [{"id": "stue", "name": "Living room", "things": ["light.a", "light.b", "climate.x", "sensor.t", "sensor.cpu_temperature", "lock.front", "binary_sensor.door", "cover.shade"]}, {"id": "k", "name": "Kjøkken / Kitchen", "things": []}, {"id": "g2", "name": "Garden", "things": ["climate.pool"]}, {"id": "1", "name": "1", "things": []}]}
    STATES = {"light.a": {"attributes": {"friendly_name": "A", "supported_color_modes": ["hs"]}}, "light.b": {"attributes": {"supported_color_modes": ["onoff"]}}, "sensor.t": {"attributes": {"device_class": "temperature"}}, "sensor.cpu_temperature": {"attributes": {"device_class": "temperature"}}, "climate.x": {}, "climate.pool": {}, "lock.front": {}, "light.loose": {}, "binary_sensor.door": {"attributes": {"device_class": "door"}}, "cover.shade": {"attributes": {"device_class": "blind"}}, "weather.home": {}}

    def test_a_file_without_mistakes(self):
        h, notes, wrong = draft("Home", "Europe/Paris", self.AREAS, self.STATES); self.assertEqual((wrong, mistakes(h)), ([], [])); self.assertEqual(h["allow"], {"change": False, "locks": False, "alarm": False, "automations": False})
        room = h["floors"][0]["rooms"][0]; self.assertEqual((room["temperature"], room["lights"][0]["color"], "dim" in room["lights"][1], h["locks"][0]["room"], h["blinds"][0]["blind"]), ("sensor.t", True, False, "stue", "cover.shade"))
        self.assertTrue(any("light.loose" in n for n in notes)); self.assertNotIn("heating", h["floors"][-1]["rooms"][0]); Home(fit(h)[0])
        self.assertEqual(h["floors"][-1]["house"], [2, 2]); self.assertGreaterEqual(h["floors"][-1]["rooms"][0]["shape"][0][1], 5.5, "the garden is not inside the house"); self.assertTrue(room["windows"] and room["doors"])

    def test_a_sensor_that_may_be_elsewhere_is_asked_about(self):
        d = lambda c: {"attributes": {"device_class": c}}
        n = draft("Home", "UTC", {"floors": [], "areas": [{"id": "k", "name": "Kitchen", "things": ["sensor.outside_temperature", "binary_sensor.movement_backyard", "binary_sensor.kitchen_move"]}]}, {"sensor.outside_temperature": d("temperature"), "binary_sensor.movement_backyard": d("motion"), "binary_sensor.kitchen_move": d("motion"), "sensor.meter": d("power")})
        self.assertEqual(n[0]["floors"][0]["rooms"][0]["presence"], "binary_sensor.kitchen_move"); t = " ".join(n[1])
        for w in ("sensor.outside_temperature is used", "more than one movement sensor", "sensor.meter"): self.assertIn(w, t)

    def test_no_areas(self): self.assertIn("no areas", draft("Home", "UTC", {"floors": [], "areas": []}, {})[1][0])


class Files(unittest.TestCase):
    def test_nothing_real_can_be_shared_by_accident(self):
        self.assertRegex((ROOT / ".gitignore").read_text(), re.compile(r"^my$", re.M))


if __name__ == "__main__":
    unittest.main()
