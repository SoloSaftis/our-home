"""The family board with invented lists and dates."""
import json
import threading
from unittest.mock import patch

from test_real import Base, Link, NoContact

TASKS, SHOP, DATES = "todo.jobs", "todo.food", "calendar.family"
BOARD = {"tasks": TASKS, "shopping": SHOP, "dates": DATES, "room": "hall"}


def item(uid, text="Tea", **extra):
    return dict(uid=uid, summary=text, status="needs_action") | extra


class Family(Base):
    def setUp(self):
        super().setUp()
        self.f.s.update({TASKS: ("2", {"supported_features": 23}), SHOP: ("0", {"supported_features": 7}),
                         DATES: ("off", {"supported_features": 1}), "person.lee": ("home", {"latitude": 42})})
        self.rows = {TASKS: [item("one"), item("two", due="2027-07-01T23:30:00+00:00")], SHOP: [], DATES: []}
        self.calls, self.fail = [], set()
        read = Link._read

        def reply(link, path, body=None, wait=10):
            if not path.startswith(("/api/services/todo/", "/api/services/calendar/")):
                return read(link, path, body, wait)
            self.calls.append((path, body))
            e = body["entity_id"]
            if e in self.fail:
                raise NoContact("No reply")
            if path.endswith("?return_response"):
                key = "events" if e == DATES else "items"
                return {"service_response": {e: {key: self.rows[e]}}}
            if path.endswith("/add_item"):
                self.rows[e].append(item("new", body["item"]))
            if path.endswith("/remove_item"):
                self.rows[e] = [r for r in self.rows[e] if r["uid"] != body["item"]]
            if path.endswith("/update_item"):
                next(r for r in self.rows[e] if r["uid"] == body["item"])["status"] = body["status"]
            return []
        mock = patch.object(Link, "_read", reply)
        mock.start()
        self.addCleanup(mock.stop)

    def start(self, change=True):
        # Base creates the accounts after it reads the file.
        person = {}
        def configure(d):
            d.update(board=BOARD, allow=dict(change=change), person=person)
        from test_real import People
        add = People.add
        def register(people, name, owner=False):
            i = add(people, name, owner)
            if not owner:
                person[i] = "person.lee"
            return i
        with patch.object(People, "add", register):
            self.make(configure)
        self.board = self.house.board

    def view(self, who=None):
        return self.app.state(who or self.owner)["board"]

    def action(self, key, act, service, expected, **data):
        self.app.do(self.owner, dict(do="board", list=key, act=act, **data))
        e = BOARD[key]
        self.assertEqual(self.calls[-2], ("/api/services/" + service, dict(entity_id=e, **expected)))
        self.assertTrue(self.calls[-1][0].endswith("/get_events?return_response" if key == "dates" else "/get_items?return_response"))
        self.assertEqual(self.calls[-1][1]["entity_id"], e)

    def test_tasks(self):
        self.start()
        self.assertEqual(self.calls[0], ("/api/services/todo/get_items?return_response", dict(entity_id=TASKS)))
        a, b = self.view()["tasks"]
        self.assertIsNone(a["day"])
        self.assertEqual(b["day"], "2027-07-02")
        self.action("tasks", "tick", "todo/update_item", dict(item="two", status="completed"), id=b["id"], done=True)
        self.assertTrue(self.view()["tasks"][1]["done"])
        self.action("tasks", "tick", "todo/update_item", dict(item="two", status="needs_action"), id=b["id"], done=False)
        self.action("tasks", "remove", "todo/remove_item", dict(item="one"), id=a["id"])
        self.action("tasks", "add", "todo/add_item", dict(item="Tea", due_date="2027-03-15"), text="Tea", day="2027-03-15", who="Sam")
        self.board.setup(self.people)
        self.assertEqual([q["who"] for q in self.view()["tasks"]], [None, "Sam"])
        self.action("shopping", "add", "todo/add_item", dict(item="Cake"), text="Cake")
        self.assertEqual(self.view()["shopping"][0]["text"], "Cake")

    def test_calendar(self):
        self.rows[DATES] = [dict(summary="Holiday", start="2027-07-01", end="2027-07-04"),
                            dict(summary="Class", start="2027-06-30T23:30:00Z", end="2027-07-01T01:30:00Z", recurrence_id="a"),
                            dict(summary="Class", start="2027-07-07T23:30:00Z", end="2027-07-08T01:30:00Z", recurrence_id="b")]
        self.start()
        path, body = self.calls[2]
        self.assertEqual(path, "/api/services/calendar/get_events?return_response")
        self.assertEqual(set(body), {"entity_id", "start_date_time", "end_date_time"})
        a, b, c = self.view()["dates"]
        self.assertEqual((a["end"], a["time"], b["time"], c["day"]), ("2027-07-03", None, "00:30", "2027-07-08"))
        self.no(403, do="board", list="dates", act="remove", id=b["id"])
        self.no(400, do="board", list="dates", act="add", text="Gap", day="2027-03-28", time="01:30")
        self.action("dates", "add", "calendar/create_event", dict(summary="Day", start_date="2027-12-31", end_date="2028-01-01"), text="Day", day="2027-12-31")
        self.action("dates", "add", "calendar/create_event", dict(summary="Tea", start_date_time="2027-07-01T23:30:00+01:00",
                    end_date_time="2027-07-02T00:30:00+01:00"), text="Tea", day="2027-07-01", time="23:30")

    def test_rooms_and_consent(self):
        self.start()
        share = dict(do="board", list="person", act="share", on=True)
        self.assertNotIn("board", self.app.state(self.guest))
        self.no(403, self.guest, **share)
        self.people.access(self.guest, ["lounge"], ["board"])
        self.assertNotIn("board", self.app.state(self.guest))
        self.no(403, self.guest, do="board", list="shopping", act="add", text="Bread")
        self.people.access(self.guest, ["hall"], ["board"])
        self.assertFalse(self.view(self.guest)["sharing"])
        self.assertFalse(self.view()["people"])
        self.no(403, **share)
        self.no(404, **share, id=self.guest)
        self.do(self.guest, **share)
        self.assertEqual(self.view()["people"], [dict(name="Lee", home=True)])
        for state, value in (("not_home", False), ("Secret cafe", None), ("unavailable", None)):
            self.f.s["person.lee"] = (state, {"longitude": 10})
            self.house.poll()
            self.assertIs(self.view()["people"][0]["home"], value)
        for word in ("person.lee", "Secret cafe", TASKS, SHOP, DATES, "longitude"):
            self.assertNotIn(word, json.dumps(self.app.state(self.guest)))
        self.do(self.guest, **{**share, "on": False})
        self.assertFalse(self.view()["people"])

    def test_look_only(self):
        self.start(False)
        self.no(403, do="board", list="shopping", act="add", text="Jam")
        self.people.access(self.guest, ["hall"], ["board"])
        self.no(403, self.guest, do="board", list="person", act="share", on=True)
        self.assertEqual(len(self.calls), 3)

    def test_limits(self):
        self.f.s[TASKS] = ("1", {"supported_features": 1})
        self.f.s[DATES] = ("on", {"supported_features": []})
        self.rows[TASKS] = [None, {}, item(None), item("a", "http://internal.local"), item("b", "a"*2000),
                            item("c", due=[]), item("d", status=[])] + [item(str(i)) for i in range(800)]
        self.rows[SHOP] = None
        self.start()
        b = self.view()
        self.assertEqual(len(b["tasks"]), 100)
        self.assertTrue(b["tasks"][0]["fixed"])
        self.assertTrue(b["options"]["tasks"]["warning"])
        self.assertEqual(b["options"]["shopping"]["warning"], "No reading")
        self.no(403, do="board", list="dates", act="add", text="Trip", day="2027-03-04")
        self.no(403, do="board", list="tasks", act="add", text="Trip", day="2027-03-04")
        self.no(403, do="board", list="tasks", act="tick", id=b["tasks"][1]["id"], done=True)
        self.no(403, do="board", list="tasks", act="remove", id=b["tasks"][1]["id"])

    def test_failures(self):
        self.start()
        self.fail.add(TASKS)
        self.no(502, do="board", list="tasks", act="add", text="Bread")
        self.assertFalse(self.view()["tasks"])
        self.fail.clear()
        self.board.slow()
        self.f.says = 500
        self.house.poll()
        self.assertFalse(self.view()["tasks"])
        self.no(409, do="board", list="tasks", act="add", text="Bread")
        self.t += 130
        self.f.says = 200
        self.house.poll()
        self.assertFalse(self.view()["tasks"])

    def test_slow_change(self):
        self.start()
        send = self.house.send
        checked = []
        def slow(jobs):
            def look():
                self.view()
                checked.append(True)
            thread = threading.Thread(target=look)
            thread.start()
            thread.join(2)
            self.assertTrue(checked)
            send(jobs)
        self.house.send = slow
        self.do(do="board", list="shopping", act="add", text="Bread")
