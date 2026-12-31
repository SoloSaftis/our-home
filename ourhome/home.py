"""Reads and checks the home file: floors, rooms, lamps, heaters. Everything the app knows about a home is in that file."""
import json
import math
import re
from pathlib import Path
from zoneinfo import ZoneInfo

KINDS = {"kitchen", "living", "bed", "bath", "hall", "work", "store", "garden"}
FURNITURE = {"bed", "table", "round", "sofa", "desk", "counter", "shelf", "stairs", "shower", "basin", "toilet", "rug", "plant", "chair", "stove"}
RIGHTS = {"heating": "Change the heating", "energy": "See electricity", "activity": "See activity", "locks": "Lock and unlock", "alarm": "Set the alarm"}
DOMAIN = {"light": ("light", "switch"), "heating": ("climate",), "temperature": ("sensor",), "humidity": ("sensor",), "presence": ("binary_sensor",),
          "opening": ("binary_sensor",), "lock": ("lock",), "alarm": ("alarm_control_panel",), "power": ("sensor",)}
KINDS.update(("dressing", "garage", "drive", "lawn", "terrace", "beds", "balcony"))
FURNITURE.update(("car", "bikes", "charger", "path", "tree", "hedge", "sunbed", "pond", "pool", "greenhouse", "planter", "screen"))
FURNITURE.update(("island", "cupboards", "wardrobe", "bath", "armchair", "stool", "nightstand", "sideboard", "drawers", "washer", "picture", "lounge", "firepit", "steps", "planting", "rack", "bench", "tank", "inverter", "extra", "heatpump"))
FITTINGS = {"pendant", "ring", "spots", "panel", "floor", "table", "desk", "strip", "backlight", "skirting", "steps", "soffit", "updown", "beam", "string", "bollard", "post", "spike", "underwater"}
OUTER = {"render", "timber", "stone", "glass"}
RIGHTS.update(board="Use the family board", garden="Water the garden", car="Charge the car", cameras="See the cameras", bell="Answer the doorbells", media="Play music and TV", machines="Use the pool, the robots and the air")
DOMAIN.update(water=("sensor",), heater=("climate",), pump=("switch",), cover=("cover",), mower=("lawn_mower",), vacuum=("vacuum",), bin=("sensor",), blind=("cover",), fan=("fan",), filter=("sensor",), co2=("sensor",), sensor=("binary_sensor",))
DOMAIN.update(weather=("weather",), garage_door=("cover",), sun_roof=("cover",), auto=("switch",), plugged=("binary_sensor",), battery=("sensor",),
              mode=("select",), limit=("number",), valve=("switch",), moisture=("sensor",), grid=("sensor",),
              camera=("camera",), bell=("binary_sensor", "event"), private=("switch",), gate=("cover",), safety=("binary_sensor",), media=("media_player",), ready=("time",),
              tasks=("todo",), shopping=("todo",), dates=("calendar",))
TIME = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]")
ID = re.compile(r"[a-z][a-z0-9_]{0,30}")


class Wrong(ValueError):
    """The home file has mistakes. The message lists every one, in plain words."""


def inside(point, shape):
    x, y = point
    hit = False
    for (x1, y1), (x2, y2) in zip(shape, shape[1:] + shape[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def mistakes(h):
    out, ids = [], {}
    number = lambda v: type(v) is int or type(v) is float and math.isfinite(v)
    point = lambda p: isinstance(p, list) and len(p) == 2 and all(map(number, p))

    def new_id(v, where):
        if not isinstance(v, str) or not ID.fullmatch(v):
            out.append(f"{where}: the id must be small letters, numbers and _, not {v!r}")
        elif v in ids:
            out.append(f"{where}: the id {v!r} is used by {ids[v]} too")
        else:
            ids[v] = where

    def entity(v, kind, where):
        if not isinstance(v, str) or not re.fullmatch(r"[a-z_]+\.[a-z0-9_]+", v) or v.split(".")[0] not in DOMAIN[kind]:
            out.append(f"{where}: {v!r} is not a name of the kind {' or '.join(DOMAIN[kind])}")

    if not isinstance(h, dict) or not isinstance(h.get("floors"), list) or not h["floors"]:
        return ["The file has no floors"]
    if not isinstance(h.get("name"), str) or not h["name"].strip():
        out.append("The home has no name")
    try:
        ZoneInfo(h.get("time_zone", ""))
    except Exception:
        out.append(f"time_zone {h.get('time_zone')!r} is not known. Example: Europe/London")
    for f in h["floors"]:
        fw = f"Floor {f.get('name', '?')}"
        new_id(f.get("id"), fw)
        if not isinstance(f.get("name"), str) or not f["name"].strip():
            out.append(f"Floor {f.get('id', '?')}: no name")
        outside = f.get("outside", False)
        if not isinstance(outside, bool):
            out.append(f"{fw}: outside must be true or false")
        if outside:
            size, corner = f.get("size"), f.get("house")
            if not point(size) or min(size) <= 0:
                out.append(f"{fw}: size needs a positive width and height")
            elif not point(corner) or not all(0 <= x < edge for x, edge in zip(corner, size)):
                out.append(f"{fw}: house needs two numbers inside the plot")
            fall = f.get("fall")
            if fall is not None and not (isinstance(fall, dict) and all(number(fall.get(k)) for k in ("from", "to", "by")) and fall["from"] < fall["to"] and 0 <= fall["by"] <= 1):
                out.append(f"{fw}: fall needs from, to and by. The ground falls at most 1 metre")
        elif "size" in f or "house" in f or "fall" in f:
            out.append(f"{fw}: size, house and fall belong on an outside floor")
        if not f.get("rooms"):
            out.append(f"{fw}: no rooms")
        for r in f.get("rooms", []):
            w = f"{fw}, {r.get('name', '?')}"
            new_id(r.get("id"), w)
            if not isinstance(r.get("name"), str) or not r["name"].strip():
                out.append(f"{w}: no name")
            if not isinstance(r.get("kind"), str) or r.get("kind") not in KINDS:
                out.append(f"{w}: kind must be one of {', '.join(sorted(KINDS))}")
            if "outer" in r and r["outer"] not in OUTER:
                out.append(f"{w}: outer must be one of {', '.join(sorted(OUTER))}")
            shape = r.get("shape")
            good = isinstance(shape, list) and len(shape) >= 3 and all(map(point, shape))
            if not good:
                out.append(f"{w}: shape needs at least three corners, like [[0,0],[4,0],[4,3]]")
            elif outside and point(size) and any(not 0 <= x <= edge for p in shape for x, edge in zip(p, size)):
                out.append(f"{w}: a corner is outside the plot")
            if outside and r.get("heating") is not None:
                out.append(f"{w}: outside rooms have no heating")
            for l in r.get("lights", []):
                lw = f"{w}, {l.get('name', '?')}"
                new_id(l.get("id"), lw)
                entity(l.get("entity"), "light", lw)
                if any(type(l.get(k, False)) is not bool for k in ("dim", "color")) or l.get("color") and not l.get("dim"):
                    out.append(f"{lw}: dim and color must be true or false, and color needs dim")
                if l.get("color") and not str(l.get("entity")).startswith("light."):
                    out.append(f"{lw}: a colour lamp needs a light entity")
                if not l.get("name"):
                    out.append(f"{lw}: no name")
                if not point(l.get("at")):
                    out.append(f"{lw}: 'at' needs two numbers")
                elif good and not inside(l["at"], shape):
                    out.append(f"{lw}: stands outside its room")
                if "fitting" in l and l["fitting"] not in FITTINGS:
                    out.append(f"{lw}: fitting must be one of {', '.join(sorted(FITTINGS))}")
                if not isinstance(l.get("ends", []), list) or not all(map(point, l.get("ends", []))):
                    out.append(f"{lw}: ends needs places, like [[1, 2], [3, 2]]")
                more = l.get("also", [])
                if not isinstance(more, list) or len(more) > 12 or not all(map(point, more)):
                    out.append(f"{lw}: also needs up to 12 more places, like [[1, 2], [3, 2]]")
                elif good and not all(inside(p, shape) for p in more):
                    out.append(f"{lw}: one of the places in also is outside its room")
            q = r.get("heating")
            if q is not None:
                entity(q.get("entity"), "heating", f"{w}, heating")
                lo, hi = q.get("min", 15), q.get("max", 25)
                if not (number(lo) and number(hi) and 5 <= lo < hi <= 30):
                    out.append(f"{w}, heating: min and max must be between 5 and 30 °C. The file is always in Celsius")
                if not point(q.get("at")):
                    out.append(f"{w}, heating: 'at' needs two numbers")
            for k in ("temperature", "humidity", "presence"):
                if k in r:
                    entity(r[k], k, f"{w}, {k}")
            for o in r.get("openings", []):
                new_id(o.get("id"), f"{w}, {o.get('name', '?')}")
                entity(o.get("entity"), "opening", f"{w}, {o.get('name', '?')}")
                if not isinstance(o.get("name"), str) or not o["name"].strip():
                    out.append(f"{w}: an opening has no name")
            for q in r.get("furniture", []):
                if not isinstance(q, dict) or not isinstance(q.get("kind"), str) or q.get("kind") not in FURNITURE or not point(q.get("at")) or not point(q.get("size")) or min(q["size"]) <= 0:
                    out.append(f"{w}: furniture needs a known kind, 'at' and 'size'. Known: {', '.join(sorted(FURNITURE))}")
                elif not number(q.get("turn", 0)) or abs(q.get("turn", 0)) > 360 or not isinstance(q.get("look", "a"), str) or not ID.fullmatch(q.get("look", "a")):
                    out.append(f"{w}: turn is from 0 to 360 degrees, and look is one small word")
            for k, n, what in (("posts", 2, "x, y"), ("poles", 2, "x, y"), ("beams", 4, "from x, y to x, y")):
                if not isinstance(r.get(k, []), list) or not all(isinstance(q, list) and len(q) == n and all(map(number, q)) for q in r.get(k, [])):
                    out.append(f"{w}: each of {k} needs {n} numbers: {what}")
            for k in ("windows", "doors"):
                for q in r.get(k, []):
                    if not (isinstance(q, list) and len(q) == 4 and all(map(number, q))):
                        out.append(f"{w}: each of {k} needs four numbers: from x, y to x, y")
    rooms = {r.get("id") for f in h["floors"] for r in f.get("rooms", [])}
    if not isinstance(h.get("rain", []), list):
        out.append("rain must be a list of roofs")
    else:
        for g in h.get("rain", []):
            if not isinstance(g, dict) or not isinstance(g.get("over"), list) or not g["over"] or not all(isinstance(i, str) and i in rooms for i in g["over"]) or not isinstance(g.get("pipes"), list) or not g["pipes"] or not all(map(point, g["pipes"])) or g.get("to") not in ("drain", "barrel"):
                out.append("rain: each roof needs over (rooms), pipes (places) and to (drain or barrel)")
    for k in h.get("locks", []):
        w = f"Lock {k.get('name', '?')}"
        new_id(k.get("id"), w)
        entity(k.get("entity"), "lock", w)
        if not isinstance(k.get("name"), str) or not k["name"].strip():
            out.append(f"{w}: no name")
        if k.get("room") not in rooms:
            out.append(f"{w}: the room {k.get('room')!r} does not exist")
    if h.get("alarm"):
        entity(h["alarm"].get("entity"), "alarm", "Alarm")
    e = h.get("energy", {})
    if not isinstance(e, dict):
        out.append("Energy needs an object with a power sensor")
        e = {}
    if e:
        entity(e.get("power"), "power", "Energy, power")
        if "price" in e and not (number(e["price"]) and e["price"] >= 0):
            out.append("Energy: price must be a number for one kWh")
        for m in e.get("machines", []):
            if "by" in m and (m["by"] not in ("pool_heat", "pool_pump", "ventilation", "mower", "vacuum") or m["by"].split("_")[0] not in h):
                out.append(f"Machine {m.get('name', '?')}: by must be pool_heat, pool_pump, ventilation, mower or vacuum, and that must be in the file")
            new_id(m.get("id"), f"Machine {m.get('name', '?')}")
            entity(m.get("power"), "power", f"Machine {m.get('name', '?')}")
            if m.get("room") not in rooms:
                out.append(f"Machine {m.get('name', '?')}: the room {m.get('room')!r} does not exist")

    def maybe(item, where, *keys):
        """What a real home may not have. The readings of the demo are made up for it."""
        for key in keys:
            if isinstance(item, dict) and key in item:
                entity(item[key], key, f"{where}, {key}")

    def fields(item, where, keys, device=False):
        if not isinstance(item, dict):
            out.append(f"{where}: expected an object")
            return
        if device:
            new_id(item.get("id"), where)
            if not isinstance(item.get("name"), str) or not item["name"].strip():
                out.append(f"{where}: no name")
            if not isinstance(item.get("room"), str) or item["room"] not in rooms:
                out.append(f"{where}: the room does not exist")
        for key in keys:
            entity(item.get(key), where if key == "entity" else key, f"{where}, {key}")

    def amount(item, key, low, high, whole=False):
        v = item.get(key) if isinstance(item, dict) else None
        if not number(v) or not low <= v <= high or whole and type(v) is not int:
            out.append(f"{key} must be a {'whole ' if whole else ''}number between {low} and {high}")

    for key in ("weather", "garage_door", "sun_roof"):
        if key in h:
            fields(h[key], key, ["entity"], key != "weather")
    maybe(h.get("sun_roof"), "sun_roof", "auto")
    if "car" in h:
        fields(h["car"], "car", ("plugged", "battery", "power", "mode"), True)
        maybe(h["car"], "car", "limit", "ready")
        amount(h["car"], "watts", 1, 100000, True)
        amount(h["car"], "size_kwh", .1, 1000)
    def looks(item, where):
        """A camera hangs somewhere, and looks somewhere."""
        if not isinstance(item, dict):
            return
        if "at" in item and not point(item["at"]):
            out.append(f"{where}: 'at' needs two numbers")
        for key, low, high in (("height", .3, 8), ("turn", 0, 360), ("tilt", -90, 30), ("fov", 30, 120)):
            if key in item and not (number(item[key]) and low <= item[key] <= high):
                out.append(f"{where}: {key} must be a number between {low} and {high}")

    lists = {k: h.get(k, []) for k in ("doorbells", "cameras", "media")}
    for key, rows in lists.items():
        if not isinstance(rows, list):
            out.append(f"{key} must be a list")
            continue
        for row in rows:
            name = f"{key}, {row.get('name', '?') if isinstance(row, dict) else '?'}"
            fields(row, name, {"cameras": ("camera",), "doorbells": ("bell", "camera"), "media": ("media",)}[key], True)
            if not isinstance(row, dict):
                continue
            if key == "media":
                if row.get("kind") not in ("speaker", "shelf", "ceiling", "garden", "tv", "projector"):
                    out.append(f"{name}: kind must be speaker, shelf, ceiling, garden, tv or projector")
                places = row.get("at")
                if "at" in row and (not isinstance(places, list) or not places or not all(isinstance(q, list) and len(q) == 4 and all(map(number, q)) for q in places)):
                    out.append(f"{name}: 'at' needs places, each with x, y, height and turn")
                continue
            looks(row, name)
            maybe(row, name, "private")
            if key == "cameras":
                if type(row.get("only_away", False)) is not bool:
                    out.append(f"{name}: only_away must be true or false")
                if row.get("only_away") and not h.get("alarm"):
                    out.append(f"{name}: only_away needs an alarm that knows when nobody is home")
                if not isinstance(row.get("sees", []), list) or not all(q in ids for q in row.get("sees", [])):
                    out.append(f"{name}: sees needs the ids of doorbells")
            else:
                if "way" in row and (not isinstance(row["way"], list) or len(row["way"]) < 2 or not all(map(point, row["way"]))):
                    out.append(f"{name}: way needs at least two places on the plot, the last one in front of the bell")
                if row.get("lamp") is not None and row["lamp"] not in ids:
                    out.append(f"{name}: the lamp {row['lamp']!r} does not exist")
                if row.get("opens") is not None and row["opens"] not in ids and row["opens"] != "gate":
                    out.append(f"{name}: opens must be a lock or the gate")
    if "gate" in h:
        fields(h["gate"], "gate", ("gate",), True)
        maybe(h["gate"], "gate", "safety")
        g = h["gate"] if isinstance(h["gate"], dict) else {}
        if "leaves" in g and (not isinstance(g["leaves"], list) or len(g["leaves"]) != 2 or not all(map(point, g["leaves"]))):
            out.append("gate: leaves needs two places, one hinge on each side")
        bells = [b.get("id") for b in lists["doorbells"] if isinstance(b, dict)] if isinstance(lists["doorbells"], list) else []
        if any(k in g and g[k] not in bells for k in ("bell", "door_bell")):
            out.append("gate: bell and door_bell must be doorbells")
    if "pool" in h:
        fields(h["pool"], "pool", ("water", "heater", "pump", "cover"), True)
        amount(h["pool"], "heat_watts", 100, 20000, True)
        amount(h["pool"], "pump_watts", 10, 5000, True)
        amount(h["pool"], "m3", 1, 1000)
    for key, keys in (("mower", ("battery",)), ("vacuum", ("battery", "bin"))):
        if key in h:
            fields(h[key], key, (key,), True)
            maybe(h[key], key, *keys)
            dock = h[key].get("dock") if isinstance(h[key], dict) else None
            if isinstance(h[key], dict) and "dock" in h[key] and (not isinstance(dock, list) or len(dock) != 3 or not all(map(number, dock))):
                out.append(f"{key}: dock needs x, y and the way it faces in degrees")
    if "ventilation" in h:
        fields(h["ventilation"], "ventilation", ("fan",), True)
        maybe(h["ventilation"], "ventilation", "filter")
        amount(h["ventilation"], "watts", 1, 5000, True)
    for key, keys in (("blinds", ("blind",)), ("safety", ("sensor",)), ("air", ("co2",))):
        rows = h.get(key, [])
        if not isinstance(rows, list):
            out.append(f"{key} must be a list")
            continue
        for row in rows:
            fields(row, key, keys, key != "air")
            if key == "air" and isinstance(row, dict) and row.get("room") not in rooms:
                out.append("air: the room does not exist")
            if key == "safety" and isinstance(row, dict) and row.get("kind") not in ("water", "smoke"):
                out.append("safety: kind must be water or smoke")
    def timed(z):
        """A zone that can be started in a real home has something in Home Assistant that closes it."""
        if not isinstance(z, dict) or not {"limit", "script", "automation"} & z.keys():
            return
        who = f"watering, {z.get('name', '?')}"
        if z.get("limit") not in ("script", "rainmachine"):
            out.append(f"{who}: limit must be script or rainmachine")
        for key in ("automation", *(["script"] if z.get("limit") == "script" else [])):
            if not isinstance(z.get(key), str) or not re.fullmatch(key + r"\.[a-z0-9_]+", z[key]):
                out.append(f"{who}: {key} must be the name of its own {key}. See docs/WATERING.md")
        if type(z.get("minutes")) is int and z["minutes"] > 60:
            out.append(f"{who}: a zone that can be started may run for 60 minutes at most")

    if type(h.get("watering_one", True)) is not bool:
        out.append("watering_one must be true or false")
    if not isinstance(h.get("watering", []), list):
        out.append("watering must be a list of zones")
    else:
        for zone in h.get("watering", []):
            fields(zone, "watering", ("valve",), True)
            maybe(zone, "watering", "moisture")
            amount(zone, "minutes", 1, 1440, True)
            timed(zone)
    if any(isinstance(b, dict) and type(b.get("sure", True)) is not bool for b in h.get("blinds", []) if isinstance(h.get("blinds", []), list)):
        out.append("blinds: sure must be true or false")
    if "solar" in e:
        fields(e["solar"], "solar", ["power"])
        amount(e["solar"], "peak", 1, 100000)
    if "grid" in e:
        entity(e["grid"], "grid", "Energy, grid")
    if "sell" in e:
        amount(e, "sell", 0, 100000)
    if "board" in h:
        fields(h["board"], "board", ())
        maybe(h["board"], "board", "tasks", "shopping", "dates")
    board = h.get("demo_board", {})
    people = h.get("demo_people", [])
    if not isinstance(people, list) or not all(isinstance(p, dict) and isinstance(p.get("name"), str) and p["name"].strip() for p in people):
        out.append("demo_people: each person needs a name")
        people = []
    names = [p["name"] for p in people]
    if not isinstance(board, dict):
        out.append("demo_board needs lists of tasks, shopping or dates")
    else:
        for key, rows in board.items():
            if key not in ("tasks", "shopping", "dates") or not isinstance(rows, list) or len(rows) > 100:
                out.append(f"demo_board: use tasks, shopping or dates with up to 100 rows each ({key})")
                continue
            for row in rows:
                valid, text = True, row
                if key != "shopping":
                    if not isinstance(row, list) or len(row) != 3:
                        out.append(f"demo_board {key}: each row needs three parts")
                        continue
                    text, a, b = row
                    days = b if key == "tasks" else a
                    valid = type(days) is int and abs(days) <= 36500 or key == "tasks" and days is None
                    if key == "tasks":
                        valid = valid and (a is None or a in names)
                    else:
                        valid = valid and (b is None or isinstance(b, str) and TIME.fullmatch(b))
                if not valid or not isinstance(text, str) or not text.strip() or len(text) > 80:
                    out.append(f"demo_board {key}: check the text (1 to 80 characters), person, whole days and time (HH:MM)")
    for k, v in (h.get("allow") or {}).items():
        if k not in ("change", "locks", "alarm", "automations") or not isinstance(v, bool):
            out.append("allow: only change, locks, alarm and automations, each true or false")
    return out


def placed(h):
    """Cameras and gates that nobody has placed yet hang in the middle of their room, until somebody does."""
    shapes = {r["id"]: r["shape"] for f in h["floors"] for r in f["rooms"]}

    def middle(room):
        xs, ys = zip(*shapes[room])
        return [round((min(xs) + max(xs)) / 2, 2), round((min(ys) + max(ys)) / 2, 2)]
    for c in [*h.get("cameras", []), *h.get("doorbells", [])]:
        for k, v in dict(at=middle(c["room"]), height=2.3, turn=0, tilt=-20, fov=90).items():
            c.setdefault(k, v)
    for b in h.get("doorbells", []):
        x, y = b["at"]
        b.setdefault("way", [[x, y + 3], [x, y + 1]])
    for m in h.get("media", []):
        m.setdefault("at", [[*middle(m["room"]), 1, 0]])
    for key in ("mower", "vacuum"):
        if key in h:
            h[key].setdefault("dock", [*middle(h[key]["room"]), 0])
    if "gate" in h:
        x, y = middle(h["gate"]["room"])
        h["gate"].setdefault("leaves", [[x - 1.5, y], [x + 1.5, y]])
    return h


def pretend(h):
    """For the demo only: a made-up name for each part that this home does not have, so that it can be shown."""
    for key, kind, rows in (("private", "switch", h.get("cameras", [])), ("moisture", "sensor", h.get("watering", [])), ("safety", "binary_sensor", [h.get("gate")]),
                            ("auto", "switch", [h.get("sun_roof")]), ("filter", "sensor", [h.get("ventilation")]), ("battery", "sensor", [h.get("mower"), h.get("vacuum")]), ("limit", "number", [h.get("car")]), ("ready", "time", [h.get("car")]),
                            ("tasks", "todo", [h.get("board")]), ("shopping", "todo", [h.get("board")]), ("dates", "calendar", [h.get("board")]), ("bin", "sensor", [h.get("vacuum")])):
        for i, row in enumerate(rows):
            if row:
                row.setdefault(key, f"{kind}.demo_pretend_{key}_{row.get('id', i)}")
    # A robot drives in the demo only where the drawing has a lawn, or a floor, for it.
    if "mower" in h and not any(r["kind"] == "lawn" for f in h["floors"] if f.get("outside") for r in f["rooms"]):
        del h["mower"]
    if "vacuum" in h and not any(inside(h["vacuum"]["dock"][:2], r["shape"]) and r["kind"] != "garage" for f in h["floors"] if not f.get("outside") for r in f["rooms"]):
        del h["vacuum"]
    return h


class Home:
    def __init__(self, data):
        wrong = mistakes(data)
        if wrong:
            raise Wrong("\n".join(wrong))
        self.data = placed(data)
        self.name, self.tz = data["name"], ZoneInfo(data["time_zone"])
        self.allow = {"change": False, "locks": False, "alarm": False, "automations": False, **(data.get("allow") or {})}  # what is not said is not allowed
        self.rooms = {r["id"]: {**r, "floor": f["id"]} for f in data["floors"] for r in f["rooms"]}
        self.lights = {l["id"]: {**l, "room": r["id"]} for r in self.rooms.values() for l in r.get("lights", [])}
        self.locks = {k["id"]: k for k in data.get("locks", [])}
        self.car, self.door, self.roof = data.get("car"), data.get("garage_door"), data.get("sun_roof")
        self.gate = {**data["gate"], "entity": data["gate"]["gate"]} if "gate" in data else None
        self.zones = {z["id"]: z for z in data.get("watering", [])}
        self.outside = {r["id"] for f in data["floors"] for r in f["rooms"] if f.get("outside") or r["kind"] in ("garage", "balcony")}  # as warm as the air outside
        self.alarm = data.get("alarm")
        self.energy = data.get("energy") or {}
        self.machines = {m["id"]: m for m in self.energy.get("machines", [])}

    @classmethod
    def read(cls, path):
        try:
            return cls(json.loads(Path(path).read_text(encoding="utf8")))
        except json.JSONDecodeError as e:
            raise Wrong(f"{path} is not valid JSON: line {e.lineno}, {e.msg}")
