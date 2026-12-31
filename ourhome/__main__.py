"""Our Home.

  python3 -m ourhome demo [home.json] [port]    the invented home, with made-up readings
  python3 -m ourhome check home.json            tells what is wrong in a home file

A real home, through Home Assistant. Do them in this order. Everything is kept in the folder my:

  python3 -m ourhome connect                    asks for the address and the key of Home Assistant
  python3 -m ourhome draft                      makes my/home.json from the areas in Home Assistant
  python3 -m ourhome furnish my/home.json       adds furniture and lamp fittings after saving a copy
  python3 -m ourhome names [kind]               the names in Home Assistant, to copy into the file. Changes nothing
  python3 -m ourhome compare                    looks for every name of my/home.json in Home Assistant. Changes nothing
  python3 -m ourhome owner                      your own name and password for the page
  python3 -m ourhome run [port] [--name NAME]   the page, for this computer. NAME: see docs/REAL-HOME.md

  python3 -m ourhome mcp [address]              for an AI program that starts its helpers itself: see docs/AI.md
"""
import errno
import getpass
import json
import os
import sys
import tempfile
import threading
from pathlib import Path

from .home import Home, Wrong
from .house import make
from .people import No, People
from .server import App, serve

ROOT = Path(__file__).resolve().parent.parent
MY = ROOT / "my"


def told(h): return f"{h.name}: {len(h.data['floors'])} floors, {len(h.rooms)} rooms, {len(h.lights)} lamps, {sum(bool(r.get('heating')) for r in h.rooms.values())} heaters. No mistakes found."


def port_of(text):
    if not str(text).isdigit() or not 1024 <= int(text) <= 65535:
        sys.exit("The port must be a number from 1024 to 65535")
    return int(text)


def run(server, port):
    print(f"Open http://127.0.0.1:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


def home():
    from .real import fit
    file = MY / "home.json"
    if not file.exists():
        sys.exit("There is no my/home.json yet. Run: python3 -m ourhome draft")
    data, aside = fit(Home.read(file).data)
    if aside:
        print("Not used with a real home yet, and left out:", ", ".join(aside))
    return Home(data)


def private(file, text):
    with os.fdopen(os.open(file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf8") as f:
        f.write(text)


def connect():
    from .link import Link, address, keep
    print("The address is what you write in the browser to open Home Assistant, for example http://homeassistant.local:8123")
    try:
        url = address(input("Address: "))
    except ValueError as e:
        sys.exit(str(e))
    print("The key is made in Home Assistant: press your name at the bottom left, then Security, then Long-lived access tokens. It is not shown while you paste it.")
    key = getpass.getpass("Key: ").strip()
    if not key or not key.isascii() or not key.isprintable() or " " in key:
        sys.exit("That is not a whole key. Copy it again in Home Assistant, all of it and nothing else")
    link = Link(url, key)
    c, n = link.config(), len(link.states())
    keep(MY, url, link._key)
    print(f"Connected to Home Assistant {c['version']}. It has {n} names. The key is in my/connection.json, which only you can read.")


def draft():
    from .draft import draft as begin
    from .link import kept
    file = MY / "home.json"
    if file.exists():
        sys.exit("my/home.json is there already, and is not written over. Move it away first if you want a new one")
    link = kept(MY)
    c = link.config()
    h, notes, wrong = begin(c.get("location_name") or "Our home", c.get("time_zone") or "UTC", link.areas(), link.states())
    if h["floors"]:
        private(file, json.dumps(h, indent=1, ensure_ascii=False) + "\n")
        print(f"my/home.json is made: {sum(len(f['rooms']) for f in h['floors'])} rooms. Measure your rooms, and put the drawing right: docs/HOME-FILE.md tells how")
        print("It is look only: nothing can be changed at home until you say so under allow in the file.")
    for n in notes + wrong:
        print("- " + n)


def careful(r):
    for e in r.doors():
        print(f"Take it out of blinds: {e} is a door or a gate. It is never moved from here")
    for e in r.unknown():
        print(f"Home Assistant does not say what {e} is, so it is not moved from here. If it is a blind, write \"sure\": true beside it in the home file")
    if r.switches():
        print("These switches are used as lamps. Be sure that none of them opens a door:", ", ".join(r.switches()))


def names(want):
    """The names in Home Assistant, to copy into the home file."""
    from .link import kept
    rows = kept(MY).states()
    kinds = sorted({e.split(".")[0] for e in rows})
    if want is None:
        print("Kinds: " + ", ".join(kinds))
        print("For the names of one kind, for example: python3 -m ourhome names camera")
        return
    for e in sorted(e for e in rows if e.split(".")[0] == want):
        a = rows[e].get("attributes")
        name = a.get("friendly_name") if isinstance(a, dict) else None
        print(e + (f"   {name[:80]}" if isinstance(name, str) else ""))
    if want not in kinds:
        print("There are none of that kind. Kinds: " + ", ".join(kinds))


def compare():
    from .link import kept
    from .real import GONE, Real
    r = Real(home(), kept(MY))
    missing = {e: w for e, w in r.names.items() if e not in r.now}
    silent = {e: w for e, w in r.now.items() if w["state"] in GONE}
    for e, w in missing.items():
        print(f"Not in Home Assistant: {e} ({w})")
    for e in silent:
        print(f"Does not answer now: {e} ({r.names[e]})")
    careful(r)
    print(f"{len(r.names)} names, {len(missing)} missing, {len(silent)} silent. Nothing was changed.")
    sys.exit(1 if missing else 0)


def owner():
    people = People(MY / "people.json", home())
    who = next((i for i, p in people.all.items() if p["owner"]), None)
    print("A new password for the owner. All the owner's phones are signed out." if who else "The owner sees everything and gives others their rooms.")
    name = people.all[who]["name"] if who else input("Your name: ")
    user, word = input("Username: "), getpass.getpass("Password, at least 10 characters: ")
    if word != getpass.getpass("Once more: "):
        sys.exit("They were not the same. Nothing was kept")
    who = who or people.add(name, True)
    try:
        people.password(who, user, word)
    except No:
        if "user" not in people.all[who]:  # nobody half made
            del people.all[who]
            people.save()
        raise
    print("Kept in my/people.json. If the page runs, stop it and start it again.")


def real(args):
    names, port = [], 47880
    while args:
        a = args.pop(0)
        if a == "--name" and args:
            names.append(args.pop(0))
        else:
            port = port_of(a)
    from .link import kept
    from .real import Real
    h = home()
    people = People(MY / "people.json", h)
    if not any(p["owner"] and "password" in p for p in people.all.values()):
        sys.exit("There is no owner yet. Run: python3 -m ourhome owner")
    house = Real(h, kept(MY))
    careful(house)
    app = App(h, people, house)
    server = serve(app, port, names=names)
    for work in (house.watch_for_ever, house.weather_for_ever, house.slow_for_ever):
        threading.Thread(target=work, daemon=True).start()
    print(f"{h.name}, through Home Assistant. " + ("Changes are allowed." if h.allow["change"] else "Look only."))
    run(server, port)


def main(args):
    what, path = args[0] if args else "", args[1] if len(args) > 1 else ROOT / "home.json"
    try:
        if what == "check":
            print(told(Home.read(path)))
        elif what == "furnish" and len(args) == 2:
            from .furnish import furnish_file
            for line in furnish_file(path):
                print(line)
        elif what == "demo":
            port = port_of(args[2]) if len(args) > 2 else 47870
            with tempfile.TemporaryDirectory(prefix="our-home-demo-") as folder:  # nothing is kept when the demo stops
                app, shown = make(path, folder)
                run(serve(app, port, shown), port)
        elif what == "run":
            real(args[1:])
        elif what == "mcp" and len(args) < 3:
            from .mcpline import line
            if not (key := os.environ.get("OUR_HOME_AI_KEY", "").strip()):
                sys.exit("Put the AI key in OUR_HOME_AI_KEY. The owner makes one under People. See docs/AI.md")
            line(args[1] if len(args) > 1 else "http://127.0.0.1:47880/mcp", key)
        elif what == "names" and len(args) < 3:
            names(args[1] if len(args) > 1 else None)
        elif what in ("connect", "draft", "compare", "owner") and len(args) == 1:
            {"connect": connect, "draft": draft, "compare": compare, "owner": owner}[what]()
        else:
            sys.exit(__doc__)
    except Wrong as e:
        sys.exit(f"The home file needs a change:\n{e}")
    except No as e:
        sys.exit(e.text)
    except FileNotFoundError as e:
        sys.exit(f"There is no file {e.filename}")
    except OSError as e:
        if e.errno == errno.EADDRINUSE:
            sys.exit("That port is taken by another program. Choose another number: PORT=47990 ./start.sh for the demo, or: python3 -m ourhome run 47990")
        sys.exit(f"It could not start: {e.strerror or e}")
    except Exception as e:
        if type(e).__name__ == "NoContact":
            sys.exit(str(e))
        raise
    except KeyboardInterrupt:
        sys.exit("\nStopped. Nothing more was done")


if __name__ == "__main__":
    main(sys.argv[1:])
