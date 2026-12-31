"""The home for AI assistants: the language, the rights of the person, and the switches of the key."""
import http.client
import io
import json
import socket
import threading
import unittest

from test_demo import make
from test_real import Base
from ourhome.mcp import LOOK, MODERN, OLDER, P, TOOLS, Mcp
from ourhome.mcpline import line
from ourhome.people import No
from ourhome.server import serve

ALL = dict(change=True, doors=True, pictures=True)
META = {P + "protocolVersion": MODERN, P + "clientCapabilities": {}}


def ask(method, id=1, meta=META, **params): return dict(jsonrpc="2.0", id=id, method=method, params=dict(params, **({"_meta": meta} if meta else {})))


class Tools(unittest.TestCase):
    def setUp(self):
        self.app, self.owner, self.guest, self.clock = make()
        self.mcp = Mcp(self.app, lambda: self.clock.t)

    def use(self, name, who=None, level=ALL, **args):
        out = self.mcp.answer((who or self.owner, level), ask("tools/call", name=name, arguments=args))[1]["result"]
        return out["isError"], out["content"][0]["text"]

    def good(self, name, **a):
        wrong, text = self.use(name, **a)
        self.assertFalse(wrong, (name, a, text))
        return json.loads(text)

    def bad(self, name, **a):
        wrong, text = self.use(name, **a)
        self.assertTrue(wrong, (name, a, text))
        return text

    def names(self, who, level): return {t["name"] for t in self.mcp.tools(who, level)}

    def test_a_key_that_only_looks(self):
        look = dict(change=False, doors=False, pictures=False)
        self.assertLessEqual(self.names(self.owner, look), set(LOOK))
        for name in TOOLS: self.assertIn("may not", self.bad(name, level=look))

    def test_doors_need_their_own_switch(self):
        have = self.names(self.owner, dict(change=True))
        for name, t in TOOLS.items():
            if t[4] == "doors": self.assertNotIn(name, have)
        self.assertIn("set_light", have)

    def test_every_tool_works_in_the_demo(self):
        s = self.app.state(self.owner)
        rooms = [r for f in s["floors"] for r in f["rooms"]]
        lamp = next(l for r in rooms for l in r["lights"] if l["dim"] and l["color"])
        warm = next(r for r in rooms if r["heating"])
        colour = next(r for r in rooms if any(l["color"] for l in r["lights"]))
        day = "2027-01-01"
        self.good("set_light", lamp=lamp["id"], brightness=40, color="#ffb347")
        self.assertEqual(self.app.state(self.owner)["lights"][lamp["id"]]["bri"], 40)
        self.good("set_light", lamp=lamp["id"], on=False)
        self.good("lights_off", floor=s["floors"][0]["id"])
        self.good("light_show", room=colour["id"], show="candle")
        self.good("light_show", room=colour["id"])
        self.good("set_heat", room=warm["id"], temperature=20.5)
        self.good("heating_plan", action="start", rooms=[warm["id"]], days=[[["07:00", 21], ["22:00", 18]]] * 7, no_other_schedule=True)
        self.good("heating_plan", action="stop", rooms=[warm["id"]])
        self.good("set_blind", blind=s["blinds"][0]["id"], down=30)
        self.good("sun_roof", action="in")
        self.good("charge_car", limit=80)
        self.good("water_garden", zone=s["watering"][0]["id"], on=False)
        self.good("family_board", list="tasks", action="add", text="Clean the filter", day=day)
        task = self.app.state(self.owner)["board"]["tasks"]
        mine = next(t for t in task if t["text"] == "Clean the filter")
        self.good("family_board", list="tasks", action="tick", id=mine["id"])
        self.good("family_board", list="tasks", action="remove", id=mine["id"])
        tv = next(p for p in s["media"]["players"] if "tv" in p)
        self.good("play_media", player=tv["id"], action="on")
        self.good("play_media", player=tv["id"], action="volume", volume=20)
        self.good("set_mood", mood=s["media"]["moods"][0]["id"], on=True)
        self.good("run_machine", machine="pool", action="want", value=27)
        self.good("run_machine", machine="air", action="level", value="low")
        self.good("camera_private", camera=s["cameras"][0]["id"], private=True)
        self.good("camera_private", camera=s["cameras"][0]["id"], private=False)
        self.app.do(self.owner, dict(do="warning", act="try", id=s["safety"][0]["id"]))
        self.app.look()
        self.good("warning_seen", sensor=s["safety"][0]["id"])
        self.good("set_lock", lock=s["locks"][0]["id"], locked=True)
        self.good("set_lock", lock=s["locks"][0]["id"], locked=False, sure=True)
        self.good("set_alarm", mode="armed_home", sure=True)
        self.good("move_gate", action="open", sure=True)
        self.good("move_garage", action="open", sure=True)
        self.assertEqual(set(TOOLS) - self.names(self.owner, ALL), {"automation"})
        for part in ("rooms", "security", "energy", "machines", "outside", "media", "board"): self.assertIn(part, self.good("look", part=part))
        for name in ("look", "temperatures", "activity", "music_library"): self.good(name)
        texts = [e["text"] for e in self.app.activity(self.owner) if e["kind"] == "ai"]
        self.assertIn("AI for Robin: lock", " ".join(texts))

    def test_opening_needs_a_yes(self):
        s = self.app.state(self.owner)
        self.assertIn("Ask the person", self.bad("set_lock", lock=s["locks"][0]["id"], locked=False))
        self.assertIn("Ask the person", self.bad("set_alarm", mode="disarmed", sure=False))
        self.assertIn("Missing", self.bad("move_gate", action="open"))
        self.assertIn("water", self.bad("run_machine", machine="pool", action="cover", open=False))
        self.assertIn("not turn it on", self.bad("camera_private", camera=s["cameras"][0]["id"], private=False, level=dict(change=True)))

    def test_a_guest_gets_only_the_guest_rooms(self):
        mine = set(self.app.people.rooms(self.guest))
        seen = json.loads(self.use("look", self.guest)[1])
        self.assertEqual({r["id"] for r in seen["rooms"]}, mine)
        other = next(l for l in self.app.home.lights.values() if l["room"] not in mine)
        self.assertIn("no such lamp", self.bad("set_light", who=self.guest, lamp=other["id"], on=True))
        foreign = next(i for i in self.app.home.rooms if i not in mine)
        self.assertIn("no such room", self.bad("temperatures", who=self.guest, room=foreign))
        for name in ("set_alarm", "activity"): self.assertTrue(name not in self.names(self.guest, ALL) or self.app.people.may(self.guest, "alarm" if name == "set_alarm" else name))
        everything = json.dumps([self.use("look", self.guest, part=p)[1] for p in ("rooms", "security", "energy", "machines", "outside", "media", "board", "automations")])
        for r in self.app.home.rooms.values():
            if r["id"] not in mine and r["id"] != "cinema": self.assertNotIn(f'"{r["id"]}\\"', everything)
        # What the owner's AI did is not told to a guest who may see activity.
        self.app.people.access(self.guest, list(mine), ["activity"])
        self.good("lights_off")
        self.assertFalse([e for e in self.app.activity(self.guest) if e["kind"] == "ai"])

    def test_no_way_to_people_or_more_rights(self):
        self.assertFalse({t[5] for t in TOOLS.values()} & {"person", "bell"})
        for a in (dict(lamp="x", on=True, do="person"), dict(lamp="x", on="yes"), dict(lamp=["x"], on=True), dict(lamp="x", brightness=True), dict(lamp="x", color="#12345"), dict(lamp="x" * 300, on=True), {}): self.bad("set_light", **a)
        self.bad("play_media", player="x", action="volume", volume=5, source="y")

    def test_a_program_that_runs_wild_is_stopped(self):
        for _ in range(60): self.good("lights_off")
        self.assertIn("Too many", self.bad("lights_off"))
        self.clock.t += 61
        self.good("lights_off")

    def test_schemas_are_whole(self):
        for t in self.mcp.tools(self.owner, ALL):
            self.assertRegex(t["name"], r"^[a-z_]{1,64}$")
            s = t["inputSchema"]
            self.assertLessEqual(set(s["required"]), set(s["properties"]))
            self.assertIs(s["additionalProperties"], False)
            json.dumps(t, allow_nan=False)


class RealHome(Base):
    def test_names_inside_the_home_are_never_told(self):
        self.make()
        m = Mcp(self.app)
        for who in (self.owner, self.guest):
            for part in (None, "rooms", "security", "energy", "machines", "outside", "media", "board", "automations"):
                text = m.answer((who, ALL), ask("tools/call", name="look", arguments={"part": part} if part else {}))[1]["result"]["content"][0]["text"]
                for e in self.f.s: self.assertNotIn(e, text)

    def test_lamp_heat_and_lock_reach_home_assistant(self):
        self.make()
        m = Mcp(self.app)
        for name, a in (("set_light", dict(lamp="lamp", brightness=40)), ("set_heat", dict(room="lounge", temperature=21.5)), ("set_lock", dict(lock="front", locked=False, sure=True))):
            self.assertFalse(m.answer((self.owner, ALL), ask("tools/call", name=name, arguments=a))[1]["result"]["isError"], name)
        self.assertEqual([p for p, _ in self.f.done()], ["/api/services/light/turn_on", "/api/services/climate/set_temperature", "/api/services/lock/unlock"])

    def test_look_only_home(self):
        self.make(lambda d: d.pop("allow"))
        self.assertLessEqual({t["name"] for t in Mcp(self.app).tools(self.owner, ALL)}, set(LOOK))


class Web(unittest.TestCase):
    def setUp(self):
        self.app, self.owner, self.guest, _ = make()
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.server = serve(self.app, self.port)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.key = self.app.do(self.owner, dict(do="person", act="ai", id=self.owner, may=["change"]))["key"]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def post(self, m, key=None, method="POST", **heads):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            c.request(method, "/mcp", m if isinstance(m, bytes) else json.dumps(m).encode(), {"Content-Type": "application/json", "Authorization": "Bearer " + (key or self.key), **{k.replace("_", "-"): v for k, v in heads.items()}})
            r = c.getresponse()
            raw = r.read()
            return r.status, json.loads(raw) if raw else None
        finally:
            c.close()

    def new(self, m, **heads): return self.post(m, **{"MCP_Protocol_Version": MODERN, "Mcp_Method": m["method"], **({"Mcp_Name": m["params"]["name"]} if "name" in m["params"] else {}), **heads})

    def test_the_new_way(self):
        code, d = self.new(ask("server/discover"))
        self.assertEqual((code, d["result"]["resultType"], d["result"]["supportedVersions"][0]), (200, "complete", MODERN))
        code, d = self.new(ask("tools/list"))
        self.assertEqual((code, d["result"]["cacheScope"]), (200, "private"))
        self.assertIn("set_light", {t["name"] for t in d["result"]["tools"]})
        self.assertFalse(self.new(ask("tools/call", name="look", arguments={}))[1]["result"]["isError"])
        self.assertEqual(self.new(ask("tools/call", name="look"), Mcp_Name="=?base64?bG9vaw==?=")[0], 200)
        for m, heads, code, error in ((ask("tools/list"), dict(Mcp_Method="tools/call"), 400, -32020), (ask("tools/call", name="look"), dict(Mcp_Name="other"), 400, -32020), (ask("tools/list"), dict(MCP_Protocol_Version="2025-11-25"), 400, -32020),
                                      (ask("tools/list", meta={**META, P + "protocolVersion": "1900-01-01"}), dict(MCP_Protocol_Version="1900-01-01"), 400, -32022), (ask("tools/list", meta={P + "protocolVersion": MODERN}), {}, 400, -32602),
                                      (ask("tools/list", meta=None), {}, 400, -32602), (ask("nothing/here"), {}, 404, -32601), (ask("tools/call", name="nothing"), {}, 400, -32602)):
            got = self.new(m, **heads)
            self.assertEqual((got[0], got[1]["error"]["code"]), (code, error), m)

    def test_the_older_way(self):
        code, d = self.post(ask("initialize", meta=None, protocolVersion="2025-06-18", capabilities={}, clientInfo={}))
        self.assertEqual((code, d["result"]["protocolVersion"]), (200, "2025-06-18"))
        self.assertEqual(self.post(ask("initialize", meta=None, protocolVersion="2099-01-01"))[1]["result"]["protocolVersion"], OLDER[0])
        self.assertEqual(self.post(dict(jsonrpc="2.0", method="notifications/initialized")), (202, None))
        self.assertEqual(self.post(ask("ping", meta=None), MCP_Protocol_Version="2025-06-18")[1]["result"], {})
        self.assertIn("tools", self.post(ask("tools/list", meta=None), MCP_Protocol_Version="2025-06-18")[1]["result"])

    def test_who_is_let_in(self):
        look = ask("tools/list", meta=None)
        for key in ("x", "ai-" + self.owner + "-" + "a" * 43, self.key + "a", self.key[:-1]): self.assertEqual(self.post(look, key)[0], 401)
        self.assertEqual(self.post(look, Origin="http://127.0.0.1:%d" % self.port)[0], 403)
        self.assertEqual(self.post(look, Host="evil.example")[0], 403)
        self.assertEqual(self.post(b"", method="GET")[0], 405)
        self.assertEqual(self.post(b"", method="DELETE")[0], 405)
        self.assertEqual(self.post(b"{")[1]["error"]["code"], -32700)
        self.assertEqual(self.post(b"[" * 50000)[0], 400)
        for m in ([], [look], {}, dict(jsonrpc="2.0", id=None, method="ping"), dict(jsonrpc="2.0", id=1, method="tools/list", params=[])): self.assertEqual(self.post(m)[0], 400, m)
        # The key of an AI opens nothing else, and a signed-in page is no AI.
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request("GET", "/api/state", headers={"Authorization": "Bearer " + self.key, "Cookie": "ourhomedemo=" + self.key})
        self.assertEqual(c.getresponse().status, 401)
        c.close()

    def test_a_key_ends(self):
        look, do = ask("tools/list", meta=None), lambda **b: self.app.do(self.owner, dict(do="person", **b))
        new = do(act="ai", id=self.owner, may=[])["key"]
        self.assertEqual((self.post(look)[0], self.post(look, new)[0]), (401, 200))
        do(act="ai_off", id=self.owner)
        self.assertEqual(self.post(look, new)[0], 401)
        for end in (dict(act="key"), dict(act="remove")):
            key = do(act="ai", id=self.guest, may=["change"])["key"]
            self.assertEqual(self.post(look, key)[0], 200)
            do(id=self.guest, **end)
            self.assertEqual(self.post(look, key)[0], 401)
        for may in (["doors"], ["all"], "change", None):
            with self.assertRaises(No): do(act="ai", id=self.owner, may=may)
        with self.assertRaises(No): self.app.do(self.app.people.add("Lee"), dict(do="person", act="ai", id=self.owner, may=[]))
        self.assertNotIn("hash", json.dumps(self.app.list_people(self.owner)["people"][0]["ai"] or {}))

    def test_the_line_for_programs_that_start_their_helpers(self):
        def through(*ms, key=None, port=None):
            out = io.BytesIO()
            line(f"http://127.0.0.1:{port or self.port}/mcp", key or self.key, io.BytesIO(b"\n".join(m if isinstance(m, bytes) else json.dumps(m).encode() for m in ms) + b"\n"), out)
            return [json.loads(q) for q in out.getvalue().splitlines()]
        got = through(ask("server/discover"), ask("initialize", 2, None, protocolVersion=OLDER[0]), dict(jsonrpc="2.0", method="notifications/initialized"), b"", b"{", ask("tools/call", 3, name="look", arguments={}))
        self.assertEqual([q.get("id") for q in got], [1, 2, None, 3])
        self.assertEqual(got[2]["error"]["code"], -32700)
        self.assertFalse(got[3]["result"]["isError"])
        self.assertIn("not known", through(ask("ping", meta=None), key="x")[0]["error"]["message"])
        self.assertIn("running", through(ask("ping", meta=None), port=1)[0]["error"]["message"])
        with self.assertRaises(No): line("http://192.168.1.5/mcp", "x")


del Base

if __name__ == "__main__":
    unittest.main()
