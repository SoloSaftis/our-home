"""Only the invented Home Assistant in test_real."""
import base64
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer

from test_real import Base
from ourhome.mcp import Mcp
from ourhome.server import handler


def devices(d):
    eye = dict(room="lounge", at=[1, 2], height=2, turn=90, tilt=0, fov=80)
    d.update(cameras=[dict(eye, id="inside", name="Inside", camera="camera.one", private="switch.hidden", only_away=True)],
             doorbells=[dict(eye, id=i, name=i, bell=e, camera="camera." + i, way=[[1, 1], [2, 2]])
                        for i, e in (("path", "binary_sensor.press"), ("porch", "event.button"))],
             gate=dict(id="drive", name="Drive", room="lounge", gate="cover.drive", safety="binary_sensor.beam", leaves=[[1, 1], [2, 2]]),
             garage_door=dict(id="carport", name="Carport", room="lounge", entity="cover.carport"),
             sun_roof=dict(id="awning", name="Awning", room="lounge", entity="cover.awning", auto="switch.auto", wind_limit=11))


class Watch(Base):
    def setUp(self):
        super().setUp()
        for e, value in {"camera.one": "idle", "camera.path": "streaming", "camera.porch": "idle", "switch.hidden": "off",
                         "binary_sensor.press": "off", "event.button": "2026-01-01T10:00:00Z", "binary_sensor.beam": "off",
                         "cover.drive": "closed", "cover.carport": "closing", "cover.awning": "open", "switch.auto": "on"}.items():
            self.f.s[e] = value, {}
        self.make(devices)

    def read(self, **changes):
        for e, v in changes.items():
            self.f.s[e] = v, {}
        self.house.poll()
        self.app.look()
        return self.app.state(self.owner)

    def test_readings_and_services(self):
        s = self.read()
        self.assertEqual(s["cameras"][0]["state"], "home")
        self.assertEqual(s["gate"], dict(name="Drive", room="lounge", state="closed", blocked=False, unsure=False))
        self.assertEqual(s["garage_door"]["state"], "closing")
        self.assertEqual(s["sun_roof"], dict(name="Awning", room="lounge", state="open", wait=None, wind=10, auto=True))
        for key, e in (("gate", "drive"), ("garage", "carport"), ("roof", "awning")):
            self.no(409, do=key, open=True)
            for act, data in (("open", dict(open=True, confirm=True)), ("close", dict(open=False)), ("stop", dict(stop=True))):
                self.do(do=key, **data)
                self.assertEqual(self.f.done()[-1], ("/api/services/cover/" + act + "_cover", {"entity_id": "cover." + e}))
        for on in (True, False):
            self.do(do="camera", id="inside", private=on)
            self.assertEqual(self.f.done()[-1], ("/api/services/switch/turn_" + ("on" if on else "off"), {"entity_id": "switch.hidden"}))
        self.assertEqual(len(self.f.done()), 11)
        self.no(400, do="gate", box=True)
        self.no(400, do="roof", auto=True)
        self.no(400, do="bell", act="try", bell="path")
        self.f.says = 500
        self.no(502, do="garage", stop=True)

    def test_permissions(self):
        self.people.access(self.guest, ["hall"], ["cameras", "bell", "locks"])
        self.assertFalse({"gate", "garage_door", "sun_roof", "bells", "cameras", "rings"} & self.app.state(self.guest).keys())
        for key in ("gate", "garage", "roof"):
            self.no(404, self.guest, do=key, stop=True)
        self.no(404, self.guest, do="camera", id="inside", private=True)
        self.people.access(self.guest, ["lounge"], [])
        self.no(403, self.guest, do="garage", open=False)
        self.no(403, self.guest, do="camera", id="inside", private=True)
        self.home.allow["locks"] = False
        for key in ("gate", "garage"):
            self.no(403, do=key, stop=True)
        self.home.allow["change"] = False
        self.no(403, do="roof", stop=True)
        self.no(403, do="camera", id="inside", private=True)
        self.assertEqual(self.f.done(), [])

    def test_bells(self):
        self.assertEqual(self.read()["rings"], [])
        changes = {"binary_sensor.press": "on", "event.button": "2026-01-01T10:05:00Z"}
        s = self.read(**changes)
        self.assertEqual(s["ringing"]["bell"], "porch")
        self.assertEqual([r["bell"] for r in self.read()["rings"]], ["porch", "path"])
        self.assertFalse({"movement", "visitor", "quiet"} & s.keys())
        self.t += 50
        self.assertNotIn("ringing", self.read(**{"binary_sensor.press": "off"}))
        self.f.says = 500
        self.read()
        self.f.says = 200
        changes["event.button"] = "2026-01-01T11:00:00Z"
        self.assertEqual(len(self.read(**changes)["rings"]), 2)
        self.read(**{"binary_sensor.press": "unknown", "event.button": ["odd"]})
        self.assertEqual(len(self.read(**changes)["rings"]), 2)

    def test_silence_and_odd_readings(self):
        self.no(400, do="gate", open="yes")
        self.read(**{"binary_sensor.beam": "on"})
        self.no(409, do="gate", open=False)
        s = self.read(**{"binary_sensor.beam": "unknown", "switch.auto": [], "switch.hidden": None, "camera.path": "x" * 5000,
                         "cover.drive": [], "cover.awning": "unknown", "cover.carport": "unavailable"})
        self.assertIsNone(s["gate"]["blocked"])
        self.assertIsNone(s["cameras"][0]["state"])
        self.assertIsNone(s["sun_roof"]["auto"])
        self.assertNotIn("xxx", json.dumps(s))
        self.no(409, do="camera", id="inside", private=False)
        for key in ("gate", "garage", "roof"):
            self.no(409, do=key, stop=True)
        self.f.says = 500
        self.t += 30
        s = self.read()
        self.assertFalse(s["contact"])
        self.assertTrue(all(not b["contact"] for b in s["bells"]))
        self.assertEqual(self.f.done(), [])

    def test_wind(self):
        a = self.f.s["weather.home"][1]
        for unit, speed in (("mph", 26), ("m/s", 11), ("kn", 22), ("m/s", -2), ("other", 2), ([], 1), ("km/h", None)):
            a.update(wind_speed_unit=unit, wind_speed=speed)
            self.assertTrue(self.read()["sun_roof"]["wait"])
            self.no(409, do="roof", open=True, confirm=True)
        self.assertFalse(self.f.done())
        self.do(do="roof", open=False)

    def start_page(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler(self.app, {"local"}))
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.port, self.token = server.server_port, self.people.open(self.guest)

    def get(self, i):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=4)
        try:
            conn.request("GET", "/api/camera/" + i, headers={"Host": "local", "Cookie": "ourhome=" + self.token})
            r = conn.getresponse()
            self.assertEqual(r.getheader("Cache-Control"), "no-store")
            self.assertEqual(r.getheader("X-Content-Type-Options"), "nosniff")
            return r.status, r.read()
        finally:
            conn.close()

    def test_a_picture_for_an_ai(self):
        """Only with its own switch, only the cameras of its person, and written down."""
        self.read()
        robot, png = Mcp(self.app), b"\x89PNG\r\n\x1a\n" + bytes(20)
        self.house.link.picture = lambda e: ("image/png", png)
        ask = lambda who, level, i="inside": robot.answer((who, level), dict(jsonrpc="2.0", id=1, method="tools/call", params=dict(name="camera_picture", arguments=dict(camera=i))))[1]["result"]
        self.assertTrue(ask(self.owner, dict(change=True, doors=True))["isError"])
        self.assertTrue(ask(self.owner, dict(pictures=True))["isError"])  # somebody is home, and this camera is only for when nobody is
        self.read(**{"alarm_control_panel.home": "armed_away"})
        got = ask(self.owner, dict(pictures=True))
        self.assertEqual((got["isError"], got["content"][0]["type"], base64.b64decode(got["content"][0]["data"])), (False, "image", png))
        self.people.access(self.guest, ["hall"], ["cameras"])
        self.assertTrue(ask(self.guest, dict(pictures=True))["isError"])
        self.assertIn("camera picture", self.app.activity(self.owner)[0]["text"])

    def test_pictures(self):
        self.start_page()
        asked = []
        def picture(e):
            asked.append(e)
            return "image/jpeg", b"still"
        self.house.link.picture = picture
        for rooms, rights in ((["hall"], ["cameras"]), (["lounge"], ["bell"])):
            self.people.access(self.guest, rooms, rights)
            self.assertEqual(self.get("inside")[0], 404)
        self.people.access(self.guest, ["lounge"], ["cameras"])
        self.assertEqual(self.get("path")[0], 404)
        self.assertEqual(self.get("inside")[0], 403)
        self.assertEqual(asked, [])
        self.read(**{"alarm_control_panel.home": "armed_away"})
        for _ in range(2):
            self.assertEqual(self.get("inside"), (200, b"still"))
        self.assertEqual(asked, ["camera.one"])
        self.read(**{"switch.hidden": "on"})
        self.assertEqual(self.get("inside")[0], 403)
        self.people.access(self.guest, ["lounge"], ["bell", "cameras"])
        s = json.dumps(self.app.state(self.guest))
        for text in ("camera.", "event.", "binary_sensor.", "switch.", "127.0.0.1"):
            self.assertNotIn(text, s)
        self.assertEqual(self.get("path")[0], 200)
        self.f.says = 500
        self.read()
        self.assertEqual(self.get("path")[0], 403)

    def test_slow_picture(self):
        self.start_page()
        self.people.access(self.guest, ["lounge"], ["cameras"])
        self.read(**{"alarm_control_panel.home": "armed_away"})
        began, finish = threading.Event(), threading.Event()
        def picture(e):
            began.set()
            finish.wait(3)
            return "image/png", b"still"
        self.house.link.picture = picture
        with ThreadPoolExecutor(3) as pool:
            first = pool.submit(self.get, "inside")
            self.assertTrue(began.wait(2))
            second = pool.submit(self.get, "inside")
            try:
                pool.submit(self.read, **{"switch.hidden": "on"}).result(timeout=1)
            finally:
                finish.set()
            for answer in first, second:
                self.assertEqual(answer.result()[0], 403)

    def test_picture_shared_then_forgotten(self):
        import time
        self.start_page()
        self.people.access(self.guest, ["lounge"], ["bell", "cameras"])
        asked = []
        def picture(e):
            asked.append(e)
            time.sleep(.1)
            return "image/jpeg", b"one"
        self.house.link.picture = picture
        with ThreadPoolExecutor(3) as pool:
            self.assertEqual(list(pool.map(self.get, ["path"] * 3)), [(200, b"one")] * 3)
        self.assertEqual(asked, ["camera.path"])
        time.sleep(2.2)
        self.assertFalse(self.house.watch.cache)
        self.assertEqual(self.get("path")[0], 200)
        self.assertEqual(len(asked), 2)
        self.people.access(self.guest, ["hall"], ["cameras", "bell"])
        self.assertEqual(self.get("path")[0], 404)

    def test_revoke_during_picture(self):
        self.start_page()
        self.people.access(self.guest, ["lounge"], ["bell", "cameras"])
        def picture(e):
            self.people.access(self.guest, ["lounge"], ["bell"])
            return "image/jpeg", b"private"
        self.house.link.picture = picture
        self.assertEqual(self.get("path")[0], 404)
        self.assertFalse(self.house.watch.cache)

    def test_privacy_and_alarm(self):
        self.start_page()
        self.people.access(self.guest, ["lounge"], ["cameras"])
        self.house.link.picture = lambda e: ("image/jpeg", b"one")
        self.read(**{"alarm_control_panel.home": "armed_away"})
        self.assertEqual(self.get("inside")[0], 200)
        self.do(do="camera", id="inside", private=True)
        self.assertEqual(self.get("inside")[0], 403)
        self.read(**{"switch.hidden": "on"})
        self.do(do="camera", id="inside", private=False)
        self.assertEqual(self.get("inside")[0], 403)
        self.read(**{"switch.hidden": "off"})
        self.assertEqual(self.get("inside")[0], 200)
        for mode in ("disarmed", "unavailable", [], "odd" * 300):
            self.read(**{"alarm_control_panel.home": mode})
            self.assertEqual(self.get("inside")[0], 403)

    def test_failed_picture_and_sign_out(self):
        self.start_page()
        self.people.access(self.guest, ["lounge"], ["cameras", "bell"])
        # The fake has no camera service. The real Link gets a refusal.
        self.assertEqual(self.get("path"), (502, b'{"error": "The camera gave no picture"}'))
        self.people.sign_out(self.token)
        self.assertEqual(self.get("path")[0], 401)
