"""Weekly heating in the home's local time. Only the current setting matters after a gap."""
import hashlib
import json
import os
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from .home import TIME
from .people import No


RETRY = 600  # seconds before a lost message to a heater is sent again


def limits(h):
    return max(7, h.get("min", 15)), h.get("max", 25)


def check(v, h):
    lo, hi = limits(h)
    if type(v) not in (float, int) or not lo <= v <= hi:
        raise No(400, f"Choose a temperature from {lo} to {hi}°")
    return v


def week(days, h):
    if isinstance(days, list) and len(days) == 7:
        for day in days:
            if not isinstance(day, list) or not 1 <= len(day) <= 12:
                raise No(400, "Give each day 1 to 12 times")
            last = ""
            for pair in day:
                if not isinstance(pair, list) or len(pair) != 2 or not isinstance(pair[0], str) or not TIME.fullmatch(pair[0]) or pair[0] <= last:
                    raise No(400, "Put the times in order, with no repeats")
                last = pair[0]
                check(pair[1], h)
        return days
    raise No(400, "Give all seven days, starting with Monday")


def instant(local, zone):
    """First occurrence in autumn. Move missing spring times to the first valid minute."""
    while True:
        at = local.replace(tzinfo=zone, fold=0).timestamp()
        if datetime.fromtimestamp(at, zone).replace(tzinfo=None) == local:
            return at
        local += timedelta(minutes=1)


def times(days, now, zone):
    date = datetime.fromtimestamp(now, zone).date()
    points = {}
    for offset in (-1, 0, 1):
        d = date + timedelta(days=offset)
        for text, v in days[d.weekday()]:
            points[instant(datetime.fromisoformat(f"{d}T{text}"), zone)] = v
    return max((t, v) for t, v in points.items() if t <= now), min((t, v) for t, v in points.items() if t > now)


def fit(p, h):
    lo, hi = limits(h)

    def inside(v):
        return max(lo, min(hi, v)) if type(v) in (int, float) else v
    p["week"] = [[[t, inside(v)] for t, v in day] for day in p["week"]]
    for k in ("away", "hand"):
        if k in p:
            p[k] = inside(p[k])


def learn(p, sample, now, temp, warming):
    """Minutes per degree. Give a sustained rise one tenth of the weight."""
    if temp is None or not warming:
        return None
    if sample:
        elapsed, rise = (now - sample[0]) / 60, temp - sample[1]
        if 0 <= elapsed < 10:
            return sample
        if 10 <= elapsed <= 20 and .2 <= rise <= 3:
            p["rate"] = round(.9 * p["rate"] + .1 * min(90, max(5, elapsed / rise)), 2)
    return now, temp


def hold(p, now, zone, value):
    p["hold"] = times(p["week"], now, zone)[1][0]
    p["hand"] = value
    p.pop("early", None)


def setting(p, now, zone, temp, opened, h):
    (start, value), (end, following) = times(p["week"], now, zone)
    if p.get("until", 0) <= now:
        p.pop("until", None)
        p.pop("away", None)
    if p.get("hold", 0) <= now:
        p.pop("hold", None)
        p.pop("hand", None)
    if opened:
        return "Window open", limits(h)[0], "window"
    if "hold" in p:
        return "Hold until the next time", p["hand"], "hold"
    if "until" in p:
        lower = min(value, p["away"])
        return "Away", lower, f"away {lower}"
    lead = min(90, max(0, following - temp) * p["rate"]) if temp is not None else 0
    if following > value and (p.get("early") == end or end - now <= lead * 60):
        p["early"] = end  # keep warming even as the gap shrinks
        return "Warming early", following, end
    return "Weekly plan", value, start


class Plans:
    def __init__(self, app):
        self.app, self.zone = app, app.home.tz
        folder = app.people.path.parent
        name = "heatplan.json"
        if not app.real:
            if folder.name.startswith("our-home-demo-"):
                folder = Path(__file__).resolve().parent.parent / "my"
            key = hashlib.sha256(json.dumps(app.home.data, sort_keys=True).encode()).hexdigest()[:16]
            name = f"demo-heat-{key}.json"
        self.path = folder / name
        self.rows, self.status, self.samples = {}, {}, {}
        heaters = [r["heating"]["entity"] for r in app.home.rooms.values() if r.get("heating")]
        self.shared = {e for e in heaters if heaters.count(e) > 1}
        self.broken = False
        try:
            if self.path.exists():
                rows = json.loads(self.path.read_text())
                if not isinstance(rows, dict):
                    raise ValueError
                for i, p in rows.items():
                    h = app.home.rooms.get(i, {}).get("heating")
                    if not h or not isinstance(p, dict) or p.get("entity") != h["entity"]:
                        continue
                    fit(p, h)  # the limits in the home file may be narrower now
                    week(p["week"], h)
                    if type(p["on"]) is not bool or not isinstance(p["who"], str) or not 5 <= p["rate"] <= 90:
                        raise ValueError
                    for k in ("until", "hold", "early", "pending", "last", "before", "again"):
                        if k in p and (type(p[k]) not in (int, float) or not 0 <= p[k] <= 253402300799):
                            raise ValueError
                    if "pending" in p and ("before" not in p or "last" not in p): raise ValueError
                    if "until" in p: check(p["away"], h)
                    if "hold" in p: check(p["hand"], h)
                    if not app.real:
                        # Demo people get new ids and heaters start afresh each time.
                        matches = [k for k, person in app.people.all.items() if person["name"] == p.get("demo")]
                        if len(matches) == 1: p["who"] = matches[0]
                        for k in ("slot", "last", "pending", "failed", "before"):
                            p.pop(k, None)
                    self.rows[i] = p
        except (OSError, ValueError, KeyError, TypeError, No):
            self.broken, self.rows = True, {}

    def save(self, rows):
        if self.broken:
            raise No(409, "Check the saved heating plans before making changes")
        try:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=self.path.parent, mode="w", delete=False) as f:
                try:
                    json.dump(rows, f, allow_nan=False)
                    f.flush()
                    os.fsync(f.fileno())
                    f.close()
                    os.replace(f.name, self.path)
                finally:
                    Path(f.name).unlink(missing_ok=True)
            self.rows = rows
        except OSError:
            raise No(500, "Could not save the heating plans") from None

    def view(self, i):
        p = self.rows.get(i, {})
        on = p.get("on", False)
        text = self.status.get(i, "Waiting for the heater" if on else "Plan off")
        if self.broken: text = "Cannot read saved plans"
        elif on and not self.allowed(i, p): text = "Paused · no permission"
        elif on and self.app.real and (self.app.house.say or not self.app.house.fresh()): text = "No contact"
        return dict(on=on, week=p.get("week"), status=text, rate=p.get("rate", 30),
                    hold=p.get("hold"), away=p.get("away") if "until" in p else None, until=p.get("until"))

    def allowed(self, i, p):
        """A plan belongs to the home. It goes on when the person who made it has moved out, so that no heater is left where it was."""
        return bool(self.app.home.allow["change"]) and p["entity"] not in self.shared

    def edit(self, who, rooms, act, days=None, clear=False, away=None, until=None, was=None):
        app, now = self.app, self.app.clock()
        app.change(who, "heating")
        mine, rows = app.people.rooms(who), self.rows.copy()
        if not isinstance(rooms, list) or not 1 <= len(rooms) <= len(mine):
            raise No(400, "Choose rooms for the plan")
        for i in rooms:
            if i not in mine or not (h := app.home.rooms[i].get("heating")):
                raise No(404, "There is no such heating")
            p = self.rows.get(i, {})
            if act != "stop" and app.real and (app.house.say or not app.house.fresh()):
                raise No(409, "No contact with Home Assistant")
            if h["entity"] in self.shared and act != "stop":
                raise No(409, "Give each heater just one room before starting a plan")
            if act == "start":
                if not p.get("on") and clear is not True:
                    raise No(409, "First check that no other schedule runs this heater")
                if was is not None and p.get("week") not in (None, was):
                    raise No(409, "The plan was changed somewhere else meanwhile. Look again")
                kept = {k: p[k] for k in ("away", "until") if p.get("on") and p.get("until", 0) > now}  # a changed point does not end Away
                p = dict(week=week(days, h), on=True, rate=p.get("rate", 30), entity=h["entity"], **kept)
            elif act == "stop":
                if not p: continue
                p = dict(week=p["week"], on=False, rate=p["rate"], entity=h["entity"])
            elif act in ("away", "resume") and p.get("on"):
                p = dict(week=p["week"], on=True, rate=p["rate"], entity=h["entity"])
                if act == "away":
                    try:
                        if not isinstance(until, str) or len(until) != 16: raise ValueError
                        local = datetime.strptime(until, "%Y-%m-%dT%H:%M")
                        if not 0 <= (local.date() - datetime.fromtimestamp(now, self.zone).date()).days <= 366: raise ValueError
                        back = instant(local, self.zone)
                        if back <= now: raise ValueError
                    except ValueError:
                        raise No(400, "Choose a return time within the next year") from None
                    if check(away, h) >= max(v for day in p["week"] for _, v in day):
                        raise No(400, "Choose a lower temperature for Away")
                    p.update(away=away, until=back)
            else:
                raise No(400, "Start a weekly plan first")
            rows[i] = dict(p, who=who)
            if not app.real: rows[i]["demo"] = app.people.person(who)["name"]
        self.save(rows)
        for i in rooms:
            self.samples.pop(i, None)
            self.status.pop(i, None)

    def manual(self, i, v):
        p = self.rows.get(i)
        if p and p["on"]:
            p = p.copy()
            hold(p, self.app.clock(), self.zone, v)
            p["slot"] = "window" if p.get("slot") == "window" else "hold"
            p.pop("failed", None)
            p.pop("last", None)
            p.pop("pending", None)
            self.save({**self.rows, i: p})
            self.status[i] = "Hold until the next time"

    def decide(self, i, raw, now, target, temp, warming, opened, convert, changed=None):
        """Remember the slot before sending. A different reading is a hand change, never a reason to retry."""
        old = self.rows[i]
        p, h = old.copy(), self.app.home.rooms[i]["heating"]
        if target is None:
            self.samples.pop(i, None)
            self.status[i] = "No heater reading"
            return
        silent, opened = opened is None, bool(opened)  # an empty battery in a window must not stop the plan for days
        if "pending" in p:
            if raw == p["last"]:
                p.pop("pending")
                p.pop("failed", None)
            elif raw == p["before"]:
                if 0 <= now - p["pending"] < 45:
                    self.status[i] = "Waiting for the heater"
                    return
                p.update(last=raw, failed=True, again=now + RETRY)
                p.pop("pending")
            else:
                p.pop("pending")
        if "last" not in p and "hold" in p:
            p["last"] = raw
        if "last" in p and raw != p["last"]:
            at = changed if changed is not None and changed <= now else now
            hold(p, at, self.zone, max(limits(h)[0], min(limits(h)[1], target)))
            p.update(last=raw, slot="window" if opened else "hold")
            p.pop("failed", None)
        self.samples[i] = learn(p, self.samples.get(i), now, temp, warming and not opened)
        text, want, slot = setting(p, now, self.zone, temp, opened, h)
        send = None
        # Not confirmed, and still exactly as it was before: a message was lost. Nobody has touched the heater, so ask again.
        lost = p.get("failed") and raw == p.get("last") and now >= p.get("again", 0)
        if slot != p.get("slot") or lost:
            dest = convert(check(want, h))
            if dest is None:
                self.status[i] = "Heater cannot set that temperature"
                return
            p.pop("failed", None)
            p.update(slot=slot, last=raw)
            if raw != dest:
                send = dest
                p.update(before=raw, pending=now, last=dest)
        if p != old:
            self.save({**self.rows, i: p})
        if send is not None and self.app.real: text = "Waiting for the heater"
        self.status[i] = "Heater did not confirm the change. Trying again" if p.get("failed") else text + (" · window sensor silent" if silent else "")
        return send

    def demo(self):
        with self.app.mu:
            app = self.app
            for i, p in self.rows.items():
                if not p["on"] or not self.allowed(i, p): continue
                r = app.home.rooms[i]
                e = r["heating"]["entity"]
                a = app.raw[e]["attributes"]
                v = a["temperature"]
                opened = any(app.word(o["entity"]) == "on" for o in r.get("openings", []))
                want = self.decide(i, v, app.clock(), v, app.temperature(r), a.get("hvac_action") == "heating", opened, lambda x: x)
                if want is not None:
                    app.house.call("temperature", e, value=want)
