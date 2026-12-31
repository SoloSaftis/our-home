"""Only the local, invented Home Assistant in test_real."""
import threading
import time

from test_real import Base
from ourhome.real_shows import Shows, original, scene
from ourhome.server import SHOWS

E = "light.lamp"
MODES = {"supported_color_modes": ["rgb"]}
OLD = dict(brightness=117, rgb_color=[255, 70, 80])


class Lamps(Base):
    def ready(self, state="off", change=None):
        self.f.s[E] = (state, {**MODES, **(OLD if state == "on" else {})})
        self.make(change)
        self.shows = self.house.shows
        self.addCleanup(self.shows.close)
        # The basic fake only echoes brightness. Echo colour and off too.
        send = self.house.link.do
        def answer(domain, action, e, **data):
            self.assertFalse(self.app.mu._is_owned() or self.house.lock._is_owned())
            rows = send(domain, action, e, **data)
            self.f.s[e] = ("on" if action == "turn_on" else "off", {**MODES, **data})
            rows[e].update(state=self.f.s[e][0], attributes=self.f.s[e][1])
            return rows
        self.house.link.do = answer

    def begin(self, minutes=1):
        self.do(do="show", room="lounge", show="sunset", minutes=minutes)

    def wait(self, check, timeout=5):
        end = time.monotonic() + timeout
        while not check():
            self.assertLess(time.monotonic(), end)
            time.sleep(.015)

    def test_views_duration_and_rights(self):
        self.ready()
        self.assertNotIn("shows", self.app.state(self.guest))
        self.no(404, self.guest, do="show", room="lounge", show="fire")
        for m in (0, True, 241, [], 2.5):
            self.no(400, do="show", room="lounge", show="fire", minutes=m)
        for name in SHOWS:
            d = scene(name, 2, 31)
            self.assertTrue(1 <= d["brightness"] <= 255 and all(0 <= c <= 255 for c in d["rgb_color"]))
        self.assertEqual(len(self.app.state(self.owner)["shows"]["list"]), 8)
        self.home.allow["change"] = False
        self.no(403, do="show", room="lounge", show="fire")
        self.assertFalse(self.f.done())

    def test_stop_and_timing(self):
        self.ready()
        before = time.monotonic()
        self.begin(240)
        self.wait(lambda: self.house.now[E]["state"] == "on")
        q = self.app.state(self.owner)["shows"]["on"]["lounge"]
        self.assertEqual(q["until"] - q["since"], 14400)
        self.assertEqual(self.f.done(), [("/api/services/light/turn_on", dict(entity_id=E, brightness=191, rgb_color=[255, 168, 64], transition=3))])
        self.do(do="show", room="lounge", show=None)
        self.shows.close()
        self.assertGreaterEqual(time.monotonic() - before, 3)
        self.assertEqual(self.f.done()[1:], [("/api/services/light/turn_off", dict(entity_id=E, transition=3))])
        self.assertFalse(self.shows.file.exists())

    def test_timeout_restores_colour(self):
        self.ready("on")
        self.begin()
        self.wait(lambda: self.house.now[E]["attributes"]["brightness"] == 191)
        self.t += 61
        self.house.poll()
        self.wait(lambda: not self.shows.saved)
        self.assertEqual(self.f.done()[-1], ("/api/services/light/turn_on", dict(entity_id=E, transition=3, **OLD)))

    def test_manual_and_external_changes(self):
        self.ready()
        self.begin()
        self.wait(lambda: self.house.now[E]["state"] == "on")
        self.do(do="light", id="lamp", on=False)
        self.assertFalse(self.shows.saved)
        self.begin()
        self.wait(lambda: self.house.now[E]["state"] == "on")
        self.f.s[E] = ("on", OLD)
        self.house.poll()
        self.shows.close()
        self.assertEqual(len(self.f.done()), 3)

    def test_contact_and_recovery(self):
        self.ready()
        self.begin()
        self.wait(lambda: self.house.now[E]["state"] == "on")
        self.f.says = 500
        self.house.poll()
        self.assertFalse(self.shows.on)
        self.no(409, do="show", room="lounge", show="fire")
        self.shows.close()
        self.assertTrue(self.shows.file.exists())
        self.f.says = 200
        self.house.poll()
        fresh = Shows(self.house)
        self.house.shows = fresh
        fresh.attach(self.people)
        fresh.close()
        self.assertFalse(fresh.file.exists())
        self.assertEqual(self.f.done()[-1][0], "/api/services/light/turn_off")

    def test_bad_readings(self):
        self.ready()
        for a in ([], {"brightness": 20}, dict(brightness=300, rgb_color=[0, 0, 0]), dict(brightness=5, rgb_color=[[], 0, 0])):
            self.f.s[E] = ("on", a)
            self.house.poll()
            self.no(400, do="show", room="lounge", show="stars")
        self.assertIsNone(original(dict(state="on", attributes={"brightness": True})))
        self.assertFalse(self.f.done())

    def test_slow_answers_and_spacing(self):
        def more(d):
            lamps = d["floors"][0]["rooms"][1]["lights"]
            for i in range(4):
                e = "light.extra" + str(i)
                self.f.s[e] = ("off", MODES)
                lamps.append(dict(lamps[0], id="extra" + str(i), entity=e))
        self.ready(change=more)
        gate, inside, times = threading.Event(), threading.Event(), []
        send = self.house.link.do
        def slow(*a, **k):
            times.append(time.monotonic())
            inside.set()
            gate.wait(3)
            return send(*a, **k)
        self.house.link.do = slow
        self.begin()
        self.assertTrue(inside.wait(1))
        t = time.monotonic()
        self.app.state(self.guest)
        self.assertLess(time.monotonic() - t, .5)
        gate.set()
        self.wait(lambda: len(times) >= 5)
        self.shows.close()
        self.assertTrue(all(b - a >= .25 for a, b in zip(times, times[1:])))
        self.assertEqual(len(times), 10)
