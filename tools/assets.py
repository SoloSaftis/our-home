"""Fetches and packs the 3D library, the furniture models and the materials that the page uses. Only for those who change them.

    python3 tools/assets.py                       fetch, check and pack everything again
    python3 tools/assets.py --lock                also accept changed files at the source, and write their checksums down
    python3 tools/assets.py --three PACKAGE       take three.js from an unpacked npm package of the version below

Needs Pillow and numpy. The demo itself needs neither: the finished files are in web/vendor, web/models and web/textures.
Downloads go to data/assets, which is left out of git. A file with the wrong checksum stops the work.
Everything that is downloaded is CC0 from polyhaven.com, except three.js, which is MIT. web/CREDITS.md is written from the lists here.
"""
import argparse
import hashlib
import json
import math
import random
import re
import struct
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
WEB, CACHE, LOCK = ROOT / "web", ROOT / "data" / "assets", ROOT / "tools" / "assets.lock.json"
API, AGENT = "https://api.polyhaven.com/files/", {"User-Agent": "our-home-demo/1.0"}
THREE = "0.188.0"
BVH = "0.10.1"
THREE_FILES = ["build/three.core.js", "build/three.module.js", "examples/jsm/loaders/GLTFLoader.js", "examples/jsm/utils/BufferGeometryUtils.js", "examples/jsm/utils/SkeletonUtils.js",
               "examples/jsm/geometries/RoundedBoxGeometry.js"]

# name: (source, parts to take or None for all, turn in degrees so that the front faces +z, picture size)
MODELS = {
    "armchair": ("modern_arm_chair_01", None, 0, 512),
    "lounger": ("mid_century_lounge_chair", None, 0, 512),
    "coffee": ("modern_coffee_table_01", None, 90, 512),
    "coffee_round": ("coffee_table_round_01", None, 0, 512),
    "side": ("side_table_01", None, 0, 512),
    "sideboard": ("modern_wooden_cabinet", None, 0, 1024),
    "drawers": ("drawer_cabinet", None, 0, 512),
    "cubes": ("wooden_display_shelves_01", None, -90, 512),
    "rack": ("steel_frame_shelves_01", None, 0, 512),
    "potted": ("potted_plant_02", ["pot", "leaves"], 0, 512),
    "succulent": ("potted_plant_04", None, 0, 512),
    "pachira_tall": ("pachira_aquatica_01", ["bark_d", "leaves_d"], 0, 512),
    "pachira": ("pachira_aquatica_01", ["bark_a", "leaves_a"], 0, 512),
    "calathea": ("calathea_orbifolia_01", ["_a"], 0, 512),
    "fern": ("fern_02", ["_b"], 0, 512),
    "shrub": ("shrub_02", ["_a"], 0, 512),
    "shrub_low": ("shrub_02", ["_d"], 0, 512),
    "vase": ("ceramic_vase_02", None, 0, 256),
    "bottle": ("ceramic_vase_04", None, 0, 256),
    "bowl": ("wooden_bowl_01", None, 0, 256),
    "pendant": ("modern_ceiling_lamp_01", None, 0, 256),
    "desk_lamp": ("desk_lamp_arm_01", None, 0, 256),
}
# name: (source, size, {what to do with the colour: strength}, also roughness?)
TEXTURES = {
    "render": ("plastered_wall", 1024, {"grey": .85, "flat": .8, "calm": .4, "level": .86}, False),
    "paint": ("painted_plaster_wall", 512, {"grey": 1, "flat": .9, "calm": .8, "level": .88}, False),
    "oak": ("laminate_floor_02", 1024, {"grey": .22, "level": .56}, True),
    "walnut": ("wood_floor", 1024, {"grey": .25, "level": .30}, True),
    "veneer": ("plywood", 1024, {"grey": .15, "level": .50}, False),
    "cladding": ("synthetic_wood", 1024, {"grey": .5, "level": .20}, False),
    "concrete": ("concrete_wall_008", 1024, {"grey": .85, "flat": .3, "level": .55}, True),
    "granite": ("granite_tile", 1024, {"grey": .8, "level": .24}, True),
    "lawn": ("leafy_grass", 1024, {"grey": .35, "lawn": 1, "level": .26}, False),
    "gravel": ("gravel_floor_02", 1024, {"grey": .6, "level": .50}, False),
    "drive": ("gravel_concrete", 1024, {"grey": .8, "level": .36}, False),
    "bark": ("bark_brown_02", 512, {"grey": .55, "level": .26}, False),
    "wool": ("poly_wool_herringbone", 512, {"grey": 1, "flat": .3, "level": .62}, False),
    "linen": ("rough_linen", 512, {"grey": 1, "flat": .3, "level": .7}, False),
    "leather": ("leather_white", 512, {"grey": 1, "flat": .6, "level": .6}, False),
    "carpet": ("dirty_carpet", 512, {"grey": 1, "flat": .5, "level": .66}, False),
}


def fetch(url, lock, accept, md5=None):
    path = CACHE / hashlib.sha256(url.encode()).hexdigest()[:24]
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        data = urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=300).read()
        if md5 and hashlib.md5(data).hexdigest() != md5:
            raise SystemExit(f"{url} came damaged")
        path.write_bytes(data)
    data = path.read_bytes()
    found = hashlib.sha256(data).hexdigest()
    if lock.get(url) != found:
        if not accept:
            path.unlink()
            raise SystemExit(f"{url} is not the file that was checked before. Look at it, then use --lock")
        lock[url] = found
    return data


def save(image, name, quality=80):
    path = WEB / name
    image.save(path, "WEBP", quality=quality, method=6)
    return path


def treat(image, how, size):
    a = np.asarray(image.convert("RGB").resize((size, size), Image.LANCZOS), dtype=np.float32) / 255
    a = a ** 2.2
    grey = a.mean(axis=2, keepdims=True)
    a = a + (grey - a) * how.get("grey", 0)
    if "flat" in how:  # takes away large stains, which would be seen again and again
        low = np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(size / 16)), dtype=np.float32) / 255
        a = a - (low - a.mean(axis=(0, 1))) * how["flat"]
    if "calm" in how:
        a = a + (a.mean(axis=(0, 1)) - a) * how["calm"]
    if "lawn" in how:
        a = a.mean(axis=2, keepdims=True) * np.array([.86, 1.1, .5]) * .75 + a * .25
    if "level" in how:
        a = a * (how["level"] ** 2.2 / a.mean())
    return Image.fromarray((np.clip(a, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8))


def texture(name, job, lock, accept):
    source, size, how, rough = job
    files = json.loads(fetch(API + source, {}, True))
    get = lambda key: Image.open(open_bytes(fetch(files[key]["1k"]["jpg"]["url"], lock, accept, files[key]["1k"]["jpg"]["md5"])))
    save(treat(get("Diffuse"), how, size), f"textures/{name}.webp")
    save(get("nor_gl").convert("RGB").resize((size, size), Image.LANCZOS), f"textures/{name}-n.webp", 84)
    if rough:
        save(get("arm").convert("RGB").resize((512, 512), Image.LANCZOS), f"textures/{name}-r.webp", 74)


def open_bytes(data):
    import io
    return io.BytesIO(data)


# ---- models
TYPES = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def matrix(node):
    m = np.eye(4)
    if "matrix" in node:
        return np.array(node["matrix"]).reshape(4, 4).T
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    r = np.array([[1 - 2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1 - 2*(x*x+z*z), 2*(y*z-x*w)], [2*(x*z-y*w), 2*(y*z+x*w), 1 - 2*(x*x+y*y)]])
    m[:3, :3] = r * np.array(node.get("scale", [1, 1, 1]))
    m[:3, 3] = node.get("translation", [0, 0, 0])
    return m


def model(name, job, lock, accept):
    source, parts, turn, size = job
    entry = json.loads(fetch(API + source, {}, True))["gltf"]["1k"]["gltf"]
    g = json.loads(fetch(entry["url"], lock, accept, entry["md5"]))
    side = {k: fetch(v["url"], lock, accept, v["md5"]) for k, v in entry["include"].items() if k.endswith(".bin")}
    data = [side[b["uri"]] for b in g["buffers"]]

    def read(i):
        a = g["accessors"][i]
        v = g["bufferViews"][a["bufferView"]]
        kind, n = TYPES[a["componentType"]], WIDE[a["type"]]
        step = v.get("byteStride") or np.dtype(kind).itemsize * n
        start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        raw = np.frombuffer(data[v["buffer"]], np.uint8, count=step * (a["count"] - 1) + np.dtype(kind).itemsize * n, offset=start)
        rows = np.lib.stride_tricks.as_strided(raw, (a["count"], np.dtype(kind).itemsize * n), (step, 1))
        return np.ascontiguousarray(rows).view(kind).reshape(a["count"], n)

    made = {}
    a = math.radians(turn)
    spin = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    for node in g["nodes"]:
        if "mesh" not in node or parts and not any(node["name"].endswith(p) for p in parts):
            continue
        m = matrix(node)
        for p in g["meshes"][node["mesh"]]["primitives"]:
            at = p["attributes"]
            pos = read(at["POSITION"]) @ m[:3, :3].T + m[:3, 3]
            nor = read(at["NORMAL"]) @ np.linalg.inv(m[:3, :3])
            nor = nor / np.maximum(1e-9, np.linalg.norm(nor, axis=1, keepdims=True))
            made.setdefault(p["material"], []).append((pos @ spin.T, nor @ spin.T, read(at["TEXCOORD_0"]).astype(np.float64), read(p["indices"]).astype(np.uint32).ravel()))
    everything = np.concatenate([q[0] for l in made.values() for q in l])
    low, high = everything.min(axis=0), everything.max(axis=0)
    low[1] = max(low[1], -10)
    shift = np.array([(low[0] + high[0]) / 2, low[1], (low[2] + high[2]) / 2])
    span = float((high - low).max())
    out, body, views, access, prims, mats, images, textures = {}, bytearray(), [], [], [], [], [], []

    def add(array, kind, count, target, **more):
        while len(body) % 4: body.append(0)
        views.append(dict(buffer=0, byteOffset=len(body), byteLength=array.nbytes, target=target))
        body.extend(array.tobytes())
        access.append(dict(bufferView=len(views) - 1, componentType=kind[0], type=kind[1], count=count, **more))
        return len(access) - 1

    def picture(ref, tag, quality):
        if ref is None: return None
        uri = g["images"][g["textures"][ref["index"]]["source"]]["uri"]
        file = f"{source}-{Path(uri).stem.replace(source + '_', '').replace('_1k', '')}.webp"
        if file not in out:
            v = entry["include"][uri]
            im = Image.open(open_bytes(fetch(v["url"], lock, accept, v["md5"])))
            small = size if tag == "c" else size if tag == "n" and size <= 512 else 512 if tag == "n" else 256
            im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") and tag == "c" else "RGB").resize((small, small), Image.LANCZOS)
            save(im, f"models/{file}", quality)
            images.append(dict(uri=file, mimeType="image/webp"))
            textures.append(dict(source=len(images) - 1, sampler=0))
            out[file] = len(textures) - 1
        return dict(index=out[file])

    for mat, list_ in made.items():
        base, pos, nor, uv, idx = 0, [], [], [], []
        for q in list_:
            pos.append(q[0]); nor.append(q[1]); uv.append(q[2]); idx.append(q[3] + base); base += len(q[0])
        pos, nor, uv, idx = (np.concatenate(v) for v in (pos, nor, uv, idx))
        pack = np.round((pos - shift - np.array([-span / 2, 0, -span / 2])) / span * 65535).clip(0, 65535).astype(np.uint16)
        pack = np.concatenate([pack, np.zeros((len(pack), 1), np.uint16)], axis=1)
        views_at = add(pack, (5123, "VEC3"), len(pack), 34962, normalized=True, min=[0, 0, 0], max=[65535] * 3)
        views[-1]["byteStride"] = 8
        n8 = np.concatenate([np.round(nor * 127), np.zeros((len(nor), 1))], axis=1).astype(np.int8)
        normal_at = add(n8, (5120, "VEC3"), len(n8), 34962, normalized=True); views[-1]["byteStride"] = 4
        uv_at = add(uv.astype(np.float32), (5126, "VEC2"), len(uv), 34962)
        flat = idx.astype(np.uint16) if base < 65536 else idx
        index_at = add(flat, (5123 if base < 65536 else 5125, "SCALAR"), len(flat), 34963)
        old = g["materials"][mat]
        pbr = old.get("pbrMetallicRoughness", {})
        new = dict(name=old["name"], pbrMetallicRoughness={k: pbr[k] for k in ("metallicFactor", "roughnessFactor", "baseColorFactor") if k in pbr})
        if (t := picture(pbr.get("baseColorTexture"), "c", 80)): new["pbrMetallicRoughness"]["baseColorTexture"] = t
        if (t := picture(pbr.get("metallicRoughnessTexture"), "r", 74)): new["pbrMetallicRoughness"]["metallicRoughnessTexture"] = t
        if (t := picture(old.get("normalTexture"), "n", 82)): new["normalTexture"] = t
        if old.get("alphaMode") in ("MASK", "BLEND"): new.update(alphaMode="MASK", alphaCutoff=.45)
        if old.get("doubleSided"): new["doubleSided"] = True
        mats.append(new)
        prims.append(dict(attributes=dict(POSITION=views_at, NORMAL=normal_at, TEXCOORD_0=uv_at), indices=index_at, material=len(mats) - 1))
    while len(body) % 4: body.append(0)
    doc = dict(asset=dict(version="2.0", generator="our-home-demo tools/assets.py", copyright=f"CC0, polyhaven.com/a/{source}"), extensionsUsed=["KHR_mesh_quantization"], extensionsRequired=["KHR_mesh_quantization"], scene=0,
               scenes=[dict(nodes=[0])], nodes=[dict(name=name, mesh=0, scale=[span] * 3, translation=[-span / 2, 0, -span / 2])], meshes=[dict(primitives=prims)], materials=mats, accessors=access, bufferViews=views, buffers=[dict(byteLength=len(body))])
    if images: doc.update(images=images, textures=textures, samplers=[dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497)])
    head = json.dumps(doc, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    (WEB / "models" / f"{name}.glb").write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(head) + len(body)) + struct.pack("<I4s", len(head), b"JSON") + head + struct.pack("<I4s", len(body), b"BIN\0") + bytes(body))
    dims = [round(float(v), 2) for v in high - low]
    return f"{name}: {sum(len(q[3]) for l in made.values() for q in l) // 3} triangles, {dims} m"


# ---- pictures made here
def leaves():
    """A small twig with leaves, as seen from the side. The trees and hedges are made of many of these."""
    random.seed(4)
    S = 1024
    im = Image.new("RGBA", (S, S), (70, 82, 40, 0))
    d = ImageDraw.Draw(im)

    def leaf(x, y, a, l, shade):
        w = l * random.uniform(.36, .46)
        side = lambda s: [(x + math.cos(a) * l * t - math.sin(a) * w * s * math.sin(math.pi * t ** .8) / 2, y + math.sin(a) * l * t + math.cos(a) * w * s * math.sin(math.pi * t ** .8) / 2) for t in [i / 12 for i in range(13)]]
        c = tuple(int(v * shade) for v in random.choice([(92, 108, 48), (104, 118, 56), (82, 100, 46), (116, 124, 62), (98, 104, 44)]))
        for s in (1, -1):
            p = side(s)
            d.polygon(p + [(x, y)], fill=tuple(int(v * (1.06 if s > 0 else .92)) for v in c) + (255,))
        d.line([(x, y), (x + math.cos(a) * l, y + math.sin(a) * l)], fill=tuple(int(v * 1.25) for v in c) + (255,), width=3)

    twigs = []
    for i in range(9):
        a = i / 9 * 2 * math.pi + random.uniform(-.2, .2)
        l = S * random.uniform(.30, .42)
        end = (S / 2 + math.cos(a) * l, S / 2 + math.sin(a) * l)
        d.line([(S / 2, S / 2), end], fill=(84, 66, 46, 255), width=7)
        twigs.append((a, l))
    for depth in range(3):
        for a, l in twigs:
            for k in range(7):
                t = (k + 1 + .5 * random.random()) / 7.6
                x, y = S / 2 + math.cos(a) * l * t, S / 2 + math.sin(a) * l * t
                leaf(x, y, a + random.choice([-1, 1]) * random.uniform(.35, 1.2), S * random.uniform(.09, .135), .62 + .2 * depth + random.uniform(-.06, .06))
    for t in twigs:
        leaf(S / 2 + math.cos(t[0]) * t[1] * .96, S / 2 + math.sin(t[0]) * t[1] * .96, t[0], S * .1, 1.05)
    alpha = im.split()[3]
    solid = im.convert("RGB")
    solid = Image.composite(solid, solid.filter(ImageFilter.GaussianBlur(20)), alpha)  # no light edge round the leaves
    solid.putalpha(alpha)
    save(solid.resize((512, 512), Image.LANCZOS), "textures/leaves.webp", 82)


def slabs(name, source, across, down, level, joint, warm=(1, 1, 1), seed=1, dark=.62, calm=0):
    """Large slabs with joints, cut from a plain material. Each slab has its own place in the material and its own shade."""
    rng = np.random.default_rng(seed)
    S = 1024
    a = np.asarray(Image.open(WEB / f"textures/{source}.webp").convert("RGB"), dtype=np.float32) / 255
    n = np.asarray(Image.open(WEB / f"textures/{source}-n.webp").convert("RGB"), dtype=np.float32) / 255
    a = a / a.mean() * level
    a = a * (1 - calm) + a.mean((0, 1)) * calm
    n = n * (1 - calm) + np.array([.5, .5, 1], np.float32) * calm
    out, normal = np.zeros((S, S, 3), np.float32), np.zeros((S, S, 3), np.float32)
    w, h = S // across, S // down
    for i in range(across):
        for j in range(down):
            y, x = rng.integers(0, S, 2)
            pick = lambda t: np.roll(np.roll(t, y, 0), x, 1)[:h, :w]
            out[j*h:(j+1)*h, i*w:(i+1)*w] = pick(a) * rng.uniform(.93, 1.07) * np.array(warm)
            normal[j*h:(j+1)*h, i*w:(i+1)*w] = pick(n)
    gap = np.zeros((S, S), np.float32)
    for i in range(across):
        gap[:, max(0, i*w):i*w+joint] = 1; gap[:, (i+1)*w-joint:(i+1)*w] = 1
    for j in range(down):
        gap[j*h:j*h+joint] = 1; gap[(j+1)*h-joint:(j+1)*h] = 1
    soft = np.asarray(Image.fromarray((gap * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.6)), dtype=np.float32) / 255
    gy, gx = np.gradient(soft)
    normal[..., 0] += gx * 1.3; normal[..., 1] -= gy * 1.3
    out *= (1 - dark * soft[..., None])
    save(Image.fromarray((out.clip(0, 1) * 255).astype(np.uint8)), f"textures/{name}.webp")
    save(Image.fromarray((normal.clip(0, 1) * 255).astype(np.uint8)), f"textures/{name}-n.webp", 84)


def art():
    """Four calm pictures for the walls, painted here."""
    inks = [[(222, 210, 192), (178, 112, 78), (62, 70, 88), (232, 224, 210), (140, 92, 74)], [(214, 218, 222), (70, 92, 120), (30, 40, 58), (232, 228, 220), (196, 160, 120)],
            [(230, 222, 208), (48, 46, 50), (190, 150, 104), (120, 110, 104), (210, 190, 160)], [(206, 196, 188), (150, 84, 70), (88, 60, 72), (228, 206, 180), (52, 50, 66)]]
    for k, ink in enumerate(inks):
        random.seed(20 + k)
        W, H = 640, 640
        im = Image.new("RGB", (W * 2, H * 2), ink[0]); d = ImageDraw.Draw(im)
        if k in (0, 3):
            for i in range(6):
                y = H * 2 * (.3 + .13 * i)
                pts = [(x, y + 90 * math.sin(x / 260 + i * 1.7 + k) + 40 * math.sin(x / 97 + i)) for x in range(0, W * 2 + 20, 20)]
                d.polygon(pts + [(W * 2, H * 2), (0, H * 2)], fill=ink[1 + (i + k) % 4])
            d.ellipse([W * 1.1, H * .22, W * 1.1 + 300, H * .22 + 300], fill=ink[3] if k == 0 else ink[1])
        else:
            for i in range(7):
                x, y, r = random.uniform(.2, 1.7) * W, random.uniform(.3, 1.7) * H, random.uniform(130, 420)
                box = [x - r, y - r * random.uniform(.5, 1), x + r, y + r * random.uniform(.5, 1)]
                (d.ellipse if i % 2 else d.rectangle)(box, fill=ink[1 + i % 4])
        a = np.asarray(im.resize((W, H), Image.LANCZOS), dtype=np.float32)
        a += np.random.default_rng(k).normal(0, 5, (H, W, 1))
        save(Image.fromarray(a.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.6)), f"textures/art{k}.webp", 78)


# ---- three.js
def vendor(package):
    """Copies what the page needs. The page has no import map (its rules forbid scripts written in the page), so 'three' is changed to a path."""
    if json.loads((package / "package.json").read_text())["version"] != THREE:
        raise SystemExit(f"This is not three.js {THREE}")
    names = {Path(f).name for f in THREE_FILES}
    for f in (WEB / "vendor").iterdir():
        if "bvh" not in f.name: f.unlink()
    for f in THREE_FILES:
        t = (package / f).read_text()
        t = re.sub(r"from '(?:three|(?:\.\.?/)+[\w/]*?([\w.]+\.js))'", lambda m: f"from './{m[1] or 'three.module.js'}'", t)
        for m in re.findall(r"from '\./([^']+)'", t):
            if m not in names: raise SystemExit(f"{f} also needs {m}")
        (WEB / "vendor" / Path(f).name).write_text(t)
    (WEB / "vendor" / "LICENSE-three.txt").write_text((package / "LICENSE").read_text())


def bvh(package):
    """Takes in three-mesh-bvh, which sorts triangles so that a ray finds them quickly. Only the slow and fine picture uses it."""
    if json.loads((package / "package.json").read_text())["version"] != BVH:
        raise SystemExit(f"This is not three-mesh-bvh {BVH}")
    t = (package / "build/index.module.js").read_text().replace("from 'three'", "from './three.module.js'", 1)
    t = "".join(l for l in t.splitlines(True) if not l.startswith("//# sourceMappingURL"))
    (WEB / "vendor" / "three-mesh-bvh.js").write_text(f"// three-mesh-bvh {BVH}, MIT, see LICENSE-three-mesh-bvh.txt. Changed here: only where it finds three.js.\n" + t)
    (WEB / "vendor" / "LICENSE-three-mesh-bvh.txt").write_text((package / "LICENSE").read_text())


def credits():
    used = sorted({j[0] for j in MODELS.values()}), sorted({j[0] for j in TEXTURES.values()})
    line = lambda l: "\n".join(f"- <https://polyhaven.com/a/{i}>" for i in l)
    (WEB / "CREDITS.md").write_text(f"""# Work by others in this folder

Written by `tools/assets.py`, which also fetched, checked and packed the files.

## three.js {THREE}

In `vendor`. MIT licence, see `vendor/LICENSE-three.txt`. Only the paths of the imports are changed. <https://threejs.org>

## three-mesh-bvh {BVH}

In `vendor`. MIT licence, see `vendor/LICENSE-three-mesh-bvh.txt`. Only the path of the import is changed. <https://github.com/gkjohnson/three-mesh-bvh>

## Models from Poly Haven

In `models`. CC0: free for any use, and no credit is asked for. Thank you all the same. The pictures are made smaller, and some plants have fewer parts.

{line(used[0])}

## Materials from Poly Haven

In `textures`. CC0. Made smaller, and the colours are changed. `paving`, `tiles` and `stone` are cut from the concrete below.

{line(used[1])}

## Made for this demo

The leaves and the pictures on the walls, in `textures`, are drawn by the same tool. The pictures in `pictures` are drawn by the page itself, with the button Photo. All other furniture, the house and the garden are built by the page itself.
""")
    files = sorted(p for d in ("vendor", "models", "textures") for p in (WEB / d).iterdir())
    (WEB / "files.json").write_text(json.dumps({str(p.relative_to(WEB)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}, indent=1) + "\n")
    print(f"{len(files)} files, {sum(p.stat().st_size for p in files) / 1e6:.1f} MB")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lock", action="store_true")
    p.add_argument("--three", type=Path)
    p.add_argument("--bvh", type=Path)
    a = p.parse_args()
    for d in ("vendor", "models", "textures"): (WEB / d).mkdir(exist_ok=True)
    lock = json.loads(LOCK.read_text()) if LOCK.exists() else {}
    if a.three: vendor(a.three)
    if a.bvh: bvh(a.bvh)
    for d in ("models", "textures"):
        for f in (WEB / d).iterdir(): f.unlink()
    with ThreadPoolExecutor(6) as pool:
        jobs = [pool.submit(texture, n, j, lock, a.lock) for n, j in TEXTURES.items()]
        for j in jobs: j.result()
    for n, j in MODELS.items(): print(model(n, j, lock, a.lock))
    slabs("paving", "concrete", 2, 3, .60, 4, (1.02, 1, .96))
    slabs("tiles", "concrete", 2, 2, .66, 2, (1.01, 1, .98), 5, .34, .55)
    slabs("stone", "concrete", 3, 8, .52, 2, (1.03, 1, .95), 9)
    leaves()
    art()
    if a.lock: LOCK.write_text(json.dumps(lock, indent=1, sort_keys=True) + "\n")
    credits()


if __name__ == "__main__":
    main()
