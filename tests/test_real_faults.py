"""Faults that a review found in the connection to a real home. Each test failed before its repair."""
import json
import re
import socket
import sys
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_real import KEY, ROOT, Base, Fake

from ourhome.home import mistakes
from ourhome.link import Link, NoContact, address
from ourhome.people import No
from ourhome.server import serve


class Faults(Base):
    def look(self): self.house.poll(); self.app.look(); return self.app.state(self.owner)

    def test_silence_is_never_all_well(self):
        self.make(); self.assertFalse(self.look()["safety"][0]["lost"]); self.f.says = 500; self.t = 7200; s = self.look()
        self.assertTrue(s["safety"][0]["lost"]); self.assertNotIn("blinds", s)

    def test_a_warning_stays_when_contact_is_lost(self):
        self.make(); self.f.s["binary_sensor.leak"] = ("on", {}); self.look(); self.f.says = 500; self.t = 60; w = self.look()["safety"][0]; self.assertEqual((w["warn"], w["lost"]), (True, True))

    def test_an_answer_cut_off_is_no_contact(self):
        line = socket.create_server(("127.0.0.1", 0)); self.addCleanup(line.close)
        def cut():
            c, _ = line.accept(); c.recv(9000); c.sendall(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\nff\r\n[{"); c.close()
        threading.Thread(target=cut, daemon=True).start(); self.assertRaises(NoContact, Link(f"http://127.0.0.1:{line.getsockname()[1]}", KEY).states)

    def test_strange_attributes(self):
        self.f.s["light.lamp"] = ("on", ["odd"]); self.assertTrue(self.make().state(self.owner)["lights"]["lamp"]["on"])

    def test_the_second_warning_is_new_and_seen_is_for_one_person(self):
        self.make(lambda d: d.pop("allow")); leak = lambda v: (self.f.s.update({"binary_sensor.leak": (v, {})}), self.house.poll(), self.app.look())
        leak("on"); self.do(self.guest, do="warning", act="seen", id="leak"); self.assertTrue(self.app.state(self.guest)["safety"][0]["seen"]); self.assertFalse(self.app.state(self.owner)["safety"][0]["seen"])
        leak("off"); leak("on"); self.assertFalse(self.app.state(self.guest)["safety"][0]["seen"])

    def test_what_a_heater_does(self):
        self.make()
        for row, word in ((("off", {}), "off"), (("heat", {}), "on"), (("heat", {"hvac_action": "heating"}), "warming"), (("heat", {"hvac_action": "idle"}), "idle"), (("unavailable", {}), None)):
            self.f.s["climate.lounge"] = row; self.assertEqual(self.look()["rooms"]["lounge"]["heater"], word)

    def test_a_heater_with_two_temperatures_is_left_alone(self):
        self.f.s["climate.lounge"] = ("heat_cool", {"target_temp_low": 18, "target_temp_high": 24}); self.make(); self.no(409, do="heat", room="lounge", target=21); self.assertEqual(self.f.done(), [])

    def test_a_slow_device_keeps_nobody_waiting(self):
        self.make(); real, gate, inside = self.house.link.do, threading.Event(), threading.Event()
        self.house.link.do = lambda *a, **k: (inside.set(), gate.wait(5), real(*a, **k))[2]
        w = threading.Thread(target=self.do, kwargs=dict(do="light", id="lamp", on=True)); w.start(); inside.wait(5); t = time.monotonic(); self.app.state(self.guest); self.assertLess(time.monotonic() - t, 1); gate.set(); w.join(9); self.assertTrue(self.app.state(self.owner)["lights"]["lamp"]["on"])

    def test_all_off_goes_on_after_a_lamp_that_fails(self):
        def more(d): d["floors"][0]["rooms"][1]["lights"].append({"id": "two", "name": "Two", "entity": "light.two", "at": [2, 1]})
        self.f.s.update({"light.lamp": ("on", {}), "light.two": ("on", {})}); self.make(more); real = self.house.link.do; tried = []
        def do(d, a, e, **k):
            tried.append(e)
            if e == "light.lamp": raise NoContact("Home Assistant did not answer")
            return real(d, a, e, **k)
        self.house.link.do = do; self.assertIn("1 of 2", self.no(502, do="all_off")); self.assertEqual(sorted(tried), ["light.lamp", "light.two"])

    def test_the_locks_right_is_for_the_rooms_you_have(self):
        self.make(); self.people.access(self.guest, ["lounge"], ["locks"]); self.assertNotIn("locks", self.app.state(self.guest)); self.no(404, self.guest, do="lock", id="front", locked=False); self.assertEqual(self.f.done(), [])
        self.people.access(self.guest, ["hall"], ["locks"]); self.do(self.guest, do="lock", id="front", locked=False); self.assertEqual(len(self.f.done()), 1)

    def test_a_garage_door_is_not_a_blind(self):
        for kind in ("garage", "door", "gate"):
            self.f.s["cover.shade"] = ("closed", {"device_class": kind, "current_position": 0}); self.make(); self.no(403, do="blind", id="shade", shut=0); self.assertEqual(self.house.doors(), ["cover.shade"])
        self.assertEqual(self.f.done(), [])

    def test_an_older_look_does_not_undo_a_change(self):
        self.make(); real = self.house.link.states
        def slow(): rows = real(); self.do(do="lock", id="front", locked=False); return rows
        self.house.link.states = slow; s = self.look(); self.assertEqual(s["locks"][0]["state"], "unlocked"); self.assertNotIn("Front lock locked", [e["text"] for e in self.app.events])
        self.house.link.states = real; self.f.s["lock.front"] = ("locked", {}); self.assertEqual(self.look()["locks"][0]["state"], "locked")

    def test_fahrenheit_goes_all_the_way(self):
        self.f.unit = "°F"; self.f.s["climate.lounge"] = ("heat", {"temperature": 72}); self.make(); want = lambda: self.look()["rooms"]["lounge"]["want"]
        for step, end in ((.5, 25), (-.5, 15)):
            for _ in range(40):
                if (w := want()) == end: break
                self.do(do="heat", room="lounge", target=w + step); self.f.s["climate.lounge"] = ("heat", {"temperature": self.f.done()[-1][1]["temperature"]}); self.assertGreater((want() - w) * step, 0)
            self.assertEqual(want(), end)

    def test_the_cost(self):
        self.make(); self.house.hours.clear(); self.house.hours[0] = {"power": 3.6e6}; e = self.app.state(self.owner)["energy"]; self.assertEqual((e["today"], e["cost"]), (1, .3))

    def test_the_clock_is_moved_back(self):
        self.make(); self.t = -3600; self.assertFalse(self.house.fresh()); self.house.poll(); self.assertTrue(self.house.fresh())

    def test_names_that_are_missing(self):
        import copy
        from test_real import FILE
        d = copy.deepcopy(FILE); d["floors"][0]["rooms"][0]["openings"][0].pop("name"); d["locks"][0].pop("name"); self.assertEqual(len(mistakes(d)), 2)

    def test_an_address_written_as_a_number(self):
        for a in ("http://134744072", "http://0x08080808"): self.assertRaises(ValueError, address, a)

    def ask(self, port, text):
        with socket.create_connection(("127.0.0.1", port), 5) as c:
            c.sendall(text.encode()); c.settimeout(5); out = b""
            while (b := c.recv(9000)): out += b
        return out.decode("latin1")

    def test_one_question_gets_one_answer(self):
        s = serve(self.make(), 0, names=["Home.Example:8443"]); self.addCleanup(s.server_close); self.addCleanup(s.shutdown); threading.Thread(target=s.serve_forever, daemon=True).start(); port = s.server_port
        hidden = "GET /api/state HTTP/1.1\r\nHost: home.example\r\n\r\n"
        for first in (f"GET /api/start HTTP/1.1\r\nHost: home.example\r\nContent-Length: {len(hidden)}\r\n\r\n", f"POST /api/do HTTP/1.1\r\nHost: other.example\r\nContent-Length: {len(hidden)}\r\n\r\n", "POST /api/do HTTP/1.1\r\nHost: home.example\r\nTransfer-Encoding: chunked\r\n\r\n", f"POST /api/do HTTP/1.1\r\nHost: home.example\r\nContent-Length: 0\r\nContent-Length: {len(hidden)}\r\n\r\n"):
            self.assertEqual(self.ask(port, first + hidden).count("HTTP/1.1 "), 1, first)
        for host, code in (("HOME.example:8443", 200), ("home.example", 200), ("home.example.other", 403)): self.assertIn(f"HTTP/1.1 {code}", self.ask(port, f"GET /api/start HTTP/1.1\r\nHost: {host}\r\nConnection: close\r\n\r\n"))


class Page(unittest.TestCase):
    def test_names_from_home_assistant_are_only_text(self):
        for f in ("app", "watch", "machines", "energy", "plan"):
            for m in re.finditer(r"\$\{[a-zA-Z]+\.name\}|=> [a-z]\.name\)\.join", (ROOT / f"web/{f}.js").read_text()): self.fail(f"{f}: {m[0]} is put in the page without esc()")

    def test_the_alarm_has_a_word_for_every_state(self):
        t = (ROOT / "web/app.js").read_text()
        for w in ("disarmed", "armed_home", "armed_away", "armed_night", "armed_vacation", "armed_custom_bypass", "arming", "pending", "triggered"): self.assertRegex(t, rf"\b{w}: ")


if __name__ == "__main__":
    unittest.main()
