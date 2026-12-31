"""Automations on the invented connection."""
import json

from test_real import Base, KEY

E = "automation.evening"
A = dict(friendly_name="Evening <lights>", last_triggered="2025-01-01T00:00:00+00:00", devices=["climate.hall", "sensor.smoke", "switch.water"])


class Automations(Base):
    def setUp(self):
        super().setUp()
        self.f.s[E] = ("on", A)

    def ready(self):
        self.make(lambda d: d["allow"].update(automations=True))
        return self.app.state(self.owner)["autos"][0]

    def test_owner_and_actions(self):
        row = self.ready()
        self.assertEqual(row, dict(id=row["id"], stop=False, on=True, name=A["friendly_name"], last=1735689600, warn=["heating", "water", "smoke"]))
        guest = json.dumps(self.app.state(self.guest))
        for text in ("Evening", E, "climate.hall", KEY, "autos", self.f.url):
            self.assertNotIn(text, guest)
        for act in ("turn_on", "turn_off", "trigger"):
            body = dict(do="automation", id=row["id"], act=act)
            self.no(403, self.guest, **body, confirm=True)
            self.no(400, **body)
            self.do(**body, confirm=True)
        self.assertEqual(self.f.done(), [("/api/services/automation/" + act, dict(entity_id=E, **({"skip_condition": False} if act == "trigger" else {})))
                                        for act in ("turn_on", "turn_off", "trigger")])
        self.no(400, do="automation", act="delete", id=row["id"], confirm=True)
        self.no(404, do="automation", act="trigger", id=E, confirm=True)

    def test_off_by_default(self):
        for change in (None, lambda d: d.update({"allow": {"automations": True}}), lambda d: d["allow"].update(automations=False)):
            self.make(change)
            self.assertNotIn("autos", self.app.state(self.owner))
            self.no(403, do="automation", id=E, act="turn_on", confirm=True)
            self.assertNotIn(E, self.house.names)
        self.assertFalse(self.f.done())

    def test_new_missing_and_odd(self):
        row = self.ready()
        self.f.s[E] = ("off", {"friendly_name": "x" * 4000, "last_triggered": []})
        self.house.poll()
        q = self.app.state(self.owner)["autos"][0]
        self.assertEqual((len(q["name"]), q["last"], q["on"], q["id"]), (100, None, False, row["id"]))
        self.f.s[E] = ([], None)
        self.house.poll()
        self.assertIsNone(self.app.state(self.owner)["autos"][0]["on"])
        self.no(409, do="automation", act="trigger", id=row["id"], confirm=True)
        del self.f.s[E]
        self.f.s["automation.new"] = ("on", {"friendly_name": "Lock and alarm"})
        self.house.poll()
        new = self.app.state(self.owner)["autos"][0]
        self.assertEqual(new["warn"], ["alarm", "locks or doors"])
        self.no(404, do="automation", act="trigger", id=row["id"], confirm=True)
        self.home.allow["locks"] = False
        self.no(403, do="automation", act="trigger", id=new["id"], confirm=True)
        self.assertFalse(self.f.done())

    def test_no_contact_and_refusal(self):
        row = self.ready()
        self.f.says = 500
        body = dict(do="automation", act="turn_off", id=row["id"], confirm=True)
        self.no(502, **body)
        self.house.poll()
        self.assertIsNone(self.app.state(self.owner)["autos"])
        self.no(409, **body)
