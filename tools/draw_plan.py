#!/usr/bin/env python3
"""Draws the plan of the house from home.json as one picture: both floors with measures, doors, posts and pipes, and the plot. Usage: tools/draw_plan.py out.webp"""
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from ourhome.building import OPEN, box, on, on_wall, swings  # noqa: E402

FACE = "/usr/share/fonts/noto/NotoSans-Regular.ttf"
PAPER, INK, SOFT, WARM = "#f6f2ec", "#2b2a2c", "#8b847b", "#b5652f"
TINT = {"bath": "#dfe5ea", "store": "#e9e4dc", "hall": "#efe6d8", "garage": "#e2e0dd", "garden": "#e6ebee", "balcony": "#e8e0d4", "dressing": "#ebe3da", "bed": "#f3e6d6"}


def area(shape):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(shape, shape[1:] + shape[:1]))) / 2


def middle(shape):
    a = x = y = 0
    for (x1, y1), (x2, y2) in zip(shape, shape[1:] + shape[:1]):
        q = x1 * y2 - x2 * y1
        a, x, y = a + q, x + (x1 + x2) * q, y + (y1 + y2) * q
    return x / (3 * a), y / (3 * a)


class Sheet:
    def __init__(self, w, h):
        self.im = Image.new("RGB", (w, h), PAPER)
        self.d = ImageDraw.Draw(self.im)
        self.fonts = {}

    def text(self, x, y, s, size=22, fill=INK, anchor="mm"):
        f = self.fonts.setdefault(size, ImageFont.truetype(FACE, size))
        self.d.multiline_text((x, y), s, font=f, fill=fill, anchor=anchor, align="center", spacing=3)


def things(s, rooms, at, k):
    for r in rooms:
        for q in r["furniture"]:
            b, n = box(q), q["kind"]
            if n in ("picture",):
                continue
            a, (w, d) = math.radians(q.get("turn", 0)), q["size"]
            cx, cy = q["at"][0] + w / 2, q["at"][1] + d / 2
            pts = [at(cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a)) for x, y in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]
            if n == "stairs":
                s.d.polygon(pts, fill="#fbf8f3", outline=INK)
                for i in range(1, 17):
                    y = b[1] + (b[3] - b[1]) * i / 16
                    s.d.line([at(b[0], y), at(b[2], y)], fill=SOFT, width=1)
                m = (b[0] + b[2]) / 2
                s.d.line([at(m, b[3] - .1), at(m, b[1] + .2)], fill=WARM, width=3)
                s.d.polygon([at(m - .13, b[1] + .35), at(m + .13, b[1] + .35), at(m, b[1] + .08)], fill=WARM)
            elif n in ("tree", "plant"):
                s.d.ellipse([at(b[0], b[1]), at(b[2], b[3])], outline="#a89f8c", width=2)
            elif n == "pool":
                s.d.polygon(pts, fill="#c9dbe6", outline="#6d8da0")
            elif n == "rug":
                s.d.polygon(pts, outline="#d9cdbd")
            else:
                s.d.polygon(pts, fill="#fdfbf8", outline="#a39a8f")
                if n in ("sofa", "armchair", "lounge", "bed", "chair", "toilet", "desk"):  # the back
                    s.d.line(pts[:2], fill="#7d746a", width=max(2, int(k * .05)))


def floor(s, f, at, k, carried=None, pipes=()):
    for r in f["rooms"]:
        s.d.polygon([at(*p) for p in r["shape"]], fill=TINT.get(r["kind"], "#f4eadb"))
    things(s, f["rooms"], at, k)
    for r in f["rooms"]:
        for a, b in zip(r["shape"], r["shape"][1:] + r["shape"][:1]):
            m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            n = ((b[1] - a[1]) / math.dist(a, b) * .1, -(b[0] - a[0]) / math.dist(a, b) * .1)
            alone = sum(on(m, c, d) is not None for o in f["rooms"] if o["kind"] not in OPEN for c, d in zip(o["shape"], o["shape"][1:] + o["shape"][:1])) < 2
            s.d.line([at(*a), at(*b)], fill=INK if r["kind"] not in OPEN else SOFT, width=int(k * ((.24 if alone else .1) if r["kind"] not in OPEN else .05)))
    for r in f["rooms"]:
        for kind in ("windows", "doors"):
            for x0, y0, x1, y1 in r[kind]:
                s.d.line([at(x0, y0), at(x1, y1)], fill=PAPER, width=int(k * .27))
                w = math.dist((x0, y0), (x1, y1))
                if kind == "windows" or w > 1.6 or w > 1.4 and "balcony" in str(r.get("openings")):
                    s.d.line([at(x0, y0), at(x1, y1)], fill="#6d8da0", width=4)
                else:
                    s.d.line([at(x0, y0), at(x1, y1)], fill=WARM, width=2)
        for _, a, b, n in swings(r):
            w = math.dist(a, b)
            arc = [(a[0] + ((b[0] - a[0]) * math.cos(t) + n[0] * w * math.sin(t)), a[1] + ((b[1] - a[1]) * math.cos(t) + n[1] * w * math.sin(t))) for t in (i / 12 * math.pi / 2 for i in range(13))]
            s.d.line([at(*p) for p in arc], fill=WARM, width=1)
            s.d.line([at(*a), at(*arc[-1])], fill=WARM, width=4)
        for p in r.get("posts", []):
            s.d.rectangle([at(p[0] - .09, p[1] - .09), at(p[0] + .09, p[1] + .09)], fill=INK)
        for x0, y0, x1, y1 in r.get("beams", []):
            s.d.line([at(x0, y0), at(x1, y1)], fill="#9a6a45", width=2)
    posts = [q for r in f["rooms"] for q in r.get("posts", [])]
    for p in pipes:
        if not on_wall(p, [r for r in f["rooms"] if r["kind"] not in OPEN]) and p not in posts:
            continue
        x, y = at(*p)
        s.d.ellipse([x - 7, y - 7, x + 7, y + 7], fill="#3f6f93", outline=PAPER, width=2)
    for r in f["rooms"]:
        x, y = at(*middle(r["shape"]))
        small = area(r["shape"]) < 9
        label = f"{r['name']}\n{area(r['shape']):.1f} m²".replace(" ", "\n", 1) if small else f"{r['name']}\n{area(r['shape']):.1f} m²"
        size = 17 if small else 22
        fnt = s.fonts.setdefault(size, ImageFont.truetype(FACE, size))
        bb = s.d.multiline_textbbox((x, y), label, font=fnt, anchor="mm", align="center", spacing=3)
        s.d.rounded_rectangle([bb[0] - 6, bb[1] - 4, bb[2] + 6, bb[3] + 4], 6, fill="#fffdfa")
        s.text(x, y, label, size)


def measure(s, at, points, line, along):
    for a, b in zip(points, points[1:]):
        p, q = (at(a, line), at(b, line)) if along == "x" else (at(line, a), at(line, b))
        s.d.line([p, q], fill=SOFT, width=2)
        for e in (p, q):
            s.d.line([(e[0] - 5, e[1] + 5), (e[0] + 5, e[1] - 5)], fill=SOFT, width=2)
        s.text((p[0] + q[0]) / 2 + (0 if along == "x" else -24), (p[1] + q[1]) / 2 - (15 if along == "x" else 0), f"{b - a:.1f}", 17, SOFT)


def main(out):
    h = json.loads((ROOT / "home.json").read_text(encoding="utf8"))
    ground, upper, plot = h["floors"]
    k, s = 62, Sheet(3440, 2290)
    s.text(60, 60, f"{h['name']}, the plan", 46, anchor="lm")
    s.text(60, 112, "An invented house. Metres between the middles of the walls. North is up, the garden and the sun are down the page.", 24, SOFT, "lm")
    for f, x0, y0 in ((ground, 90, 270), (upper, 90, 1240)):
        at = lambda x, y, x0=x0, y0=y0: (x0 + x * k, y0 + y * k)
        s.text(x0, y0 - 88, f["name"], 32, anchor="lm")
        pipes = [p for g in h.get("rain", []) for p in g["pipes"]]
        floor(s, f, at, k, pipes=pipes)
        xs = [0, 6.6, 9.7, 11.4, 17.2, 22, 26.2] if f is ground else [6.6, 9.7, 11.4, 17.2, 19.2, 22]
        measure(s, at, xs, -.55, "x")
        measure(s, at, [6.6, 9.7, 11.4, 13.1, 16.1, 22] if f is upper else [6.6, 13.1, 22, 26.2], 15.9 if f is upper else 11.95, "x")
        measure(s, at, [0, 6.4, 11.4] + ([15.4] if f is upper else []), 6.0 if f is upper else -.5, "y")
    k2, x0, y0 = 36, 1920, 270
    at = lambda x, y: (x0 + x * k2, y0 + y * k2)
    s.text(x0, y0 - 88, "The plot, 40 x 40 m", 32, anchor="lm")
    s.d.rectangle([at(0, 0), at(*plot["size"])], fill="#e4e2d2", outline=SOFT)
    for r in plot["rooms"]:
        if r["kind"] != "lawn":
            s.d.polygon([at(*p) for p in r["shape"]], fill={"drive": "#dcd6cd", "terrace": "#e9e1d6", "beds": "#e0d5c5"}[r["kind"]])
    things(s, plot["rooms"], at, k2)
    ox, oy = plot["house"]
    for f, c in ((ground, "#c9beb0"), (upper, "#a99b8a")):
        for r in f["rooms"]:
            if r["kind"] != "balcony":
                s.d.polygon([at(p[0] + ox, p[1] + oy) for p in r["shape"]], fill=c)
    for r in upper["rooms"]:
        if r["kind"] == "balcony":
            s.d.polygon([at(p[0] + ox, p[1] + oy) for p in r["shape"]], outline=INK, width=3)
            for p in r.get("posts", []):
                s.d.rectangle([at(p[0] + ox - .15, p[1] + oy - .15), at(p[0] + ox + .15, p[1] + oy + .15)], fill=INK)
    for r in plot["rooms"]:
        for p in r.get("poles", []):
            s.d.ellipse([at(p[0] - .15, p[1] - .15), at(p[0] + .15, p[1] + .15)], fill=INK)
        for l in r["lights"]:
            ends = l.get("ends", [])
            for e in ends[:-1]:
                s.d.line([at(*e), at(*ends[-1])], fill=WARM, width=2)
    for x, y, t in ((7.3, 1.2, "Gate"), (7.4, 9.2, "Drive"), (16.8, 9.9, "Front door"), (7.3, 14.8, "Garage"), (17, 17, "House"), (28.1, 20, "Garden\nroom"), (21.5, 23.2, "Terrace, under the balcony"), (13.2, 23.4, "Dining"), (19, 28.4, "Steps"), (19.1, 34.3, "Pool"), (30, 5, "Front lawn"), (33, 31.4, "Back lawn"), (2.2, 21, "Kitchen\ngarden")):
        s.text(*at(x, y), t, 21)
    s.text(*at(38.4, 1.5), "N", 30)
    x, y = 1920, 1790
    s.text(x, y, "How to read it", 28, anchor="lm")
    for i, (c, t) in enumerate((("#6d8da0", "Glass: windows and sliding doors"), (WARM, "Doors, and the way up the stairs"), ("#3f6f93", "Downpipes. Every roof falls to one of them"), (INK, "Posts: two for the balcony, one pole for the terrace lights"), ("#9a6a45", "Steel beams under the glass roof, which carry the lamps"))):
        s.d.rectangle([x, y + 38 + i * 42, x + 34, y + 58 + i * 42], fill=c)
        s.text(x + 50, y + 48 + i * 42, t, 22, anchor="lm")
    s.im.save(out, quality=88, method=6)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ROOT / "docs/pictures/house-plan.webp")
