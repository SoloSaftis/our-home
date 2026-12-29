"""Looks for traces of a real home in this folder and in its git history, before anything is shared.

    python3 tools/privacy_check.py PRIVATE_FOLDER [--words FILE]

PRIVATE_FOLDER is your own private copy: its home file, notes and code. The list of words to look for is made from it each time,
in memory only. It is never written into this folder. --words adds your own list, one word or name on each line; keep it elsewhere.
The words found are shown on your screen, so do not share the output either.
"""
import argparse
import getpass
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
TEXT = {".json", ".md", ".txt", ".yaml", ".yml", ".py", ".js", ".html", ".css", ".sh", ".toml", ".svg", ""}
ENTITY = re.compile(r"\b(?:light|switch|climate|lock|binary_sensor|sensor|input_[a-z]+|media_player|vacuum|automation|alarm_control_panel|calendar|weather|person|device_tracker|button|scene|script|cover|fan|camera|number|select|todo|update|notify)\.([a-z0-9_]{4,})\b")
# Ordinary words that every home may use. Only a name made of nothing else is left out.
ORDINARY = set("""a all alarm and app at automatic away back balcony bath bathroom bed bedroom bedside brass bulb button candle ceiling closed coffee contact cooking corner day desk dining dishwasher door doors down downlights dryer
electricity energy entrance evening fan first floor for freezer fridge front garden glass ground guest hall hanging heat heater heating home house humidity in kitchen lamp lamps landing laundry led left library light lights living lock locked lower machine
main maker mirror mode morning motion movement night of off office on open outside oven panel power presence reading right room rooms second sensor shower sink sleep sofa spot spots spotlights stairs strip switch table temperature terrace third toilet track tv upper wall
washer washing water weather window windows with work 1st 2nd 3rd everything unknown unavailable true false europe london english
background blue calendar cameras casa code config cool cost current dataset direction disabled file flex heaters history hour httponly javascript link locks machines media month nabu name node openings owner password path plan position pressed price private python readme samesite state studio thread viewport warming
accuracy apis applied assist authorization camera chrome content security policy dinner distance efficient empirical enter environment example factors fromisoformat if none match init install intensity license modification noise optimization
penumbra primary progress proto quaternion release rgba safari saturday scene set cookie setting startswith to do traverse urls user agent webgl2""".split())


def strings(v):
    if isinstance(v, dict):
        for k, x in v.items():
            if re.search(r"[A-ZÆØÅ0-9]", str(k)): yield str(k)  # a key with a capital or a number is a name, the others are only headings
            yield from strings(x)
    elif isinstance(v, list):
        for x in v:
            yield from strings(x)
    elif isinstance(v, str):
        yield v


def private_words(folder, extra):
    words, prints = {}, {}
    def add(w, why):
        w = w.strip().lower()
        if len(w) >= 4 and not all(p in ORDINARY or p.isdigit() for p in re.findall(r"[^\W_]+", w)):
            words.setdefault(w, why)
    capital, small = {}, set()
    for f in folder.rglob("*"):
        if not f.is_file() or f.is_symlink() or {".git", "__pycache__", "node_modules"} & set(f.parts):
            continue
        data = f.read_bytes()
        if len(data) > 200:
            prints[hashlib.sha256(data).hexdigest()] = f.name
        if f.suffix.lower() not in TEXT or len(data) > 5_000_000:
            continue
        t = data.decode("utf8", "ignore")
        for m in ENTITY.finditer(t):
            if len(m[1]) >= 7 and not re.fullmatch(r"(turn_o[nf]+|set_[a-z_]+|toggle|trigger|addeventlistener|createelement)", m[1]):
                add(m[0], "name of a device")
                add(m[1], "name of a device")
        for m in re.finditer(r"[\w.+-]+@[\w-]+\.[\w.]+", t): add(m[0], "e-mail address")
        for m in re.finditer(r"\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))(?:\.\d{1,3}){2,3}\b", t): add(m[0], "address in a home network")
        for m in re.finditer(r"[a-z0-9-]+\.(?:ui\.nabu\.casa|duckdns\.org|ts\.net)", t): add(m[0], "internet address")
        for m in re.finditer(r"\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b", t, re.I): add(m[0], "device address")
        for m in re.finditer(r'poly:"([\d, ]{20,})"', t): add(m[1], "shape of a room")
        if f.name == "house.json":
            for s in strings(json.loads(t)):
                if len(s) <= 80: add(s, "word in the private home file")
                if "/" in s and len(s) < 40: [add(p, "place") for p in s.split("/")]
        if f.suffix == ".md":  # names of people, places and makes: always with a capital, also inside a sentence
            for m in re.finditer(r"(?<=[a-zæøå,] )([A-ZÆØÅ][\wæøåÆØÅ-]{3,})", t): capital[m[1]] = capital.get(m[1], 0) + 1
            small |= set(re.findall(r"\b[a-zæøå]{4,}\b", t))
    for w in capital:
        if w.lower() not in small: add(w, "name in the private notes")
    for w in (getpass.getuser(), socket.gethostname(), str(Path.home())): add(w, "this computer")
    for k in ("user.name", "user.email"):
        for v in subprocess.run(["git", "config", "--global", k], capture_output=True, text=True).stdout.split("\n"): add(v, "git name")
    for r in [folder]:
        for u in re.findall(r"[:/]([\w.-]+)/([\w.-]+?)(?:\.git)?\s", subprocess.run(["git", "-C", str(r), "remote", "-v"], capture_output=True, text=True).stdout): [add(p, "private repository") for p in u]
    for w in extra: words[w.lower()] = "your own list"
    return words, prints


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("private", type=Path)
    p.add_argument("--words", type=Path)
    a = p.parse_args()
    if not a.private.is_dir(): sys.exit("That private folder does not exist")
    if a.words and HERE in a.words.resolve().parents: sys.exit("Keep the list of words outside this folder")
    extra = [w.strip() for w in a.words.read_text().splitlines() if len(w.strip()) > 2] if a.words else []
    words, prints = private_words(a.private.resolve(), extra)
    if len(words) < 20: sys.exit(f"Only {len(words)} private words were found. That is too few to trust the answer.")
    known = set(filter(None, os.environ.get("KNOWN_OK", "").lower().split(",")))
    seek = {w: re.compile(r"(?<![^\W_])" + re.escape(w) + r"(?![^\W_])") for w in words if w not in known}
    def look(text): return {w for w, whole in seek.items() if w in text and whole.search(text)}  # the plain search first, it is quick also in large files
    bad, files, pictures = 0, 0, []

    def check(where, data):
        nonlocal bad
        h = hashlib.sha256(data).hexdigest()
        if h in prints:
            bad += 1; print(f"SAME FILE  {where} is the private {prints[h]}")
        packed = b"\0" in data[:4000]  # a picture: three or four letters turn up in it by chance, a longer word does not
        for w in sorted({w for w in look(data.decode("utf8", "ignore").lower()) if not packed or len(w) > 5} | look(str(where).lower())):
            bad += 1; print(f"FOUND      {where}: {w!r} ({words[w]})")

    for f in sorted(HERE.rglob("*")):
        q = f.relative_to(HERE)
        if f.is_file() and ".git" not in q.parts and "__pycache__" not in q.parts and q.parts[0] not in ("my", "data"):
            files += 1; check(q, f.read_bytes())
            if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif"): pictures.append(str(q))
    git = lambda *x: subprocess.run(["git", "-C", str(HERE), *x], capture_output=True).stdout
    check("git: names, dates and messages", git("log", "--all", "--format=%an %ae %cn %ce %s %b"))
    blobs = [l.split() for l in git("cat-file", "--batch-all-objects", "--batch-check").decode().splitlines()]
    for h, kind, _ in blobs:
        if kind == "blob": check("git: old file " + h[:10], git("cat-file", "blob", h))
    print(f"{len(words)} private words, {files} files and {sum(k == 'blob' for _, k, _ in blobs)} files in the git history looked at.")
    if pictures: print("A person must look at these pictures, the words in them are not read:\n  " + "\n  ".join(pictures))
    print("NOT CLEAN" if bad else "Nothing from the private home was found.")
    sys.exit(bad > 0)


main()
