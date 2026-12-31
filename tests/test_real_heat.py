"""Invented heaters, with the clock and the reply from the heater under our control."""
import json
import sys
import threading
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_real import Base
from test_demo import make
from ourhome.heatplan import learn, setting, times
from ourhome.server import App

WEEK = [[["07:00", 21], ["22:00", 17]] for _ in range(7)]
START = dict(do="heatplan", act="start", rooms=["lounge"], days=WEEK, clear=True)
ENTITY = "climate.lounge"


class Calendar(unittest.TestCase):
    def test_two_weeks(self):
        zone = ZoneInfo("Asia/Kathmandu")
        days = [[["06:00", 18 + i], ["21:30", 16]] for i in range(7)]
        start = datetime(2026, 1, 5, tzinfo=zone).timestamp()
        for n in range(14 * 48):
            now = start + n * 1800
            (at, v), (end, _) = times(days, now, zone)
            self.assertTrue(at <= now < end)
            self.assertEqual(v, 18 + n // 48 % 7 if 12 <= n % 48 < 43 else 16)

    def test_clock_changes(self):
        zone = ZoneInfo("Europe/Paris")
        days = [[["02:10", 18], ["02:40", 21], ["22:00", 16]]] * 7
        def at(month, day, hour, minute, fold=0):
            now = datetime(2026, month, day, hour, minute, fold=fold, tzinfo=zone).timestamp()
            return times(days, now, zone)[0]
        self.assertEqual(at(3, 29, 1, 59)[1], 16)
        self.assertEqual(at(3, 29, 3, 0)[1], 21)
        self.assertEqual(at(10, 25, 2, 30)[1], 18)
        self.assertEqual(at(10, 25, 2, 45), at(10, 25, 2, 20, 1))

    def test_warming_has_a_limit_and_does_not_switch_back(self):
        p = dict(week=WEEK, rate=30)
        learn(p, (0, 15), 600, 16, True)
        self.assertEqual(p["rate"], 28)
        zone = ZoneInfo("UTC")
        end = datetime(2026, 1, 5, 7, tzinfo=zone).timestamp()
        for seconds, temp, wanted in [(5401, 10, 17), (5400, 10, 21), (3000, 20.9, 21), (0, 21, 21)]:
            self.assertEqual(setting(p, end - seconds, zone, temp, False, {})[1], wanted)

    def test_demo_two_rooms_and_hand_change(self):
        app, who, _, clock = make()
        ids = ["room_nora", "bath_nora"]
        app.do(who, dict(START, rooms=ids, days=[[["07:00", 21], ["22:00", 18]]] * 7))
        app.heating.demo()
        app.look()
        for i in ids: self.assertEqual(app.state(who)["rooms"][i]["want"], 21)
        app.do(who, dict(do="heat", room=ids[0], target=20))
        app.heating.demo()
        self.assertEqual(app.heating.view(ids[0])["status"], "Hold until the next time")
        clock.t += 60
        app.look()
        self.assertEqual(app.state(who)["rooms"][ids[0]]["want"], 20)


class Heating(Base):
    def begin(self, change=None):
        self.make(change)
        self.now = datetime(2026, 1, 5, 10, tzinfo=self.home.tz).timestamp()
        self.app.clock = self.house.clock = lambda: self.now
        self.house.poll()
        send = self.house.link.do
        def answer(domain, action, e, **data):
            if e == ENTITY and self.f.says == 200:
                self.f.s[e][1]["temperature"] = data["temperature"]
            return send(domain, action, e, **data)
        self.house.link.do = answer

    def tick(self, seconds=0):
        self.now += seconds
        self.house.poll()
        self.house.heat.slow()
        self.app.look()

    def sent(self, *values):
        self.assertEqual(self.f.done(), [("/api/services/climate/set_temperature", dict(entity_id=ENTITY, temperature=v)) for v in values])

    def plan(self): return self.app.state(self.owner)["rooms"]["lounge"]["plan"]

    def test_rights_and_first_start(self):
        self.begin()
        self.assertFalse(self.plan()["on"])
        self.no(409, **dict(START, clear=False))
        self.no(403, self.guest, **START)
        self.people.access(self.guest, ["hall"], ["heating"])
        self.no(404, self.guest, **START)
        self.people.access(self.guest, ["lounge"], ["heating"])
        self.do(self.guest, **START)
        view = json.dumps(self.app.state(self.guest))
        for word in (ENTITY, self.guest, "Hall", "binary_sensor", "127.0.0.1"): self.assertNotIn(word, view)
        self.home.allow["change"] = False
        self.tick()
        self.assertIn("permission", self.plan()["status"])
        self.no(403, **START)
        self.tick()
        self.sent()

    def test_restart_and_lost_contact(self):
        self.begin()
        self.do(**START)
        self.tick()
        self.assertEqual(self.app.heating.path.stat().st_mode & 0o777, 0o600)
        self.app = App(self.home, self.people, self.house, self.house.clock)
        self.tick(120)
        self.sent(21)
        self.f.says = 500
        self.tick(13 * 3600)
        self.assertEqual(self.plan()["status"], "No contact")
        self.sent(21)
        self.f.says = 200
        self.tick()
        self.tick(60)
        self.sent(21, 17)
        self.now += 3 * 86400 + 12 * 3600
        self.app = App(self.home, self.people, self.house, self.house.clock)
        self.tick()
        self.sent(21, 17, 21)

    def test_a_changed_point_keeps_away_and_never_hides_a_newer_change(self):
        self.begin()
        self.do(**START)
        self.tick()
        self.do(do="heatplan", act="away", rooms=["lounge"], away=16, until="2026-01-05T12:00")
        until = self.plan()["until"]
        new = [[["05:00", 20], ["22:00", 17]]] * 7
        self.do(**{**START, "days": new, "clear": False, "was": WEEK})
        self.assertEqual((self.plan()["week"], self.plan()["until"], self.plan()["away"]), (new, until, 16))
        self.no(409, **{**START, "clear": False, "was": WEEK})
        self.assertEqual(self.plan()["week"], new)

    def test_away_window_and_return(self):
        def window(d):
            d["floors"][0]["rooms"][1]["openings"] = [dict(id="window", name="Window", entity="binary_sensor.window")]
        self.begin(window)
        self.do(**START)
        self.tick()
        self.assertIn("silent", self.plan()["status"])
        self.f.s["binary_sensor.window"] = ("off", {})
        self.tick()
        self.do(do="heatplan", act="away", rooms=["lounge"], away=16, until="2026-01-05T12:00")
        self.tick(60)
        self.f.s["binary_sensor.window"] = ("on", {})
        self.tick(60)
        self.tick(60)
        self.f.s["binary_sensor.window"] = ("off", {})
        self.tick(60)
        self.tick(7200)
        self.sent(21, 16, 15, 16, 21)
        self.do(do="heatplan", act="stop", rooms=["lounge"])
        self.tick(12 * 3600)
        self.sent(21, 16, 15, 16, 21)

    def test_hand_changes_on_both_sides(self):
        self.begin()
        self.do(**START)
        self.tick()
        self.f.s[ENTITY][1]["temperature"] = 19
        self.tick(60)
        self.assertIn("Hold", self.plan()["status"])
        self.tick(600)
        self.sent(21)
        self.do(do="heat", room="lounge", target=20)
        self.tick(60)
        self.sent(21, 20)
        self.tick(12 * 3600)
        self.sent(21, 20, 17)

    def test_odd_data_and_frost(self):
        self.begin(lambda d: d["floors"][0]["rooms"][1]["heating"].update(min=5))
        for v in (6, 30, [], True, None, float("nan")):
            self.no(400, **dict(START, days=[[["00:00", v]]] * 7))
        self.no(400, do="heat", room="lounge", target=6)
        self.do(**START)
        for a in (None, [], {"temperature": []}, {"temperature": 1e308}, {"temperature": True}, {"temperature": 20, "target_temp_step": []}):
            self.f.s[ENTITY] = ("heat", a)
            self.tick(60)
        self.sent()

    def test_fahrenheit_and_resume(self):
        self.f.unit = "°F"
        self.f.s[ENTITY] = ("heat", {"temperature": 68})
        self.begin()
        self.do(**START)
        self.tick()
        self.f.s[ENTITY][1]["temperature"] = 66
        self.tick(60)
        self.do(do="heatplan", act="resume", rooms=["lounge"])
        self.tick()
        self.sent(70, 70)

    def test_failure_without_locks_or_repeated_commands(self):
        self.begin()
        self.do(**START)
        entered, release = threading.Event(), threading.Event()
        send = self.house.link.do
        def wait(*args, **kwargs):
            entered.set()
            release.wait(3)
            return send(*args, **kwargs)
        self.house.link.do = wait
        self.f.says = 500
        t = threading.Thread(target=self.house.heat.slow)
        t.start()
        self.assertTrue(entered.wait(2))
        try:
            for lock in (self.app.mu, self.house.lock):
                self.assertTrue(lock.acquire(timeout=.5))
                lock.release()
        finally:
            release.set()
            t.join(5)
        self.assertIn("Could not", self.plan()["status"])
        self.f.says = 200
        self.tick(60)
        self.sent()
        self.assertIn("did not confirm", self.plan()["status"])

    def test_hand_change_before_boundary_is_not_held_for_an_extra_day(self):
        self.begin()
        self.do(**START)
        self.tick()
        self.now += 12 * 3600 - 10
        self.f.s[ENTITY][1]["temperature"] = 19
        self.house.poll()
        self.tick(20)
        self.sent(21, 17)

    def test_faulty_file_and_failed_save_are_safe(self):
        from unittest.mock import patch
        self.begin()
        self.do(**START)
        path = self.app.heating.path
        previous = path.read_bytes()
        with patch("ourhome.heatplan.os.replace", side_effect=OSError):
            self.no(500, do="heatplan", act="stop", rooms=["lounge"])
        self.assertEqual(path.read_bytes(), previous)
        self.assertTrue(self.plan()["on"])
        path.write_text("{")
        self.app = App(self.home, self.people, self.house, self.house.clock)
        self.tick()
        self.no(409, **START)
        self.assertIn("Cannot read", self.plan()["status"])
        self.sent()

    def test_silent_or_off_heater_and_immediate_loss(self):
        self.begin()
        self.do(**START)
        self.f.says = 500
        self.tick(1)
        self.no(409, **START)
        self.assertIsNone(self.app.state(self.owner)["rooms"]["lounge"]["want"])
        self.f.says = 200
        for state in ("unknown", "unavailable", "off", "cool", []):
            self.f.s[ENTITY] = (state, {"temperature": 18})
            self.tick(60)
        self.sent()

    def test_units_cannot_round_below_frost_limit(self):
        self.f.unit = "°F"
        self.f.s[ENTITY] = ("heat", {"temperature": 68, "target_temp_step": 2})
        self.begin(lambda d: d["floors"][0]["rooms"][1]["heating"].update(min=5))
        self.do(**dict(START, days=[[["00:00", 7]]] * 7))
        self.tick()
        self.tick(60)
        self.sent(46)
