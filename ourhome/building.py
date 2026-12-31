"""Looks at the house as a builder and a visitor would. Tells what could not stand, hang, open or be walked past."""
import math
from .home import inside

OPEN = {"lawn", "drive", "terrace", "beds", "balcony"}
FLAT = {"rug", "picture", "path", "stairs", "steps"}  # nobody bumps into these; the stairs have their own rules
SPREAD = {"calathea": .38, "pachira": .39, "pachira_tall": .53, "potted": .33}  # how far the leaves reach from the middle of the pot
SEATS = {"sofa", "armchair", "lounge"}
LOW = {"table", "round", "firepit", "bench"}  # stand in front of a seat on purpose, with room for the legs
HANGS = {"pendant", "ring", "string", "beam", "soffit"}
TOGETHER = [{"counter", "stove"}, {"sideboard", "screen"}, {"island", "stool"}, {"table", "chair"}, {"round", "chair"}, {"desk", "chair"}]


def along(q, a, b):
    t = ((q[0] - a[0]) * (b[0] - a[0]) + (q[1] - a[1]) * (b[1] - a[1])) / math.dist(a, b) ** 2
    return -.05 < t < 1.05


def box(q):
    """The room a thing takes, seen from above."""
    a, (w, d) = math.radians(q.get("turn", 0)), q["size"]
    x, y = q["at"][0] + w / 2, q["at"][1] + d / 2
    u, v = (abs(w * math.cos(a)) + abs(d * math.sin(a))) / 2, (abs(w * math.sin(a)) + abs(d * math.cos(a))) / 2
    return [x - u, y - v, x + u, y + v]


def front(q, deep, narrow=0):
    """The free floor in front of a thing. The front looks down the page when it is not turned."""
    t, b = round(q.get("turn", 0) / 90) % 4, box(q)
    return [[b[0] + narrow, b[3], b[2] - narrow, b[3] + deep], [b[0] - deep, b[1] + narrow, b[0], b[3] - narrow], [b[0] + narrow, b[1] - deep, b[2] - narrow, b[1]], [b[2], b[1] + narrow, b[2] + deep, b[3] - narrow]][t]


def meet(a, b, by=.02):
    return min(a[2], b[2]) - max(a[0], b[0]) > by and min(a[3], b[3]) - max(a[1], b[1]) > by


def edges(shape):
    return list(zip(shape, shape[1:] + shape[:1]))


def on(p, a, b):
    """How far along the wall a to b the point stands, or nothing."""
    length = math.dist(a, b)
    t = ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / length
    away = abs((p[0] - a[0]) * (b[1] - a[1]) - (p[1] - a[1]) * (b[0] - a[0])) / length
    return t if away < .03 and -.03 < t < length + .03 else None


def on_wall(p, rooms):
    return any(on(p, a, b) is not None for r in rooms for a, b in edges(r["shape"]))


def ways(r):
    """The floor on both sides of each door, that has to stay free."""
    for x0, y0, x1, y1 in r["doors"]:
        deep = .7 if r["kind"] == "bath" else .8
        yield [min(x0, x1), y0 - deep, max(x0, x1), y0 + deep] if abs(y1 - y0) < .01 else [x0 - deep, min(y0, y1), x0 + deep, max(y0, y1)]


def swings(r):
    """The floor that each door leaf sweeps over. A leaf opens into the room that has it in its list, and hangs at the first point."""
    for x0, y0, x1, y1 in r["doors"]:
        w = math.hypot(x1 - x0, y1 - y0)
        if w < 1.3:
            n = next(n for n in ((-(y1 - y0) / w, (x1 - x0) / w), ((y1 - y0) / w, -(x1 - x0) / w)) if inside(((x0 + x1) / 2 + n[0] * .15, (y0 + y1) / 2 + n[1] * .15), r["shape"]))
            xs, ys = (x0, x1, x0 + n[0] * w, x1 + n[0] * w), (y0, y1, y0 + n[1] * w, y1 + n[1] * w)
            yield [min(xs), min(ys), max(xs), max(ys)], (x0, y0), (x1, y1), n


def flood(rooms, things, start, body=.24, cell=.1):
    """Every place a person can walk to from the start on one floor."""
    walls = [(a, b) for r in rooms for a, b in edges(r["shape"])]
    doors = [w for r in rooms for w in r["doors"]]
    xs, ys = [p[0] for r in rooms for p in r["shape"]], [p[1] for r in rooms for p in r["shape"]]
    x0, y0 = min(xs), min(ys)
    boxes = [box(q) for q in things]

    def free(x, y):
        if any(b[0] - body < x < b[2] + body and b[1] - body < y < b[3] + body for b in boxes):
            return False
        for a, b in walls:
            t = max(0, min(1, ((x - a[0]) * (b[0] - a[0]) + (y - a[1]) * (b[1] - a[1])) / math.dist(a, b) ** 2))
            if math.hypot(x - a[0] - t * (b[0] - a[0]), y - a[1] - t * (b[1] - a[1])) < body + .06:
                if not any((min(d[0], d[2]) + body < x < max(d[0], d[2]) - body and abs(y - d[1]) < .5) if abs(d[3] - d[1]) < .01 else (min(d[1], d[3]) + body < y < max(d[1], d[3]) - body and abs(x - d[0]) < .5) for d in doors):
                    return False
        return any(inside((x, y), r["shape"]) for r in rooms)
    first = (round((start[0] - x0) / cell), round((start[1] - y0) / cell))
    seen, todo = {first}, [first]
    while todo:
        i, j = todo.pop()
        for q in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
            if q not in seen and free(x0 + q[0] * cell, y0 + q[1] * cell):
                seen.add(q)
                todo.append(q)
    return {(x0 + i * cell, y0 + j * cell) for i, j in seen}


def faults(h):
    out = []
    h = {**h, "floors": [{**f, "rooms": [{"lights": [], "furniture": [], "doors": [], "windows": [], **r} for r in f["rooms"]]} for f in h["floors"]]}
    say = lambda r, t: out.append(f"{r['name']}: {t}")
    floors = [f for f in h["floors"] if not f.get("outside")]
    plot = next((f for f in h["floors"] if f.get("outside")), None)
    ox, oy = plot["house"] if plot else (0, 0)
    posts = [(f, p) for f in floors for r in f["rooms"] for p in r.get("posts", [])]

    # ---- what stands where
    for f in h["floors"]:
        rooms = f["rooms"]
        for r in rooms:
            solid = [q for q in r["furniture"] if q["kind"] not in FLAT]
            pillars = [[p[0] - .1, p[1] - .1, p[0] + .1, p[1] + .1] for p in r.get("posts", [])]
            if f is plot:
                pillars += [[p[0] + ox - .1, p[1] + oy - .1, p[0] + ox + .1, p[1] + oy + .1] for _, p in posts]
            for i, q in enumerate(solid):
                b, name = box(q), q["kind"]
                turned = q.get("turn", 0) % 90 != 0
                if not turned and name not in ("tree", "hedge") and not all(inside((x, y), r["shape"]) for x in (b[0] + .03, b[2] - .03) for y in (b[1] + .03, b[3] - .03)):
                    say(r, f"{name} at {q['at']} goes through a wall")
                for p in pillars:
                    if meet(b, p):
                        say(r, f"{name} at {q['at']} stands in a post")
                for o in solid[i + 1:]:
                    if {name, o["kind"]} not in TOGETHER and "tree" not in (name, o["kind"]) and meet(b, box(o), .1 if turned or o.get("turn", 0) % 90 else .02):
                        say(r, f"{name} at {q['at']} stands in {o['kind']} at {o['at']}")
                for w in [w for s in rooms for w in ways(s)]:
                    if meet(b, w, .05) and any(inside((x, y), r["shape"]) for x in (max(b[0], w[0]) + .01, min(b[2], w[2]) - .01) for y in (max(b[1], w[1]) + .01, min(b[3], w[3]) - .01)):
                        say(r, f"{name} at {q['at']} stands in a doorway")
                if name in SEATS:
                    for o in solid:
                        gap = front(q, .33 if o["kind"] in LOW else .88, .1)
                        if o is not q and meet(gap, box(o)):
                            say(r, f"{o['kind']} at {o['at']} is too close in front of {name} at {q['at']}")
                    if any(meet(front(q, 3, .15), p) for p in pillars):
                        say(r, f"a post stands in the view from {name} at {q['at']}")
                if name == "plant" and q.get("look") in SPREAD:
                    x, y = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
                    if any(abs((x - a[0]) * (c[1] - a[1]) - (y - a[1]) * (c[0] - a[0])) / math.dist(a, c) < SPREAD[q["look"]] + .06 and along((x, y), a, c) for a, c in edges(r["shape"])):
                        say(r, f"the leaves of the plant at {q['at']} go through the wall")
                if name == "counter" and r["kind"] == "kitchen":  # the sink is drawn .216 to the left of the middle
                    t, sink = math.radians(q.get("turn", 0)), .216
                    x, y = (b[0] + b[2]) / 2 - sink * math.cos(t), (b[1] + b[3]) / 2 - sink * math.sin(t)
                    if any(o["kind"] == "stove" and meet(box(o), [x - .27, y - .27, x + .27, y + .27]) for o in solid):
                        say(r, "the hob lies over the sink")
                if name in ("wardrobe", "drawers", "cupboards", "washer"):
                    for o in solid:
                        if o is not q and meet(front(q, .6, .05), box(o)):
                            say(r, f"{name} at {q['at']} cannot open for {o['kind']}")
                if name == "bed":
                    sides = [(b[0] - .55, b[1] + .5, b[0], b[3]), (b[2], b[1] + .5, b[2] + .55, b[3])] if q.get("turn", 0) % 180 == 0 else [(b[0], b[1] - .55, b[2], b[1]), (b[0], b[3], b[2], b[3] + .55)]
                    if not any(all(inside((x, y), r["shape"]) for x in (s[0] + .02, s[2] - .02) for y in (s[1] + .02, s[3] - .02)) and not any(o is not q and o["kind"] not in ("nightstand",) and meet(s, box(o)) for o in solid) for s in sides):
                        say(r, "nobody can get to the bed")
                if name == "table" and q.get("look") in ("dining", "outdoor_dining"):
                    c, lamps = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2), [l for l in r["lights"] if l.get("fitting") in ("pendant", "string")]
                    if not any(math.dist(c, l["at"]) < .2 for l in lamps):
                        say(r, "no lamp hangs above the middle of the dining table")
                if name == "screen":
                    watch = [math.dist(((b[0] + b[2]) / 2, (b[1] + b[3]) / 2), (o["at"][0] + o["size"][0] / 2, o["at"][1] + o["size"][1] / 2)) for o in solid if o["kind"] == "sofa"]
                    if not watch or not 1.1 * q["size"][0] < min(watch) < 2.8 * q["size"][0]:
                        say(r, "the screen is at a bad distance from the sofa")
                    if any(on([(b[0] + b[2]) / 2, y], w[:2], w[2:]) is not None or on([x, (b[1] + b[3]) / 2], w[:2], w[2:]) is not None for w in r["windows"] for x in (b[0], b[2]) for y in (b[1], b[3])):
                        say(r, "the screen hangs in a window")

            for w, *_ in swings(r):
                for q in solid:
                    if meet(w, box(q), .03):
                        say(r, f"a door hits {q['kind']} at {q['at']}")

            # ---- what hangs
            for l in r["lights"]:
                for p in [l["at"], *l.get("also", [])]:
                    if l.get("fitting") == "string":
                        ends = l.get("ends", [])
                        near = lambda e: on_wall([e[0] - ox, e[1] - oy], [s for s in floors[0]["rooms"]]) or any(math.dist(e, (q[0] + ox, q[1] + oy)) < .15 for _, q in posts) or any(math.dist(e, q) < .05 for q in r.get("poles", []))
                        if len(ends) < 2 or not all(map(near, ends)):
                            say(r, f"{l['name']} has nothing to hang from at its ends")
                    elif l.get("fitting") in HANGS | {"spots", "panel"}:
                        if r.get("outer") == "glass" and not any(on(p, b[:2], b[2:]) is not None for b in r.get("beams", [])):
                            say(r, f"{l['name']} hangs from bare glass")
                        if f is plot and not any(inside((p[0] - ox, p[1] - oy), s["shape"]) for g in floors[1:] for s in g["rooms"]) and r["kind"] not in ("beds",):
                            say(r, f"{l['name']} hangs from the sky")
            for q in r["furniture"]:
                if q["kind"] in ("stairs", "steps") and set(q.get("rails", [])) != {"left", "right"}:
                    say(r, f"{q['kind']} without a handrail on both sides")
            if r["kind"] == "bed" and not f.get("outside"):
                if not any(on(w[:2], a, b) is not None and not any(o is not r and inside(((w[0] + w[2]) / 2 + (b[1] - a[1]) / math.dist(a, b) * s, (w[1] + w[3]) / 2 - (b[0] - a[0]) / math.dist(a, b) * s), o["shape"]) for o in rooms if o["kind"] not in OPEN for s in (.1, -.1)) for w in r["windows"] + r["doors"] for a, b in edges(r["shape"])):
                    say(r, "a bedroom without a window")
                if not any(o["kind"] == "bath" and any(on(w[:2], a, b) is not None and on(w[2:], a, b) is not None for w in o["doors"] + r["doors"] for a, b in edges(r["shape"]) if any(on(w[:2], c, d) is not None and on(w[2:], c, d) is not None for c, d in edges(o["shape"]))) for o in rooms):
                    say(r, "a bedroom without its own bathroom")

    # ---- what carries what
    for low, high in zip(floors, floors[1:]):
        for r in high["rooms"]:
            for a, b in edges(r["shape"]):
                n = max(1, round(math.dist(a, b) / .2))
                for i in range(n):
                    t = (i + .5) / n
                    p, u = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), ((b[1] - a[1]) / math.dist(a, b) * .1, -(b[0] - a[0]) / math.dist(a, b) * .1)
                    outer = any(not any(inside((p[0] + s * u[0], p[1] + s * u[1]), o["shape"]) for o in high["rooms"] if o["kind"] not in OPEN) for s in (1, -1))
                    if r["kind"] not in OPEN and outer and not on_wall(p, low["rooms"]) and not any(math.dist(p, q) < 3.2 for s in low["rooms"] for q in s["shape"] if s["kind"] == "hall"):
                        say(r, f"the outer wall at {round(p[0], 1)}, {round(p[1], 1)} stands on nothing")
                        break
            if r["kind"] == "balcony":
                bare = [p for p in r["shape"] if not on_wall(p, low["rooms"])]
                if any(min((math.dist(p, q) for q in r.get("posts", [])), default=9) > .3 for p in bare):
                    say(r, "a corner of the balcony has no post")

    # ---- can a person get everywhere
    for f in floors:
        stairs = next((q for r in f["rooms"] for q in r["furniture"] if q["kind"] == "stairs"), None)
        if not stairs:
            continue
        b = box(stairs)
        start = ((b[0] + b[2]) / 2, b[3] + .5) if f is floors[0] else ((b[0] + b[2]) / 2, b[1] - .5)
        reach = flood([r for r in f["rooms"]], [q for r in f["rooms"] for q in r["furniture"] if q["kind"] not in FLAT - {"stairs"}], start)
        for r in f["rooms"]:
            if sum(inside(p, r["shape"]) for p in reach) < 20:
                say(r, "there is no way in from the stairs")

    # ---- cameras, bells and speakers
    def away(p, plotted):
        """How far a thing is from the next wall line, and from the next post, seen from its own floor."""
        q = (p[0] - ox, p[1] - oy) if plotted else p
        walls = [abs((q[0] - a[0]) * (b[1] - a[1]) - (q[1] - a[1]) * (b[0] - a[0])) / math.dist(a, b) for f in floors[:1] if plotted for r in f["rooms"] if r["kind"] not in OPEN for a, b in edges(r["shape"]) if along(q, a, b)]
        poles = [math.dist(q, s) for _, s in posts] + [math.dist(p, s) for r in plot["rooms"] for s in r.get("poles", []) + r.get("gate", {}).get("posts", [])] if plot else []
        return min(walls, default=9), min(poles, default=9)

    where = {r["id"]: (f, r) for f in h["floors"] for r in f["rooms"]}
    for c in h.get("cameras", []) + h.get("doorbells", []):
        f, r = where[c["room"]]
        wall, post = away(c["at"], True) if f is plot else (min(abs((c["at"][0] - a[0]) * (b[1] - a[1]) - (c["at"][1] - a[1]) * (b[0] - a[0])) / math.dist(a, b) for a, b in edges(r["shape"]) if along(c["at"], a, b)), 9)
        if wall < (.24 if f is plot else .06):
            say(r, f"{c['name']} is inside the wall")
        elif wall > .4 and post > .5:
            say(r, f"{c['name']} is fixed to nothing")
        if "bell" in c and not 1.2 <= c["height"] <= 1.4:
            say(r, f"{c['name']} is not within reach of a visitor")
        if "bell" not in c and c["height"] < 2.2:
            say(r, f"{c['name']} is so low that anybody can turn it away")
    for p in h.get("media", []):
        f, r = where[p["room"]]
        for x, y, z, _ in p["at"]:
            wall = min(abs((x - a[0]) * (b[1] - a[1]) - (y - a[1]) * (b[0] - a[0])) / math.dist(a, b) for a, b in edges(r["shape"]) if along((x, y), a, b))
            under = [q for q in r["furniture"] if q["kind"] not in FLAT and (lambda b: b[0] <= x - .05 and b[1] <= y - .05 and b[2] >= x + .05 and b[3] >= y + .05)(box(q))]
            if p["kind"] == "ceiling" and "beams" in r:
                say(r, f"{p['name']} is set into glass")
            elif p["kind"] == "shelf" and not under and (z < 1.65 or wall > .35):  # the bracket for the wall is only made higher up
                say(r, f"{p['name']} stands on nothing")

    # ---- rain
    pipes = [p for g in h.get("rain", []) for p in g["pipes"]]
    roofs = {i for g in h.get("rain", []) for i in g["over"]}
    for i, f in enumerate(floors):
        for r in f["rooms"]:
            if i + 1 < len(floors) and r["kind"] not in OPEN and all(any(inside(p, o["shape"]) for o in floors[i + 1]["rooms"]) for p in [(sum(q[0] for q in r["shape"]) / len(r["shape"]) + dx, sum(q[1] for q in r["shape"]) / len(r["shape"]) + dy) for dx in (-.4, .4) for dy in (-.4, .4)]):
                continue
            if r["id"] not in roofs:
                say(r, "rain on its roof has no way to a drain")
    for p in pipes:
        wall = on_wall(p, [r for f in floors for r in f["rooms"]])
        if not wall and not any(math.dist(p, q) < .2 for _, q in posts):
            out.append(f"A downpipe at {p} is not fixed to a wall or post")
        for f in floors:
            for r in f["rooms"]:
                for w in r["windows"] + r["doors"]:
                    t = on(p, w[:2], w[2:])
                    if t is not None:
                        say(r, f"a downpipe at {p} crosses a window or door")
    return out
