"""Cameras, doorbells, the drive gate, music, and where the electricity goes."""
import json
import unittest

from test_demo import FILE, make
from ourhome.home import mistakes
from ourhome.media import LIBRARY
from ourhome.people import No
from ourhome.watch import LONG

EVERY = ["cameras", "bell", "media", "locks", "energy", "car"]


class Case(unittest.TestCase):
    def setUp(self):
        self.app, self.owner, self.lodger, self.clock = make()

    def do(self, who=None, **body): return self.app.do(who or self.owner, body)
    def see(self, who=None): self.app.look(); return self.app.state(who or self.owner)
    def later(self, seconds, step=1):
        for _ in range(int(seconds / step)): self.clock.t += step; self.app.look()
        return self.see()

    def refused(self, code, who=None, **body):
        with self.assertRaises(No) as e: self.do(who, **body)
        self.assertEqual(e.exception.code, code)

    def give(self, rooms, rights): self.app.people.access(self.lodger, rooms, rights); return self.lodger

    def wait_for(self, key, value=None, most=60):
        for _ in range(most):
            s = self.later(1)
            if s.get(key) if value is None else s.get(key, {}).get("state") == value: return s
        self.fail(f"{key} did not come")


class Bells(Case):
    def ring(self, bell="bell_door"):
        self.do(do="bell", act="try", bell=bell); return self.wait_for("ringing")

    def test_somebody_rings_and_nobody_answers(self):
        n = len(self.see()["rings"]); s = self.ring(); self.assertEqual(s["ringing"]["bell"], "bell_door"); self.assertIn("visitor", s)
        s = self.later(LONG + 3); self.assertNotIn("ringing", s); self.assertEqual(s["rings"][0]["state"], "missed"); self.assertEqual(len(s["rings"]), n + 1)
        self.assertIn("height", s["rings"][0]["sky"]["sun"]); self.assertNotIn("visitor", self.later(40))

    def test_answering_opens_nothing(self):
        self.ring(); self.do(do="bell", act="answer"); s = self.later(5)
        self.assertEqual((s["ringing"]["state"], s["ringing"]["by"]), ("talking", "Robin"))
        self.assertEqual([k["state"] for k in s["locks"]], ["locked", "locked"]); self.assertEqual(s["gate"]["state"], "closed")
        self.refused(409, do="bell", act="answer"); self.do(do="bell", act="done"); s = self.later(1); self.assertNotIn("ringing", s); self.assertEqual(s["rings"][0]["state"], "answered")

    def test_not_now(self): self.ring(); self.do(do="bell", act="done"); self.assertEqual(self.see()["rings"][0]["state"], "declined"); self.refused(409, do="bell", act="done")

    def test_nothing_opens_by_itself_in_two_days(self):
        rings = 0
        for _ in range(2 * 1440):
            self.clock.t += 60; self.app.look(); s = self.app.house.s
            self.assertEqual((s["lock.demo_front"], s["cover.demo_drive_gate"]), ("locked", "closed"))
        rings = [r for r in self.app.house.watch.rings if r["t"] > self.clock.t - 2 * 86400]
        self.assertTrue(2 <= len(rings) <= 14, len(rings))

    def test_who_may(self):
        w = self.give(["drive"], []); s = self.see(w)
        for k in ("cameras", "rings", "bells", "visitor", "gate", "movement"): self.assertNotIn(k, s)
        self.refused(403, w, do="bell", act="answer"); self.refused(403, w, do="gate", open=True); self.refused(403, w, do="camera", id="cam_front", private=True)
        w = self.give(["drive"], ["bell"]); self.ring(); self.assertIn("ringing", self.see(w)); self.assertNotIn("gate", self.see(w))
        self.do(w, do="bell", act="answer"); self.refused(403, w, do="gate", open=True); self.refused(403, w, do="lock", id="front_lock", locked=False)
        w = self.give(["kitchen"], EVERY); s = self.see(w); self.assertNotIn("cameras", s); self.assertNotIn("ringing", s); self.refused(404, w, do="gate", open=True); self.refused(409, w, do="bell", act="answer")

    def test_quiet_at_night(self):
        w = self.give(["drive"], ["bell"]); self.clock.t += 12.5 * 3600; s = self.ring()
        self.assertIn("ringing", s); self.assertNotIn("ringing", self.see(w)); self.assertTrue(s["quiet"]["now"]); self.assertTrue(s["lights"]["porch_lights"]["on"])
        self.assertEqual(len(self.see(w)["rings"]), len(s["rings"])); self.assertFalse(self.later(200)["lights"]["porch_lights"]["on"])
        self.do(do="bell", act="quiet", on=False); self.ring(); self.assertIn("ringing", self.see(w))

    def test_from_the_gate_to_the_door(self):
        self.ring("bell_gate"); self.do(do="bell", act="answer"); self.do(do="gate", open=True)
        s = self.wait_for("gate", "open"); s = self.wait_for("ringing", None); seen = {self.later(1).get("ringing", {}).get("bell") for _ in range(40)}
        self.assertIn("bell_door", seen); self.assertEqual(self.app.house.s["lock.demo_front"], "locked")

    def test_the_gate_stops(self):
        self.do(do="gate", open=True); self.assertEqual(self.later(15)["gate"]["state"], "open"); self.do(do="gate", open=False); self.later(4)
        self.do(do="gate", box=True); s = self.later(2); self.assertIn(s["gate"]["state"], ("opening", "open")); self.assertTrue(s["gate"]["blocked"]); self.refused(409, do="gate", open=False)
        self.assertTrue(any("something is in the way" in e["text"] for e in self.app.activity(self.owner)))
        self.later(45); self.do(do="gate", open=False); self.assertEqual(self.later(16)["gate"]["state"], "closed")

    def test_a_visitor_in_the_gate_stops_it(self):
        self.ring("bell_gate"); self.do(do="gate", open=True); self.wait_for("gate", "open"); hit = False
        for _ in range(12):
            s = self.later(1)
            if s["gate"]["blocked"]: hit = True; self.refused(409, do="gate", open=False)
        self.assertTrue(hit)

    def test_a_visit_ends_when_another_begins(self): self.ring(); self.ring("bell_gate"); s = self.see(); self.assertEqual([r["state"] for r in s["rings"][:2]], ["ringing", "missed"])


class Cameras(Case):
    def test_private_and_home(self):
        c = {c["id"]: c for c in self.see()["cameras"]}; self.assertEqual(c["cam_hall"]["state"], "home"); self.assertEqual(c["cam_front"]["state"], "on")
        self.do(do="alarm", mode="armed_away"); self.do(do="camera", id="cam_front", private=True); before = c["cam_front"]["moved"]; self.do(do="bell", act="try", bell="bell_door")
        c = {c["id"]: c for c in self.later(5)["cameras"]}; self.assertEqual((c["cam_hall"]["state"], c["cam_front"]["state"], c["cam_front"]["moved"]), ("on", "private", before))

    def test_no_names_from_inside(self):
        s = json.dumps(self.see()); self.assertNotIn("camera.demo", s); self.assertNotIn("media_player", s); self.assertNotIn("cover.", s)

    def test_mistakes(self):
        for change, words in ((lambda d: d["cameras"][0].update(turn=400), "turn must be"), (lambda d: d["cameras"][0].update(sees=["nothing"]), "sees needs"), (lambda d: d["doorbells"][0].update(way=[[1, 1]]), "way needs"),
                              (lambda d: d["doorbells"][0].update(opens="cat_flap"), "opens must"), (lambda d: d["gate"].update(leaves=[[1, 1]]), "leaves needs"), (lambda d: d["media"][0].update(kind="gramophone"), "kind must be"), (lambda d: d["media"][0].update(at=[[1, 2]]), "'at' needs places")):
            d = json.loads(json.dumps(FILE)); change(d); self.assertTrue(any(words in m for m in mistakes(d)), words)


class Music(Case):
    def player(self, id, who=None): return next(p for p in self.see(who)["media"]["players"] if p["id"] == id)
    def play(self, id, what="album:tidemarks"): self.do(do="media", act="play", id=id, what=what)

    def test_a_song_ends_and_the_next_begins(self):
        self.play("music_study"); a = self.player("music_study")["now"]; self.clock.t += a["len"] + 3; b = self.player("music_study")["now"]; self.assertNotEqual(a["id"], b["id"]); self.assertAlmostEqual(b["pos"], 3, delta=.2)
        total = sum(LIBRARY["tracks"][i]["len"] for i in self.player("music_study")["queue"]); self.clock.t += total; self.assertFalse(self.player("music_study")["playing"])

    def test_the_buttons(self):
        id = "music_study"; self.play(id); d = lambda act, **k: self.do(do="media", act=act, id=id, **k)
        d("next"); self.assertEqual(self.player(id)["at"], 1); d("seek", to=50); self.assertAlmostEqual(self.player(id)["now"]["pos"], 50); d("previous"); self.assertEqual((self.player(id)["at"], self.player(id)["now"]["pos"]), (1, 0)); d("previous"); self.assertEqual(self.player(id)["at"], 0)
        d("volume", value=40); self.assertEqual(self.player(id)["volume"], 40); d("toggle"); self.clock.t += 90; self.assertEqual(self.player(id)["now"]["pos"], 0); d("add", what="track:moon_1"); self.assertEqual(self.player(id)["queue"][-1], "moon_1"); d("drop", at=1); d("jump", at=3); self.assertTrue(self.player(id)["playing"])
        d("shuffle", on=True); d("repeat", on=True); self.clock.t += 20000; self.assertTrue(self.player(id)["playing"]); d("play", what="radio:kiosk"); self.assertEqual(self.player(id)["now"]["title"], "Kiosk")
        for bad in (dict(act="volume", value=101), dict(act="volume", value=True), dict(act="play", what="album:no"), dict(act="play"), dict(act="seek", to=float("nan")), dict(act="tv", on=True), dict(act="dance"), dict(act="play", what="album:moon", at=99)): self.refused(400, do="media", id=id, **bad)

    def test_rooms_together(self):
        self.play("music_study"); self.do(do="media", act="join", id="music_bath", to="music_study"); a, b = self.player("music_study"), self.player("music_bath"); self.assertEqual((a["now"], sorted(a["group"])), (b["now"], ["music_bath", "music_study"]))
        self.do(do="media", act="leave", id="music_study"); self.assertTrue(self.player("music_bath")["playing"]); self.assertIsNone(self.player("music_study")["now"])
        now = self.player("music_bath")["now"]["id"]; self.do(do="media", act="move", id="music_bath", to="music_bedroom"); self.assertEqual(self.player("music_bedroom")["now"]["id"], now); self.assertIsNone(self.player("music_bath")["now"])

    def test_only_own_rooms(self):
        w = self.give(["room_nora"], ["media"]); self.play("music_study"); self.do(do="media", act="join", id="music_nora", to="music_study"); p = self.see(w)["media"]["players"]
        self.assertEqual([q["id"] for q in p], ["music_nora"]); self.assertEqual((p[0]["group"], p[0]["more"], p[0]["leader"]), (["music_nora"], 1, None)); self.assertEqual([q["id"] for q in self.see(w)["players"]], ["music_nora"])
        self.refused(404, w, do="media", act="toggle", id="music_study"); self.refused(400, w, do="media", act="join", id="music_nora", to="music_kitchen"); self.refused(404, w, do="mood", id="garden", on=True); self.do(w, do="media", act="leave", id="music_nora"); self.assertTrue(self.player("music_study")["playing"])
        w = self.give(["room_nora"], []); self.assertNotIn("media", self.see(w)); self.refused(403, w, do="media", act="toggle", id="music_nora"); self.assertRaises(No, self.app.library, w)

    def test_television(self):
        self.play("tv_living"); self.do(do="media", act="source", id="tv_living", source="Pinwheel"); p = self.player("tv_living"); self.assertTrue(p["tv"]["on"] and p["playing"]); self.assertEqual(p["tv"]["title"], "Captain Teapot")
        self.play("tv_living"); self.assertFalse(self.player("tv_living")["tv"]["on"]); self.refused(400, do="media", act="source", id="tv_living", source="Moon"); m = lambda: next(m["now"] for m in self.see()["energy"]["machines"] if m["name"] == "Projector")
        self.assertEqual(m(), 0); self.do(do="mood", id="cinema", on=True); s = self.see(); self.assertGreater(m(), 200); self.assertEqual(s["shows"]["on"]["cinema"]["id"], "cinema"); self.do(do="mood", id="cinema", on=False); s = self.see(); self.assertEqual(m(), 0); self.assertNotIn("cinema", s["shows"]["on"])

    def test_garden_party(self): self.do(do="mood", id="garden", on=True); s = self.see(); self.assertEqual(s["shows"]["on"]["terrace"]["id"], "party"); self.assertTrue(self.player("music_terrace")["playing"]); self.assertTrue(next(m for m in s["media"]["moods"] if m["id"] == "garden")["on"])


class Sun(Case):
    def adds_up(self, e):
        f = e["flow"]; near = lambda a, b, d=3: self.assertAlmostEqual(a, b, delta=d)
        near(f["sun_home"] + f["sun_car"] + f["sun_grid"], e["solar"]); near(f["sun_home"] + f["grid_home"], e["home"]); near(f["sun_car"] + f["grid_car"], e["car"]); near(e["home"] + e["car"], e["now"]); near(f["grid_home"] + f["grid_car"] - f["sun_grid"], e["grid"])
        near(sum(s["now"] for s in e["strings"]), e["solar"]); near(sum(s["today"] for s in e["strings"]), e["made"], .03); near(e["made"] - e["sold"] + e["bought"], e["today"], .05)
        for d in e["month"]: near(d["made"] - d["sold"] + d["bought"], d["used"], .05)

    def test_a_whole_day_adds_up(self):
        for mode in ("sun", "now", "off", "ready"):
            self.do(do="car", mode=mode)
            for _ in range(24): self.clock.t += 900; self.adds_up(self.see()["energy"])

    def test_ready_in_time(self):
        self.do(do="car", mode="ready"); self.do(do="car", ready="06:30"); self.do(do="car", limit=100); self.clock.t += (19 * 60 + 45) * 60; self.assertEqual(self.see()["car"]["battery"], 100)
        for bad in ("6:30", "25:00", 7): self.refused(400, do="car", ready=bad)

    def test_what_charging_cost(self):
        n = len(self.see()["car"]["history"]); self.assertGreater(n, 1); self.do(do="car", mode="now"); self.clock.t += 5 * 3600; s = self.see()["car"]; h = s["history"][0]; self.assertAlmostEqual(h["kwh"], 14.1, delta=.1); self.assertLess(h["sun"], 100); self.assertAlmostEqual(h["cost"], h["kwh"] * (100 - h["sun"]) / 100 * .27, delta=.04)

    def test_tomorrow_is_what_the_sun_then_gives(self):
        e = self.see()["energy"]; self.clock.t = self.clock.t - 10 * 3600 - 2400 + 2 * 86400 - 60; made = self.see()["energy"]["made"]; self.assertAlmostEqual(e["tomorrow"]["made"], made, delta=.8)


if __name__ == "__main__": unittest.main()
