"""Music, TV and moods with the invented Home Assistant."""
import json
from datetime import datetime, timezone

from test_real import Base


def player(i, room="hall", kind="speaker"):
    return dict(id=i, name=i.title(), room=room, kind=kind, media="media_player." + i, at=[[1, 1, 1, 0]])


def home(d):
    d["media"] = [player("one"), player("two"), player("screen", "hall", "tv"), player("private", "lounge")]
    d["moods"] = [dict(id="evening", name="Evening", lights=[dict(id="lamp", on=True, bri=60)], heating=[dict(room="lounge", target=21.5)]),
                  dict(id="dark", name="Dark", lights=[dict(id="lamp", on=False)]), dict(id="fake", name="Demo", play="playlist:party")]


class Music(Base):
    def setUp(self):
        super().setUp()
        for i in ("one", "two", "private", "screen"):
            self.f.s["media_player." + i] = ("playing", dict(supported_features=2**20 - 1, volume_level=.57,
                media_title="Tune", media_artist="Singer", media_duration=220, media_position=12, media_album_name="Album",
                source="HDMI", source_list=["HDMI", "TV, live"], entity_picture="http://private.local/picture"))
        self.make(home)

    def view(self, who=None):
        return self.app.state(who or self.owner)["media"]

    def change_player(self, i, state, **attrs):
        self.f.s["media_player." + i] = (state, attrs)
        self.house.poll()
        self.app.look()

    def action(self, act, service, i="one", args=None, target=None, **data):
        self.do(do="media", act=act, id=i, **data)
        self.assertEqual(self.f.done()[-1], ("/api/services/media_player/" + service, dict(entity_id="media_player." + (target or i), **(args or {}))))

    def test_readings(self):
        s = self.view()
        self.assertNotIn("media_player.", json.dumps(s))
        self.assertNotIn("http", json.dumps(s))
        self.assertEqual(self.app.library(self.owner), {})
        p, _, tv, _ = s["players"]
        self.assertEqual((p["playing"], p["volume"], p["now"]), (True, 57, dict(title="Tune", artist="Singer", album="Album", len=220, pos=12)))
        self.assertEqual(tv["tv"], dict(on=True, source="HDMI", sources=["HDMI", "TV, live"], title="Tune"))
        self.assertNotIn("queue", p)
        stamp = datetime.fromtimestamp(self.house.clock() - 10, timezone.utc).isoformat()
        self.change_player("one", "playing", media_position=4, media_position_updated_at=stamp)
        self.assertAlmostEqual(self.view()["players"][0]["now"]["pos"], 14, delta=1)

    def test_controls(self):
        self.action("toggle", "media_pause")
        self.action("next", "media_next_track")
        self.action("previous", "media_previous_track")
        self.action("volume", "volume_set", value=35, args=dict(volume_level=.35))
        self.action("seek", "media_seek", to=0, args=dict(seek_position=0))
        self.action("source", "select_source", "screen", source="TV, live", args=dict(source="TV, live"))
        self.action("tv", "turn_off", "screen", on=False)
        self.change_player("one", "paused", supported_features=16384)
        self.action("play", "media_play")
        self.change_player("one", "off", supported_features=128, media_title="Stale")
        self.assertIsNone(self.view()["players"][0]["now"])
        self.action("on", "turn_on")

    def test_groups(self):
        self.action("join", "join", to="two", target="two", args=dict(group_members=["media_player.one"]))
        self.change_player("two", "playing", supported_features=524288, group_members=["media_player.two", "media_player.one"])
        self.assertEqual(self.view()["players"][0]["group"], ["two", "one"])
        self.action("leave", "unjoin")
        self.no(400, do="media", act="join", id="one", to="two")
        self.change_player("two", "idle", supported_features=0)
        self.no(400, do="media", act="join", id="one", to="two")
        self.no(400, do="media", act="join", id="two", to="one")

    def test_guests(self):
        self.assertNotIn("media", self.app.state(self.guest))
        self.assertNotIn("players", self.app.state(self.guest))
        self.no(403, self.guest, do="media", act="pause", id="one")
        self.people.access(self.guest, ["hall"], ["media"])
        self.no(404, self.guest, do="media", act="join", id="one", to="private")
        self.no(404, self.guest, do="media", act="pause", id="private")
        self.no(404, self.guest, do="mood", id="dark", on=True)
        self.change_player("private", "playing", group_members=["media_player.private", "media_player.one"])
        s = self.view(self.guest)
        self.assertNotIn("private", json.dumps(s).lower())
        self.assertIsNone(s["players"][0]["now"])
        self.no(409, self.guest, do="media", act="pause", id="one")
        self.people.access(self.guest, ["lounge"], ["media"])
        self.assertEqual(self.view(self.guest)["moods"], [dict(id="dark", name="Dark")])
        self.no(404, self.guest, do="mood", id="evening", on=True)
        self.assertFalse(self.f.done())
        self.do(self.guest, do="mood", id="dark", on=True)
        self.assertEqual(self.f.done(), [("/api/services/light/turn_off", dict(entity_id="light.lamp"))])

    def test_moods(self):
        self.no(400, do="mood", id="evening", on=False)
        self.no(404, do="mood", id="fake", on=True)
        self.do(do="mood", id="evening", on=True)
        self.assertCountEqual(self.f.done(), [("/api/services/light/turn_on", dict(entity_id="light.lamp", brightness=153)),
                                              ("/api/services/climate/set_temperature", dict(entity_id="climate.lounge", temperature=21.5))])

    def test_look_only_and_contact(self):
        self.home.allow["change"] = False
        self.no(403, do="media", act="pause", id="one")
        self.no(403, do="mood", id="evening", on=True)
        self.home.allow["change"] = True
        self.f.says = 500
        self.no(502, do="media", act="pause", id="one")
        self.t += 21
        self.house.poll()
        self.app.look()
        for p in self.view()["players"]:
            self.assertEqual((p["now"], p["playing"], p["volume"], p["on"], p["can"]), (None, None, None, None, []))
        self.no(409, do="media", act="pause", id="one")
        self.no(409, do="mood", id="evening", on=True)
        self.assertFalse(self.f.done())

    def test_odd_answers_and_requests(self):
        for act, data in [("volume", dict(value=True)), ("seek", dict(to=221)), ("play_media", {}), ("next", dict(extra=0)),
                          ("source", dict(source="Other")), ("join", dict(to=[]))]:
            self.no(400 if act != "join" else 404, do="media", id="screen" if act == "source" else "one", act=act, **data)
        self.change_player("screen", "playing", media_title=["A"], media_artist="x" * 5000, media_album_name="media_player.private",
                           volume_level=9, media_position=-1, media_duration={}, source_list=[[], None, "192.168.1.1", "A"], source="http://local",
                           supported_features=[])
        p = self.view()["players"][2]
        self.assertFalse(any(p["now"].values()))
        self.assertEqual((p["can"], p["volume"], p["tv"]["sources"], p["tv"]["source"]), ([], None, ["A"], None))
        self.no(400, do="media", act="source", id="screen", source="A")
        self.change_player("one", [], media_title="Old", supported_features=-1)
        self.assertIsNone(self.view()["players"][0]["state"])
        self.assertFalse(self.f.done())

    def test_mood_checks_every_setting_before_sending(self):
        m = self.home.data["moods"][0]
        m["heating"][0]["target"] = 80
        self.no(400, do="mood", id="evening", on=True)
        self.assertFalse(self.f.done())
        m["heating"][0]["target"] = 20
        self.f.s["climate.lounge"] = ("unavailable", {})
        self.house.poll()
        self.no(409, do="mood", id="evening", on=True)
        self.assertFalse(self.f.done())

    def test_unsupported_and_missing(self):
        self.change_player("one", "idle", supported_features=0)
        for act in ("next", "previous", "pause", "volume", "off", "join", "leave", "seek", "play"):
            self.no(400, do="media", act=act, id="one")
        self.change_player("one", "playing", supported_features=1, group_members=["media_player.one", "media_player.other"])
        self.no(409, do="media", act="pause", id="one")
        self.change_player("screen", "unavailable", source="Old", media_title="Old", supported_features=2048)
        self.assertNotIn("Old", json.dumps(self.view()))
        self.assertFalse(self.f.done())
