"""Where a robot can drive, and the way it takes over a floor or a lawn. Works from the drawing alone."""
import json
import math
from collections import deque
from functools import lru_cache

from .building import FLAT, box, flood
from .home import inside

GRASS = {"lawn"}


def length(line):
    return sum(math.dist(a, b) for a, b in zip(line, line[1:]))


class Ground:
    """Small squares that are free, and what lies between them."""

    def __init__(self, cells, x0, y0, cell):
        self.cells, self.x0, self.y0, self.cell = cells, x0, y0, cell

    def at(self, c):
        return self.x0 + c[0] * self.cell, self.y0 + c[1] * self.cell

    def near(self, p):
        c = round((p[0] - self.x0) / self.cell), round((p[1] - self.y0) / self.cell)
        return c if c in self.cells else min(self.cells, key=lambda q: (q[0] - c[0]) ** 2 + (q[1] - c[1]) ** 2)

    def clear(self, a, b):
        n = max(1, math.ceil(math.dist(a, b) * 2))
        return all((round(a[0] + (b[0] - a[0]) * i / n), round(a[1] + (b[1] - a[1]) * i / n)) in self.cells for i in range(n + 1))

    def way(self, a, b):
        """The way from one square to another, round everything that stands there."""
        if self.clear(a, b):
            return [a, b]
        came, todo = {a: a}, deque([a])
        while todo and b not in came:
            i, j = todo.popleft()
            for q in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1), (i + 1, j + 1), (i - 1, j - 1), (i + 1, j - 1), (i - 1, j + 1)):
                if q in self.cells and q not in came and (q[0], j) in self.cells and (i, q[1]) in self.cells:
                    came[q] = (i, j)
                    todo.append(q)
        if b not in came:
            return None
        line = [b]
        while line[-1] != a:
            line.append(came[line[-1]])
        line.reverse()
        out = [a]
        while out[-1] != b:  # straight on as far as it is free
            k = line.index(out[-1])
            step = next(j for j in range(min(len(line) - 1, k + 60), k, -1) if j == k + 1 or self.clear(line[k], line[j]))
            out.append(line[step])
        return out

    def rows(self, start, cells, apart):
        """To and fro over all the given squares, row by row, beginning near the start."""
        runs, by = [], {}
        for i, j in cells:
            if j % apart == 0:
                by.setdefault(j, []).append(i)
        for j, row in by.items():
            row.sort()
            first = row[0]
            for a, b in zip(row, row[1:] + [None]):
                if b != a + 1:
                    runs.append(((first, j), (a, j)))
                    first = b
        here, line = start, [start]
        while runs:
            k, turned = min(((k, t) for k in range(len(runs)) for t in (0, 1)), key=lambda q: math.dist(here, runs[q[0]][q[1]]))
            run = runs.pop(k)
            a, b = run[::-1] if turned else run
            way = self.way(here, a)
            if way:
                line += way[1:] + ([b] if b != a else [])
                here = b
        return line

    def metres(self, line):
        return [tuple(round(v, 3) for v in self.at(c)) for c in line]


def lawn(rooms, dock, body=.32, cell=.25):
    """The grass a mower may be on: never closer to an edge, a tree, a bed or a lamp than it is wide."""
    grass = [r for r in rooms if r["kind"] in GRASS]
    stop = []
    for r in rooms:
        for q in r["furniture"]:
            if q["kind"] == "tree":
                x, y = q["at"][0] + q["size"][0] / 2, q["at"][1] + q["size"][1] / 2
                stop.append([x - .55, y - .55, x + .55, y + .55])
            elif q["kind"] not in ("path", "rug"):
                stop.append(box(q))
        for l in r["lights"]:
            stop += [[x - .12, y - .12, x + .12, y + .12] for x, y in [l["at"], *l.get("also", [])]]
    ring = [(body * math.cos(a), body * math.sin(a)) for a in [i * math.pi / 4 for i in range(8)]]

    def free(x, y):
        if any(b[0] - body < x < b[2] + body and b[1] - body < y < b[3] + body for b in stop):
            return False
        return all(any(inside((x + u, y + v), r["shape"]) for r in grass) for u, v in ring)
    x0, y0 = min(p[0] for r in grass for p in r["shape"]), min(p[1] for r in grass for p in r["shape"])
    x1, y1 = max(p[0] for r in grass for p in r["shape"]), max(p[1] for r in grass for p in r["shape"])
    cells = {(i, j) for i in range(int((x1 - x0) / cell) + 1) for j in range(int((y1 - y0) / cell) + 1) if free(x0 + i * cell, y0 + j * cell)}
    g = Ground(cells, x0, y0, cell)
    seen, todo = {g.near(dock)}, [g.near(dock)]
    while todo:  # only what can be reached from the dock
        i, j = todo.pop()
        for q in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
            if q in cells and q not in seen:
                seen.add(q)
                todo.append(q)
    g.cells = seen
    return g


def indoors(rooms, dock, body=.2, cell=.1):
    """The floor a vacuum cleaner reaches from its dock without a step."""
    walls = [r for r in rooms if r["kind"] != "garage"]
    things = [q for r in walls for q in r["furniture"] if q["kind"] not in FLAT - {"stairs"}]
    pts = flood(walls, things, dock, body, cell)
    x0, y0 = min(p[0] for r in walls for p in r["shape"]), min(p[1] for r in walls for p in r["shape"])
    return Ground({(round((x - x0) / cell), round((y - y0) / cell)) for x, y in pts}, x0, y0, cell)


@lru_cache(8)
def plans(floors, mower, vacuum):
    """All ways, worked out once for each drawing."""
    floors, out = json.loads(floors), {}
    if mower:
        rooms = next(f for f in floors if f.get("outside"))["rooms"]
        g = lawn(rooms, mower)
        start = g.near(mower)
        line = g.rows(start, g.cells, 1)
        out["mower"] = dict(ground=g, start=start, line=line, area=len(g.cells) * g.cell ** 2)
    if vacuum:
        rooms = next(f["rooms"] for f in floors if any(inside(vacuum, r["shape"]) for r in f["rooms"]) and not f.get("outside"))
        g = indoors(rooms, vacuum)
        start, by = g.near(vacuum), {}
        for r in rooms:
            cells = {c for c in g.cells if inside(g.at(c), r["shape"])}
            if len(cells) >= 60:
                begin = min(cells, key=lambda c: math.dist(c, start))
                by[r["id"]] = g.rows(begin, cells, 3)
        out["vacuum"] = dict(ground=g, start=start, rooms=by)
    return out


def of(home):
    m, v = home.data.get("mower"), home.data.get("vacuum")
    slim = [dict(outside=f.get("outside"), rooms=[dict(id=r["id"], kind=r["kind"], shape=r["shape"], doors=r.get("doors", []), furniture=r.get("furniture", []), lights=[dict(at=l["at"], also=l.get("also", [])) for l in r.get("lights", [])]) for r in f["rooms"]]) for f in home.data["floors"]]
    return plans(json.dumps(slim), tuple(m["dock"][:2]) if m else None, tuple(v["dock"][:2]) if v else None)
