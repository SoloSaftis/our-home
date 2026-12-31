"""Timed watering. Home Assistant or the controller owns the limit even if we go away."""
import math
import re
import threading
from datetime import datetime

from .home import Wrong
from .people import No
from .real_machines import number, sensor, switch
from .real_part import Part


def named(e, kind):
    return isinstance(e, str) and e != kind + ".all" and re.fullmatch(kind + r"\.[a-z0-9_]{1,200}", e)


def changed(row, t):
    v = row["attributes"].get("_changed")
    if isinstance(v, str) and 19 <= len(v) <= 40:
        try:
            d = datetime.fromisoformat(v)
            if d.tzinfo and 0 < d.timestamp() <= t:
                return int(d.timestamp())
        except (ValueError, OverflowError, OSError):
            pass


class Water(Part):
    parts = {"watering", "watering_one"}

    def __init__(self, real):
        super().__init__(real)
        self.zones = self.home.zones
        self.valves = {z["valve"] for z in self.zones.values()}
        self.limited, self.runs, self.entities = {}, {}, None
        self.one = self.data.get("watering_one", True) is not False

    def names(self):
        if self.entities is not None:
            return self.entities
        out = {}
        for i, z in self.zones.items():
            e = z["valve"]
            if e == "switch.all" or e in out or e in self.real.names:
                raise Wrong("Give each watering valve its own switch")
            out[e] = z["name"] + ", valve"
            if "moisture" in z:
                out[z["moisture"]] = z["name"] + ", soil"
            if not named(z.get("automation"), "automation") or not 1 <= z["minutes"] <= 60:
                continue
            if z.get("limit") == "script" and named(z.get("script"), "script"):
                if z["script"] in out:
                    raise Wrong("Give each watering zone its own script")
                out[z["script"]] = z["name"] + ", timed watering"
            elif z.get("limit") != "rainmachine":
                continue
            out[z["automation"]] = z["name"] + ", safety stop"
            if z["automation"] in (other["automation"] for other in self.limited.values()):
                raise Wrong("Give each watering zone its own safety stop")
            self.limited[i] = z
        self.entities = out
        return out

    def weather(self, now):
        row = now.get(self.data.get("weather", {}).get("entity"), {})
        if row.get("state") in ("rainy", "pouring", "lightning-rainy", "snowy", "snowy-rainy", "hail"):
            return "Rain, snow or hail"
        a = row.get("attributes", {})
        v, unit = number(a.get("temperature"), -150, 400), a.get("temperature_unit", self.real.unit)
        if v is not None and (unit == "°C" and v <= 0 or unit == "°F" and v <= 32 or unit == "K" and v <= 273.15):
            return "It is freezing"

    def wait(self, i, now):
        if i not in self.limited:
            return "Look only. Set a time limit and a safety stop"
        z = self.limited[i]
        if not now:
            return "No contact with Home Assistant"
        if switch(now, z["automation"]) is not True:
            return "Check that the safety stop is on"
        if i not in self.runs and z["limit"] == "script" and switch(now, z["script"]) is not False:
            return "The watering script is busy or unavailable"
        if self.one and any(j != i and (j in self.runs or switch(now, other["valve"]) is not False)
                            for j, other in self.zones.items()):
            return "Cannot start watering now"
        return self.weather(now)

    def current(self):
        return {} if self.real.say is not None else self.real.states()

    def view(self, mine):
        rows = []
        with self.real.lock:
            now, t = self.current(), self.real.clock()
            for i, z in self.zones.items():
                if z["room"] not in mine:
                    continue
                on, run = switch(now, z["valve"]), self.runs.get(i, {})
                end = run.get("end")
                rows.append(dict(id=i, name=z["name"], room=z["room"], on=on, minutes=z["minutes"], last=None,
                                 moisture=sensor(now, z.get("moisture")), since=changed(now[z["valve"]], t) if on else None, end=end,
                                 left=max(0, math.ceil(end - t)) if on and end else None, overdue=bool(on and end and t >= end),
                                 stop=i in self.limited, wait=self.wait(i, now), warning=run.get("warning")))
        return dict(watering=rows, watering_wait=None) if rows else {}

    def change(self, i, on):
        if i not in self.limited or not self.home.allow["change"]:
            raise No(403, "Watering is look only. Check the time limit and safety stop")
        z = self.limited[i]
        # App collects these calls under its lock and sends them afterwards.
        with self.real.lock:
            now, t = self.current(), self.real.clock()
            if not now and (on or self.real.say is not None or not self.real.fresh()):
                raise No(409, "No contact with Home Assistant. Check the tap")
            if not on:
                self.real.act(z["valve"], "turn_off")
                if i in self.runs:
                    self.runs[i]["stop"] = True
                return
            if i in self.runs or switch(now, z["valve"]) is not False:
                raise No(409, "Wait for the valve to report closed")
            if reason := self.wait(i, now):
                raise No(409, reason)
            if z["limit"] == "script":
                self.real.act(z["script"], "turn_on", variables={"minutes": z["minutes"]})
            else:
                self.real.act(z["valve"], "start_zone", zone_run_time=60 * z["minutes"])
            # Reserve before the request leaves. Even a lost reply may mean water is running.
            self.runs[i] = dict(start=t, end=t + 60 * z["minutes"], seen=False, stop=False, busy=False)

    def poll(self, t, now, was):
        for i, run in list(self.runs.items()):
            z = self.limited[i]
            on = switch(now, z["valve"])
            if on is not False and t >= run["end"]:
                run["warning"] = "Closure unconfirmed. Check the tap"
            if on:
                run["seen"] = True
                if self.weather(now) or switch(now, z["automation"]) is not True:
                    run.update(stop=True, warning="Safety stop requested. Check the tap")
            elif on is False and not run["busy"] and (run["seen"] or t >= run["end"]):
                del self.runs[i]
            elif not run["seen"] and t - run["start"] >= 15 and not run["stop"]:
                run.update(stop=True, warning="Start unconfirmed. Check the tap")

    def close_due(self):
        """After a poll, let a slow switch answer in its own time."""
        due = []
        with self.real.lock:
            for i, run in self.runs.items():
                if run["busy"] or not run["stop"] and self.real.clock() < run["end"]:
                    continue
                if not run.get("tried") or switch(self.real.now, self.limited[i]["valve"]) is not False:
                    run["tried"] = True
                    run["busy"] = True
                    due.append((i, run))
        for item in due:
            threading.Thread(target=self.close, args=item, daemon=True).start()

    def close(self, i, run):
        try:
            if self.home.allow["change"]:
                self.real.act(self.limited[i]["valve"], "turn_off")
        except No:
            with self.real.lock:
                run["warning"] = "Stop failed. Turn off the tap and check the valve"
        finally:
            with self.real.lock:
                run["busy"] = False
