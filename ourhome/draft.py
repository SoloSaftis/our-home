"""A first drawing from the floors and areas in Home Assistant."""
import re
import unicodedata

from .home import mistakes
from .furnish import furnish

KIND = [("drive", "driveway drive"), ("beds", "vegetable allotment flowerbed"), ("dressing", "dressing wardrobe"),
        ("bath", "bath toilet wc shower washroom restroom"), ("kitchen", "kitchen pantry"), ("bed", "bed nursery kids child guest"), ("living", "living lounge dining family tv sitting"),
        ("work", "office study work hobby library"), ("garage", "garage carport"), ("store", "store storage basement cellar attic laundry utility closet technical"), ("terrace", "terrace patio deck veranda porch"),
        ("balcony", "balcony"), ("lawn", "lawn"), ("garden", "garden yard outside outdoor"), ("hall", "hall entrance entry stairs corridor landing hallway")]
OUT = {"garden", "terrace", "drive", "beds", "lawn"}
OPENS = ("door", "window", "garage_door", "opening")
COLOR = {"hs", "rgb", "xy", "rgbw", "rgbww"}
NOT_ROOM = re.compile(r"cpu|processor|battery|chip|device_temp|internal|freezer|fridge|oven|water|flow|target")
ELSEWHERE = re.compile(r"outside|outdoor|backyard|garden|exterior|freezer|fridge")


def draft(name, zone, areas, states):
    """Gives the home file, and what a person should look at."""
    used, notes, yards = set(), [], set()
    states = {e: row for e, row in states.items() if isinstance(e, str) and re.fullmatch(r"[a-z_]+\.[a-z0-9_]+", e)}

    def new(text, start="r"):
        s = re.sub(r"[^a-z0-9]+", "_", unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()).strip("_") or start
        s = (s if s[0].isalpha() else start + "_" + s)[:24].rstrip("_")
        i, k = s, 2
        while i in used:
            i, k = f"{s}_{k}", k + 1
        used.add(i)
        return i

    def about(e):
        row = states.get(e)
        a = row.get("attributes") if isinstance(row, dict) else None
        return a if isinstance(a, dict) else {}

    def title(e):
        name = about(e).get("friendly_name")
        return name.strip()[:60] if isinstance(name, str) and name.strip() else e.split(".")[1].replace("_", " ")[:60]

    def one(things, room, kind, what):
        rows = [e for e in things if e.startswith("sensor.") and about(e).get("device_class") == kind and not NOT_ROOM.search(e)]
        rows.sort(key=lambda e: bool(ELSEWHERE.search(e)))
        if len(rows) > 1:
            notes.append(f"{room}: more than one {what}. Chosen: {rows[0]}. Others: {', '.join(rows[1:6])}")
        if rows:
            if room not in yards:
                doubt(room, rows[0], what)
        return rows[0] if rows else None

    def doubt(room, e, what):
        if ELSEWHERE.search(e):
            notes.append(f"{room}: {e} is used as its {what}, but by its name it may be somewhere else. Take it out of the file if so")

    levels, locks, blinds, placed = {}, [], [], set()
    on = {a: f["id"] for f in areas.get("floors", []) for a in f["areas"]}  # from the floor to its areas: floor_id() in Home Assistant can miss one
    called = {f["id"]: f["name"] for f in areas.get("floors", [])}
    # Reserve room ids before the devices. A lamp can share its room's name.
    ids = {a["id"]: new(a["id"]) for a in sorted(areas["areas"], key=lambda a: str(a["id"]))}
    position = {a: i for f in areas.get("floors", []) for i, a in enumerate(f["areas"])}
    for a in sorted(areas["areas"], key=lambda a: (position.get(a["id"], 0), str(a["id"]))):
        levels.setdefault(on.get(a["id"]), []).append(a)
    order = [f for f in called if f in levels] + ([None] if None in levels else [])
    floors, grounds = [], []
    for f in order:
        rooms = []
        for a in levels[f]:
            raw = a.get("things")
            things = [e for e in raw if isinstance(e, str) and re.fullmatch(r"[a-z_]+\.[a-z0-9_]+", e)] if isinstance(raw, list) else []
            placed.update(things)
            label = str(a.get("name") or "").strip()[:60] or "Room"
            kind = next((k for k, words in KIND if any(re.search(rf"\b{w}", label.lower()) or w in label.lower() and len(w) > 4 for w in words.split())), "living")
            notes.append(f"{label}: guessed {kind} from the name")
            outside = kind in OUT
            if outside:
                yards.add(label)
            r = dict(id=ids[a["id"]], name=label, kind=kind)
            for e in things:
                if not e.startswith("light."):
                    continue
                raw = about(e).get("supported_color_modes")
                modes = {m for m in raw if isinstance(m, str)} if isinstance(raw, list) else set()
                l = dict(id=new(e.split(".")[1], "l"), name=title(e), entity=e)
                if modes - {"onoff", "unknown"}:
                    l["dim"] = True
                if modes & COLOR:
                    l["color"] = True
                r.setdefault("lights", []).append(l)
            for k, what in (("temperature", "thermometer"), ("humidity", "humidity sensor")):
                if (e := one(things, label, k, what)):
                    r[k] = e
            heaters = [e for e in things if e.startswith("climate.")]
            if heaters and outside:
                notes.append(f"{label}: left out the heating because this looks like an outdoor area")
            if heaters and not outside:
                r["heating"] = dict(entity=heaters[0])
                if len(heaters) > 1:
                    notes.append(f"{label}: more than one heater. Chosen: {heaters[0]}. Others: {', '.join(heaters[1:6])}")
            here = [e for e in things if e.startswith("binary_sensor.") and about(e).get("device_class") in ("occupancy", "presence", "motion")]
            if here:
                here.sort(key=lambda e: bool(ELSEWHERE.search(e)))
                r["presence"] = here[0]
                if len(here) > 1:
                    notes.append(f"{label}: more than one movement sensor. Chosen: {here[0]}. Others: {', '.join(here[1:6])}")
                if not outside:
                    doubt(label, here[0], "movement sensor")
            opens = [e for e in things if e.startswith("binary_sensor.") and about(e).get("device_class") in OPENS]
            if opens:
                r["openings"] = [dict(id=new(e.split(".")[1], "o"), name=title(e), entity=e) for e in opens]
            locks += [dict(id=new(e.split(".")[1], "k"), name=title(e), entity=e, room=r["id"]) for e in things if e.startswith("lock.")]
            blinds += [dict(id=new(e.split(".")[1], "b"), name=title(e), room=r["id"], blind=e) for e in things if e.startswith("cover.") and about(e).get("device_class") in ("blind", "shade", "curtain", "shutter")]
            (grounds if outside else rooms).append(r)
        if rooms:
            label = called.get(f) or ("Home" if len(order) == 1 else "Not on a floor")
            floors.append(dict(id=new(f or "home", "f"), name=str(label)[:60], rooms=rooms))
    if floors or grounds:
        plan(floors, grounds, new, notes)
    h = dict(name=str(name).strip()[:60] or "Our home", time_zone=zone, allow={"change": False, "locks": False, "alarm": False, "automations": False}, floors=floors)
    if floors:
        notes.extend(furnish(h))
        for f in floors:
            for r in f["rooms"]:
                if r["kind"] == "kitchen" and len(r["lights"]) == 1 and any(q["kind"] == "island" for q in r["furniture"]):
                    r["lights"][0]["fitting"] = "pendant"
    if locks:
        h["locks"] = locks
    if blinds:
        h["blinds"] = blinds
    if (alarm := sorted(e for e in states if e.startswith("alarm_control_panel."))):
        h["alarm"] = {"entity": alarm[0]}
        if len(alarm) > 1:
            notes.append(f"Several alarms. Check the choice of {alarm[0]}")
    if (sky := sorted(e for e in states if e.startswith("weather."))):
        h["weather"] = {"entity": sky[0]}
        if len(sky) > 1:
            notes.append(f"Several weather reports. Check the choice of {sky[0]}")
    others = {k: sum(e.startswith(k + ".") for e in states) for k in ("camera", "media_player", "vacuum", "lawn_mower", "todo", "calendar", "valve", "fan")}
    if floors and any(others.values()):
        notes.append("Seen in Home Assistant but not put in the file: " + ", ".join(f"{k} ({n})" for k, n in others.items() if n) + ". The names: python3 -m ourhome names camera. How to add them: docs/HOME-FILE.md, With a real home")
    if not floors:
        notes.append("There are no areas in Home Assistant. Make them there first, under Settings, Areas, labels & zones, and put the devices in them")
    if (loose := sorted(e for e in states if e.split(".")[0] in ("light", "climate", "lock") and e not in placed)) and floors:
        notes.append(f"Not in any area, so not in the file: {', '.join(loose[:12])}" + (f" and {len(loose) - 12} more" if len(loose) > 12 else ""))
    power = [e for e in states if e.startswith("sensor.") and about(e).get("device_class") == "power"]
    if power:
        notes.append(f"Electricity is left out, because only you know which meter is for the whole home. These measure power: {', '.join(sorted(power)[:12])}" + (f" and {len(power) - 12} more" if len(power) > 12 else "") + ". Write the right one under energy, power")
    return h, notes, mistakes(h) if floors else []


# Length along the hall. Both rows are 4.6 metres from hall to window.
LENGTH = dict(living=5.4, kitchen=4.6, garage=6, bed=4, work=3.6, bath=2.6,
              store=2.4, dressing=2.5, balcony=3.6, hall=2.6)


def rectangle(r, x, y, w, d):
    a, b = round(x + w, 2), round(y + d, 2)
    r.update(shape=[[x, y], [a, y], [a, b], [x, b]], doors=[], windows=[], furniture=[])
    lamps = r.setdefault("lights", [])
    across = min(4, len(lamps))
    for i, lamp in enumerate(lamps):
        rows = -(-len(lamps) // across)
        u, v = (i % across + .5) / across, (i // across + .5) / rows
        if r["kind"] == "hall":
            u, v = .2, (i + .5) / len(lamps)
        if r["kind"] in OUT | {"balcony"}:
            u, v = (i + .5) / len(lamps), 1 - .2 / d
        lamp["at"] = [round(x + w * u, 4), round(y + d * v, 4)]
    if "heating" in r:
        r["heating"]["at"] = [round(x + w / 2, 2), round(y + .2, 2)]


def plan(floors, grounds, new, notes):
    notes.append("The floor order, sizes, walls, finishes, door swings, windows, stairs, garden, furniture, lamp fittings and device positions are guesses. Check them against your plan. Unassigned indoor areas come last.")

    def extra(rooms, name, kind):
        r = dict(id=new(name), name=name, kind=kind)
        rooms.append(r)
        notes.append(f"Added {name} ({r['id']}) for the drawing only")
        return r

    if not floors:
        floors.append(dict(id=new("home"), name="Home", rooms=[]))
    multi = len(floors) > 1
    hall_width = 4.1 if multi else 2.5
    right = round(4.6 + hall_width, 2)
    plans = []
    for f in floors:
        rooms = f["rooms"]
        hall = min((r for r in rooms if r["kind"] == "hall"), key=lambda r: r["id"], default=None)
        if not hall:
            hall = extra(rooms, "Hall" if f is floors[0] else "Landing", "hall")
        rows, lengths = [[], []], [0, 0]
        for r in sorted((r for r in rooms if r is not hall), key=lambda r: (-LENGTH[r["kind"]], r["id"])):
            i = int(lengths[0] > lengths[1])
            rows[i].append(r)
            lengths[i] += LENGTH[r["kind"]]
        plans.append((f, hall, rows, lengths))

    # Align the rear walls where the floors are close in size. Keep a
    # setback for a much smaller upper floor, and room for both landings.
    depths = []
    for _, _, _, lengths in plans:
        depth = round(max(7.2 if multi else 4.2, *lengths), 2)
        if depths and depth < depths[-1] <= depth * 1.45:
            depth = depths[-1]
        depths.append(depth)

    # Work downwards so even a much busier upper floor fits.
    depth, sides = 0, 1
    above = [[], []]
    for (f, hall, rows, lengths), wanted in reversed(list(zip(plans, depths))):
        rooms = f["rooms"]
        balcony_doors = []
        sides = max(sides, sum(bool(row) for row in rows))
        depth = max(depth, wanted)
        for i in range(sides):
            row = rows[i]
            while not row or depth - lengths[i] > 6:
                row.append(extra(rooms, "Spare room", "work"))
                lengths[i] += LENGTH["work"]
            row.sort(key=lambda r: r["kind"] == "balcony")
            wall, edge = (right, round(right + 4.6, 2)) if i else (4.6, 0)
            # A wall at a setback or beside a balcony can rest on a
            # partition below. Move the nearest joint if both rooms fit.
            cuts, total = [0], 0
            for r in row[:-1]:
                total += LENGTH[r["kind"]]
                cuts.append(round(total * depth / lengths[i], 2))
            cuts.append(depth)
            for target in above[i]:
                j = min(range(len(cuts)), key=lambda j: abs(target - cuts[j]))
                if 0 < j < len(row) and abs(target - cuts[j]) < 1.5:
                    if target - cuts[j - 1] >= .85 * LENGTH[row[j - 1]["kind"]] and cuts[j + 1] - target >= .85 * LENGTH[row[j]["kind"]]:
                        cuts[j] = target
            above[i] = [depth] + [y for r, y in zip(row, cuts) if r["kind"] == "balcony"]
            for r, y, end in zip(row, cuts, cuts[1:]):
                k = r["kind"]
                d = round(end - y, 2)
                rectangle(r, min(wall, edge), y, 4.6, d)
                r["outer"] = "stone" if k == "garage" else "timber" if k in ("work", "kitchen") else "render"
                r["doors"] = [[wall, round(y + d - 1.2, 2), wall, round(y + d - .3, 2)]]
                if k == "balcony":
                    balcony_doors.extend(r["doors"])
                    r.update(doors=[], posts=[])
                else:
                    half = min(1.65, d * (.22 if k in ("bath", "store", "garage") else .32))
                    r["windows"] = [[edge, round(y + d / 2 - half, 2), edge, round(y + d / 2 + half, 2)]]
                    # Return the glazing around the corner of the house.
                    if not y or r is row[-1]:
                        face = 0 if not y else depth
                        direction = -1 if i else 1
                        r["windows"].append([round(edge + .32 * direction, 2), face, round(edge + 1.32 * direction, 2), face])
        width = round(right + (4.6 if sides == 2 else 0), 2)
        rectangle(hall, 4.6, 0, hall_width, depth)
        hall.update(outer="timber", doors=balcony_doors)
        centre = round(4.6 + hall_width / 2, 2)
        if multi:
            hall["furniture"].append(dict(kind="stairs", at=[6.1, 1.6], size=[1.1, 4], rails=["left", "right"]))
        if f is floors[0]:
            hall["doors"].append([round(centre - .5, 2), 0, round(centre + .5, 2), 0])
        else:
            hall["windows"].append([5, 0, round(right - .4, 2), 0])
        hall["windows"].append([5, depth, round(right - .4, 2), depth])

    if not any(r["kind"] == "terrace" for r in grounds):
        extra(grounds, "Terrace", "terrace")
    if not any(r["kind"] == "garden" for r in grounds):
        extra(grounds, "Garden", "garden")
    # Plot coordinates include the two metre setback.
    back = round(depth + 2, 2)
    rows = (len(grounds) + 1) // 2
    for i, r in enumerate(sorted(grounds, key=lambda r: (r["kind"] != "terrace", r["id"]))):
        rectangle(r, round(centre - 1.5 + 7 * (i % 2), 2), round(back + 5 * (i // 2), 2), 7, 5)
    path = extra(grounds, "Front path", "lawn")
    rectangle(path, 0, 0, width + 4, 2)
    path["furniture"].append(dict(kind="path", at=[round(centre + 1.4, 2), 0], size=[1.2, 2]))
    lawn = next((r for r in grounds if r["kind"] == "lawn" and r is not path), None) or extra(grounds, "Lawn", "lawn")
    rectangle(lawn, 0, back, round(centre - 1.5, 2), 5 * rows)
    floors.append(dict(id=new("outside"), name="Outside", outside=True, house=[2, 2],
                       size=[max(width + 4, centre + 13), lawn["shape"][2][1] + 1], rooms=grounds))
