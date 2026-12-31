"""The family board. Only the names beside tasks are kept here."""
import hashlib
import json
import os
import re
import threading
import time
from collections import Counter
from datetime import date, datetime, timedelta, timezone

from .home import Wrong
from .link import NoContact
from .people import No
from .real_part import Part

LISTS = ("tasks", "shopping", "dates")
ADD, REMOVE, TICK, DUE = 1, 2, 4, 16
LIMIT, DAYS = 100, 90
PRIVATE = re.compile(r"\w+\.\w+|://|::|(?:[a-f0-9]+:){3}|bearer |token=|@", re.I)


def title(v):
    if isinstance(v, str) and v.strip() and len(v) <= 160 and v.isprintable() and not PRIVATE.search(v):
        return v.strip()


def stamp(value, zone):
    if not isinstance(value, str) or len(value) > 48:
        raise ValueError
    if len(value) == 10:
        return date.fromisoformat(value)
    t = datetime.fromisoformat(value)
    if not t.tzinfo:
        raise ValueError
    return t.astimezone(zone)


def event(q, zone):
    start, end = stamp(q.get("start"), zone), stamp(q.get("end"), zone)
    if type(start) != type(end):
        raise ValueError
    if isinstance(start, datetime):
        if end.timestamp() <= start.timestamp():
            raise ValueError
        return dict(day=start.date().isoformat(), time=start.strftime("%H:%M"),
                    end=end.date().isoformat(), until=end.strftime("%H:%M"))
    if end <= start:
        raise ValueError
    return dict(day=start.isoformat(), time=None, end=(end - timedelta(days=1)).isoformat(), until=None)


def appointment(text, day, at, zone):
    try:
        d = date.fromisoformat(day)
        if not at:
            return dict(summary=text, start_date=day, end_date=(d + timedelta(days=1)).isoformat())
        start = datetime.fromisoformat(day + "T" + at).replace(tzinfo=zone)
        if start.utcoffset() != start.replace(fold=1).utcoffset():
            raise No(400, "The clocks change then. Choose another time")
        end = (start.astimezone(timezone.utc) + timedelta(hours=1)).astimezone(zone)
        return dict(summary=text, start_date_time=start.isoformat(), end_date_time=end.isoformat())
    except (ValueError, OverflowError):
        raise No(400, "Choose another date") from None


class Board(Part):
    parts = {"board", "person"}

    def __init__(self, real):
        super().__init__(real)
        b, p = self.data.get("board", {}), self.data.get("person", {})
        self.room = b.get("room")
        self.lists = {k: b[k] for k in LISTS if isinstance(b.get(k), str) and
                      re.fullmatch(r"calendar\.[a-z0-9_]+" if k == "dates" else r"todo\.[a-z0-9_]+", b[k])}
        self.person = {i: e for i, e in p.items() if isinstance(e, str) and re.fullmatch(r"person\.[a-z0-9_]+", e)} if isinstance(p, dict) else {}
        counts = Counter(self.person.values())
        if any(n > 1 for n in counts.values()) or any(not re.fullmatch("[0-9a-f]{8}", i) for i in self.person):
            raise Wrong("Use one account number for each person")
        if p and (not isinstance(p, dict) or len(p) != len(self.person)):
            raise Wrong("Check the person names in the home file")
        if self.room is not None and (not isinstance(self.room, str) or self.room not in self.home.rooms):
            raise Wrong("The board needs a room in this home")
        if len(set(self.lists.values())) != len(self.lists):
            raise Wrong("Use different lists for tasks and shopping")
        self.sharing, self.cache, self.notes = set(), {}, {}
        self.busy = {k: threading.Lock() for k in LISTS}

    def names(self):
        return {**{e: "Family board, " + k for k, e in self.lists.items()},
                **{e: "Family board, person" for e in self.person.values()}}

    def setup(self, people):
        self.people = people
        self.file = people.path.with_name("board.json")
        if "tasks" in self.lists and self.file.exists():
            try:
                notes = json.loads(self.file.read_text())
                if not isinstance(notes, dict):
                    raise ValueError
            except ValueError:
                raise No(500, "The names in board.json could not be read") from None
            self.notes = {k: v for k, v in notes.items() if isinstance(v, str)}

    def save(self, notes):
        new = self.file.with_suffix(".new")
        try:
            with os.fdopen(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
                json.dump(notes, f)
            new.replace(self.file)
        except OSError:
            raise No(500, "The list changed but the name could not be saved") from None
        self.notes = notes

    def allowed(self, who):
        rooms = self.people.rooms(who)
        return rooms and (self.room is None or self.room in rooms) and self.people.may(who, "board")

    def share(self, actor, on):
        if type(on) is not bool or actor not in self.person or not self.allowed(actor):
            raise No(403, "You cannot share from here")
        if on:
            self.sharing.add(actor)
        else:
            self.sharing.discard(actor)

    def poll(self, t, now, was):
        if self.real.say or not self.real.fresh():
            self.cache.clear()
        for e in self.person.values():
            if e in now:
                v = now[e]["state"]
                now[e] = dict(state=v if v in ("home", "not_home") else None, attributes={})
        for k, e in self.lists.items():
            if not self.online(now.get(e)):
                self.cache.pop(k, None)

    @staticmethod
    def online(s):
        v = s and s.get("state")
        return isinstance(v, str) and v.strip() and v not in ("unknown", "unavailable")

    def slow(self):
        for k in self.lists:
            with self.busy[k]:
                self.read(k)

    def read(self, k):
        e, now = self.lists[k], self.real.clock()
        try:
            if self.real.say or not self.online(self.real.states().get(e)):
                raise NoContact
            if k == "dates":
                start = self.real.local(now).replace(hour=0, minute=0, second=0, microsecond=0)
                rows = self.real.link.do("calendar", "get_events", e, start_date_time=start.isoformat(),
                                         end_date_time=(start + timedelta(days=DAYS)).isoformat())
            else:
                rows = self.real.link.do("todo", "get_items", e)
            if not isinstance(rows, list):
                raise NoContact
            items, ids, warning = self.parse(k, e, rows)
        except NoContact:
            with self.real.lock:
                self.cache.pop(k, None)
            return False
        with self.real.lock:
            if self.real.say or not self.real.fresh() or not self.online(self.real.now.get(e)):
                self.cache.pop(k, None)
                return False
            self.cache[k] = now, time.monotonic(), items, ids, warning
        return True

    def parse(self, k, e, rows):
        items, ids, skipped = [], {}, False
        # Home Assistant also matches a uid against summaries. Never send an ambiguous one.
        def uid(q):
            v = q.get("uid")
            if isinstance(v, str) and 0 < len(v) <= 512 and v.isprintable() and v == v.strip():
                return v
        long_list = len(rows) > 5000
        if long_list:
            rows = rows[:5000]
        counts = Counter(uid(q) for q in rows if isinstance(q, dict))
        summaries = {q["summary"] for q in rows if isinstance(q, dict) and isinstance(q.get("summary"), str)}
        for i, q in enumerate(rows):
            if not isinstance(q, dict) or not (text := title(q.get("summary"))):
                skipped = True
                continue
            row = dict(text=text, id=str(i))
            try:
                if k == "dates":
                    row.update(event(q, self.home.tz))
                else:
                    if q.get("status") not in ("completed", "needs_action"):
                        raise ValueError
                    row["done"] = q["status"] == "completed"
                    if k == "tasks":
                        due = stamp(q["due"], self.home.tz) if q.get("due") is not None else None
                        row.update(day=due.isoformat()[:10] if due else None, who=None)
                    v = uid(q)
                    if not long_list and v and counts[v] == 1 and v not in summaries:
                        row["id"] = hashlib.sha256((e + "/" + v).encode()).hexdigest()[:32]
                        ids[row["id"]] = v
                    else:
                        row["fixed"] = True
            except (TypeError, ValueError, OverflowError, OSError):
                skipped = True
                continue
            items.append(row)
        items.sort(key=lambda r: (r["day"], r["time"] or "") if k == "dates" else r["done"])
        warn = "Some entries could not be shown." if skipped else ""
        if len(items) > LIMIT or long_list:
            warn += " Only part of this list is shown."
        return items[:LIMIT], ids, warn.strip()

    def current(self, k, states):
        s, cached = states.get(self.lists.get(k)), self.cache.get(k)
        if not self.online(s) or not cached or abs(self.real.clock() - cached[0]) > 120 or time.monotonic() - cached[1] > 120:
            return [], {}, 0, "No reading"
        bits = s["attributes"].get("supported_features")
        return cached[2], cached[3], bits if type(bits) is int and 0 <= bits < 2**31 else 0, cached[4]

    def members(self, who):
        rooms = set(self.people.rooms(who))
        return {i: p["name"] for i, p in self.people.all.items() if self.allowed(i) and
                rooms.intersection(self.people.rooms(i)) and title(p["name"])}

    def view(self, who):
        if not self.allowed(who) or not (self.lists or self.person):
            return {}
        members = self.members(who)
        out = dict(options={}, lists=list(self.lists), people=[], names=list(members.values()))
        if who in self.person:
            out["sharing"] = who in self.sharing
        with self.real.lock:
            states = {} if self.real.say else self.real.states()
            for i in members.keys() & self.sharing:
                v = states.get(self.person[i], {}).get("state")
                out["people"].append(dict(name=members[i], home=v == "home" if v in ("home", "not_home") else None))
            for k in LISTS:
                items, _, bits, warn = self.current(k, states)
                out[k] = [dict(r, who=members.get(self.notes.get(r["id"]))) if k == "tasks" else dict(r) for r in items]
                out["options"][k] = dict(add=bool(bits & ADD), due=bool(bits & DUE), tick=bool(bits & TICK),
                                         remove=k != "dates" and bool(bits & REMOVE), warning=warn)
        return {"board": out}

    def change(self, actor, key, action, data):
        if not self.allowed(actor):
            raise No(403, "This board is not in your rooms")
        if key not in self.lists:
            raise No(404, "There is no such list")
        e, name = self.lists[key], data.get("who")
        with self.real.lock:
            items, ids, bits, warn = self.current(key, {} if self.real.say else self.real.states())
            if warn == "No reading":
                raise No(409, "There is no contact with this list")
            if key == "dates" and action != "add":
                raise No(403, "Use your calendar to remove dates")
            if not bits & {"add": ADD, "tick": TICK, "remove": REMOVE}[action]:
                raise No(403, "This list does not allow that change")
            if action == "add":
                text, day = title(data["text"]), data.get("day")
                if not text:
                    raise No(400, "Use plain words without addresses")
                if key == "dates":
                    self.real.act(e, "create_event", **appointment(text, day, data.get("time"), self.home.tz))
                else:
                    if day and not bits & DUE:
                        raise No(403, "This list cannot keep a due date")
                    if name is not None:
                        matches = [i for i, n in self.members(actor).items() if n == name]
                        if len(matches) != 1 or warn:
                            raise No(400, "Choose a unique name on a complete list")
                        name = matches[0]
                    self.real.act(e, "add_item", item=text, **({"due_date": day} if day else {}))
            else:
                i = data["id"]
                if i not in ids or not any(r["id"] == i for r in items):
                    raise No(404, "That item cannot be changed here")
                if action == "tick":
                    self.real.act(e, "update_item", item=ids[i], status="completed" if data["done"] else "needs_action")
                else:
                    self.real.act(e, "remove_item", item=ids[i])
        return key, name

    def send(self, jobs, key, name):
        # Hold only this list's place in the queue while waiting for an answer.
        with self.busy[key]:
            with self.real.lock:
                before = self.cache.pop(key, None)
            if not before or self.real.say or not self.real.fresh():
                raise No(409, "Read the list again before changing it")
            try:
                self.real.send(jobs)
            finally:
                ok = self.read(key)
            if not ok:
                raise No(502, "Change sent, but the list could not be read again")
            _, _, rows, ids, warn = self.cache.get(key, (None, None, [], {}, True))
            _, action, data = jobs[0][1]
            if action == "remove_item" and data["item"] in ids.values():
                raise No(409, "The item is still on the list")
            if action == "update_item":
                changed = next((r for r in rows if ids.get(r["id"]) == data["item"]), None)
                if changed and changed["done"] != (data["status"] == "completed"):
                    raise No(409, "The tick has not changed")
            if key != "tasks":
                return
            notes = {i: n for i, n in self.notes.items() if i in ids or warn}
            if name:
                added = [r["id"] for r in rows if r["id"] in ids and r["id"] not in before[3]
                         and r["text"] == jobs[0][1][2]["item"]]
                if len(added) != 1:
                    raise No(409, "Task sent, but its name could not be matched")
                notes[added[0]] = name
            if notes != self.notes:
                self.save(notes)
