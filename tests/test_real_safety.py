"""What the independent review of 31 December 2026 found. Each of these failed on the program as it was then."""
import http.client
import json
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path

from test_real import Base
from test_real_heat import ENTITY, START, Heating
from ourhome.link import NoContact
from ourhome.people import No, People
from ourhome.server import serve


class LostMessages(Base):
    begin, tick, sent, plan = Heating.begin, Heating.tick, Heating.sent, Heating.plan

    def lose_one(self):
        """Home Assistant answers, but this one message to the heater does not get through."""
        send, self.house.link.do = self.house.link.do, lambda *a, **k: (_ for _ in ()).throw(NoContact("Home Assistant said no"))
        self.tick()
        self.house.link.do = send

    def test_a_lost_message_is_sent_again_but_never_over_a_hand(self):
        self.begin()
        self.do(**START)
        self.lose_one()
        self.tick(60)
        self.sent()  # not at once
        self.tick(660)
        self.sent(21)
        self.assertNotIn("did not confirm", self.plan()["status"])

    def test_a_hand_change_after_a_lost_message_wins(self):
        self.begin()
        self.do(**START)
        self.lose_one()
        self.tick(60)
        self.f.s[ENTITY][1]["temperature"] = 18
        self.house.poll()
        for _ in range(3):
            self.tick(660)
        self.sent()

    def test_a_silent_window_does_not_stop_the_plan(self):
        self.begin(lambda d: d["floors"][0]["rooms"][1].update(openings=[dict(id="window", name="Window", entity="binary_sensor.window")]))
        self.f.s["binary_sensor.window"] = ("unavailable", {})
        self.house.poll()
        self.do(**START)
        self.tick()
        self.sent(21)
        self.assertIn("window sensor silent", self.plan()["status"])

    def test_the_plan_goes_on_when_its_maker_has_moved_out(self):
        self.begin()
        self.people.access(self.guest, ["lounge"], ["heating"])
        self.do(self.guest, **START)
        self.people.remove(self.guest)
        self.tick()
        self.sent(21)

    def test_narrower_limits_bring_the_plan_inside(self):
        from ourhome.heatplan import Plans
        self.begin()
        self.do(**START)
        self.home.rooms["lounge"]["heating"]["max"] = 20
        again = Plans(self.app)
        self.assertFalse(again.broken)
        self.assertEqual(again.rows["lounge"]["week"][0][0], ["07:00", 20])


class Doors(Base):
    def test_a_gate_whose_sensor_is_silent_needs_a_yes(self):
        self.f.s.update({"cover.gate": ("open", {}), "binary_sensor.beam": ("unavailable", {})})
        self.make(lambda d: d.update(gate=dict(id="gate", name="Gate", room="hall", gate="cover.gate", safety="binary_sensor.beam")))
        self.no(409, do="gate", open=False)
        self.assertTrue(self.app.state(self.owner)["gate"]["unsure"])
        self.do(do="gate", open=False, confirm=True)
        self.assertEqual([p for p, _ in self.f.done()], ["/api/services/cover/close_cover"])

    def test_a_cover_of_unknown_kind_is_not_a_blind(self):
        state, a = self.f.s["cover.shade"]
        self.f.s["cover.shade"] = (state, {k: v for k, v in a.items() if k != "device_class"})
        self.make()
        self.no(403, do="blind", id="shade", shut=0)
        self.assertEqual(self.house.unknown(), ["cover.shade"])
        self.make(lambda d: d["blinds"][0].update(sure=True))
        self.do(do="blind", id="shade", shut=0)

    def test_a_warning_cannot_be_seen_before_it_comes(self):
        self.make()
        leak = self.home.data["safety"][0]
        self.no(409, do="warning", act="seen", id=leak["id"])
        self.f.s[leak["sensor"]] = ("on", {})
        self.house.poll()
        row = next(s for s in self.app.state(self.owner)["safety"] if s["id"] == leak["id"])
        self.assertEqual((row["warn"], row["seen"]), (True, False))
        self.do(do="warning", act="seen", id=leak["id"])


class Who(Base):
    def test_a_new_password_from_outside_is_not_undone(self):
        self.make()
        self.people.password(self.owner, "sam", "the-old-password")
        time.sleep(.01)
        other = People(self.people.path, self.home)
        other.password(self.owner, "sam", "the-new-password")
        with self.assertRaises(No) as e:
            self.people.add("Somebody")
        self.assertEqual(e.exception.code, 409)
        self.people.add("Somebody")
        for people in (self.people, People(self.people.path, self.home)):
            self.assertTrue(people.sign_in("sam", "the-new-password"))
            with self.assertRaises(No):
                people.sign_in("sam", "the-old-password")

    def test_made_up_names_do_not_end_the_wait(self):
        self.make()
        self.people.password(self.owner, "sam", "the-old-password")
        for _ in range(6):
            try:
                self.people.sign_in("sam", "wrong")
            except No:
                pass
        for i in range(1100):
            self.people.missed(f"user nobody{i}")
        with self.assertRaises(No) as e:
            self.people.sign_in("sam", "the-old-password")
        self.assertEqual(e.exception.code, 429)
        self.assertLess(len(self.people.wrong), 1100)

    def test_a_damaged_list_of_people_lets_nobody_in(self):
        self.make()
        for text in ("", "{", "[]", '{"aaaaaaaa": {"name": "X", "owner": "false", "rooms": [], "rights": []}}', '{"a": 1}'):
            p = Path(tempfile.mkdtemp()) / "people.json"
            p.write_text(text)
            with self.assertRaises(No, msg=text):
                People(p, self.home)


class Lines(Base):
    def test_a_flood_of_idle_lines_is_turned_away(self):
        self.make()
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        server = serve(self.app, port)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        idle = []
        try:
            before = threading.active_count()
            for _ in range(200):
                q = socket.create_connection(("127.0.0.1", port), timeout=5)
                q.sendall(b"GET / HTTP/1.1\r\n")
                idle.append(q)
            time.sleep(.5)
            self.assertLessEqual(threading.active_count() - before, 101)
            self.house.poll()  # Home Assistant is still reached
            self.assertIsNone(self.house.say)
            for q in idle:
                q.close()
            time.sleep(.5)
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            c.request("GET", "/api/start")
            self.assertEqual(c.getresponse().status, 200)
        finally:
            for q in idle:
                q.close()
            server.shutdown()
            server.server_close()

    def test_a_strange_cookie_beside_ours(self):
        self.make()
        token = self.people.open(self.owner)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        server = serve(self.app, port)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            for cookie, code in ((f'odd={{"a": 1}}; ourhome={token}', 200), (f"ourhome={token}; b@d=[x]", 200), (f"notourhome={token}", 401)):
                c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                c.request("GET", "/api/state", headers={"Cookie": cookie})
                self.assertEqual(c.getresponse().status, code, cookie)
        finally:
            server.shutdown()
            server.server_close()


# only our own, not those that came with the import
del Heating

if __name__ == "__main__":
    unittest.main()
