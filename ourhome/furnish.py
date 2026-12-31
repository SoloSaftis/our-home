"""Try Willow House furniture against the walls of empty rooms."""
import json
import os
import tempfile
from pathlib import Path

from .building import box, edges, front, meet, on
from .home import Home, Wrong, inside

# Width and depth before turning. Try the main piece first.
SETS = {
    "living": [("sofa", 2.9, 1), ("armchair", .85, 1, "lounger"), ("sideboard", 1.5, .36, "console"), ("plant", .6, .6, "potted")],
    "kitchen": [("counter", 3.6, .65), ("cupboards", 1, .5), ("island", 2.8, 1.05)],
    "bed": [("bed", 1.9, 2.2), ("wardrobe", 1.6, .6), ("nightstand", .45, .4)],
    "work": [("desk", 1.8, .85), ("shelf", 1.4, .32, "low"), ("plant", .6, .6, "potted")],
    "bath": [("basin", .8, .46), ("toilet", .42, .62), ("shower", 1.1, 1.1)],
    "store": [("cupboards", 1, .5), ("counter", 1.8, .62), ("washer", .62, .62)],
    "dressing": [("wardrobe", 1.8, .6), ("drawers", 1, .45)],
    "hall": [("sideboard", 1.5, .36, "console"), ("plant", .55, .55, "bay")],
    "garage": [("bikes", 1.5, 1.75), ("rack", 1.1, .5), ("counter", 2, .6)],
    "terrace": [("lounge", 2.3, .85), ("sunbed", .75, 2), ("plant", .7, .7, "olive"), ("plant", .6, .6, "bay")],
    "balcony": [("lounge", 1.6, .85), ("plant", .55, .55, "bay")],
    "garden": [("tree", 3, 3, "birch"), ("hedge", 3.1, .7), ("planting", 2, .8)],
    "lawn": [("tree", 3.4, 3.4, "birch"), ("hedge", 3.1, .7)],
    "drive": [("planting", 3.6, .8)],
    "beds": [("planter", 1.2, 3.4), ("planter", 1.2, 3.4)]
}
SMALL = {"bed": ("bed", .9, 1.9, "clay"), "desk": ("desk", 1.1, .6),
         "sofa": ("sofa", 2.6, 1), "counter": ("counter", 1.8, .62)}
SEATS = {"sofa", "armchair", "lounge", "chair", "sunbed", "toilet"}
FITTING = dict(living="ring", bed="spots", work="panel", hall="ring", garage="panel",
               kitchen="spots", store="panel")


def crosses(a, b, rect):
    """Does the wall enter the rectangle? Four corners alone miss a recess."""
    lo, hi = 0, 1
    for i in (0, 1):
        delta = b[i] - a[i]
        if not delta:
            if not rect[i] <= a[i] <= rect[i + 2]:
                return False
        else:
            u, v = (rect[i] - a[i]) / delta, (rect[i + 2] - a[i]) / delta
            lo, hi = max(lo, min(u, v)), min(hi, max(u, v))
    return lo <= hi


def margin(b, gap):
    return [b[0] - gap, b[1] - gap, b[2] + gap, b[3] + gap]


def openings(rooms):
    # Keep both sides free, even when the neighbour owns the door.
    for r in rooms:
        for key in ("doors", "windows"):
            for x, y, a, b in r.get(key, []):
                deep = .8 if key == "windows" else max(1, min(1.3, abs(x - a) + abs(y - b)))
                u, v = (.1, deep) if y == b else (deep, .1) if x == a else (deep, deep)
                yield [min(x, a) - u, min(y, b) - v, max(x, a) + u, max(y, b) + v]


def arrange(r, blocked, posts, outside):
    shape = r["shape"]
    xs, ys = zip(*shape)
    left, top, right, bottom = min(xs), min(ys), max(xs), max(ys)
    walls = edges(shape)
    taken, clear, result = [], [], []
    obstacles = blocked + posts
    if r["kind"] == "hall":
        centre = (left + right) / 2
        obstacles.append([centre - .5, top, centre + .5, bottom])
    for l in r.get("lights", []):
        if l.get("fitting") in ("floor", "post", "bollard", "spike"):
            obstacles.extend(margin([x, y, x, y], .16) for x, y in [l["at"], *l.get("also", [])])

    def fits(b):
        return (inside(b[:2], shape) and not any(crosses(a, c, b) for a, c in walls)
                and not any(meet(b, o, 0) for o in obstacles + taken))

    def place(spec, cx, cy, turn):
        kind, w, d, *look = spec
        q = dict(kind=kind, at=[round(cx - w / 2, 3), round(cy - d / 2, 3)], size=[w, d])
        if turn:
            q["turn"] = turn
        if look:
            q["look"] = look[0]
        b = margin(box(q), .045)
        if not fits(b) or any(meet(b, o, 0) for o in clear):
            return
        if kind in SEATS and any(meet(front(q, 3), o) for o in posts):
            return
        gaps = []
        if kind == "bed":
            a, c, e, g = b
            sides = [[a - .56, c, a, g], [e, c, e + .56, g]] if turn % 180 == 0 else [[a, c - .56, e, c], [a, g, e, g + .56]]
            gaps = [s for s in sides if fits(s)]
            if not gaps:
                return
        elif kind not in ("plant", "planting", "tree", "hedge", "planter", "table", "sideboard"):
            gap = front(q, .92 if kind in SEATS else .7)
            if kind == "chair":  # pull the chair back from the desk
                gap = front({**q, "turn": turn + 180}, .75)
            if not fits(gap):
                return
            gaps.append(gap)
        result.append(q)
        taken.append(b)
        clear.extend(gaps)
        return q

    def against(spec):
        kind, w, d = spec[:3]
        inset = .21 if kind in ("plant", "tree", "hedge") else .14
        if kind == "island":
            for turn in (0, 180):
                if (q := place(spec, (left + right) / 2, (top + bottom) / 2, turn)):
                    return q
            return
        for turn in (0, 180, 90, 270):
            horizontal = turn % 180 == 0
            a, b = (left, right) if horizontal else (top, bottom)
            offset = d / 2 + inset
            fixed = {0: top + offset, 180: bottom - offset, 90: right - offset, 270: left + offset}[turn]
            for fraction in (.5, 0, 1, .25, .75):
                along = a + inset + w / 2 + fraction * (b - a - w - 2 * inset)
                x, y = (along, fixed) if horizontal else (fixed, along)
                if (q := place(spec, x, y, turn)):
                    return q

    pieces = SETS[r["kind"]]
    name = r.get("name", "").lower()
    if r["kind"] == "bed" and any(word in name for word in ("child", "nursery", "kid")):
        pieces = [("bed", .9, 2.05, "blue"), ("desk", 1, .55, "child"), ("wardrobe", 1.6, .6)]
    if r["kind"] == "garden" and not outside:
        pieces = SETS["living"]
    for spec in pieces:
        k = spec[0]
        q = against(spec)
        if not q and k in SMALL:
            q = against(SMALL[k])
        if q and k in ("sofa", "lounge", "desk"):
            # Centre a companion piece on the same axis.
            t = q.get("turn", 0)
            a, b, c, d = front(q, 1)
            dx, dy = [(0, 1), (-1, 0), (0, -1), (1, 0)][t // 90]
            if k == "desk":
                # The chair takes the reserved space at the desk.
                desk_gap = clear.pop()
                chair = ("chair", .46, .48, "child") if q.get("look") == "child" else ("chair", .6, .6, "office")
                if not place(chair, (a + c) / 2 + .05 * dx, (b + d) / 2 + .05 * dy, (t + 180) % 360):
                    clear.append(desk_gap)
            else:
                table = ("table", 1.2, .6, "coffee") if k == "sofa" else ("table", 1, .6, "outdoor")
                place(table, (a + c) / 2 + .81 * dx, (b + d) / 2 + .81 * dy, t)
    return result


def furnish(h):
    notes = []
    indoors = [f for f in h["floors"] if not f.get("outside")]
    for f in h["floors"]:
        rooms = f["rooms"]
        blocked = list(openings(rooms))
        posts = [margin([x, y, x, y], .15) for r in rooms for key in ("posts", "poles") for x, y in r.get(key, [])]
        if f.get("outside") and indoors:
            x, y = f["house"]
            blocked.extend([a + x, b + y, c + x, d + y] for a, b, c, d in openings(indoors[0]["rooms"]))
            posts.extend(margin([a + x, b + y, a + x, b + y], .15) for floor in indoors for r in floor["rooms"] for a, b in r.get("posts", []))
        for r in rooms:
            k = r["kind"]
            for lamp in r.get("lights", []):
                if "fitting" not in lamp:
                    if f.get("outside") or k == "balcony":
                        lamp["fitting"] = "spike" if k in ("garden", "lawn", "beds") else "bollard"
                    elif r.get("outer") == "glass":
                        if not all(any(on(p, b[:2], b[2:]) is not None for b in r.get("beams", []) if b[:2] != b[2:]) for p in [lamp["at"], *lamp.get("also", [])]):
                            notes.append(f"{r['name']}: check the lamp position under the glass roof")
                            continue
                        lamp["fitting"] = "beam"
                    else:
                        lamp["fitting"] = FITTING.get(k, "spots")
            if not r.get("furniture"):
                items = arrange(r, blocked, posts, f.get("outside"))
                if items:
                    r["furniture"] = items
                else:
                    notes.append(f"{r['name']}: no clear place found for furniture")
    return notes


def furnish_file(path):
    path = Path(path)
    if path.name in ("connection.json", "people.json") or path.is_symlink():
        raise Wrong("Choose a home file")
    original = path.read_bytes()
    try:
        data = Home(json.loads(original)).data
    except (ValueError, TypeError, AttributeError, KeyError):
        raise Wrong("Choose a valid home file") from None
    before = json.dumps(data)
    notes = furnish(data)
    Home(data)
    if json.dumps(data) == before:
        return ["Nothing to add", *notes]
    copy = path.with_name(path.name + ".bak")
    n = 1
    while True:
        try:
            with os.fdopen(os.open(copy, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as out:
                out.write(original)
            break
        except FileExistsError:
            n += 1
            copy = path.with_name(f"{path.name}.bak.{n}")
    out = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    temp = Path(out.name)
    try:
        with out:
            out.write((json.dumps(data, indent=1, ensure_ascii=False) + "\n").encode())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return [f"Saved the original as {copy}", "Added guessed furniture and fittings where possible. Check the drawing.", *notes]
