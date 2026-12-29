"""python3 -m ourhome demo [home.json] [port]   or   python3 -m ourhome check home.json"""
import sys
import tempfile
from pathlib import Path

from .demo import Demo, DemoClock
from .home import Home, Wrong
from .people import People
from .server import App, serve

ROOT = Path(__file__).resolve().parent.parent


def make(path, folder):
    home = Home.read(path)
    people = People(Path(folder) / "people.json", home)
    shown = []
    for p in home.data.get("demo_people", []):
        who = people.add(p["name"], p.get("owner", False))
        if not p.get("owner"):
            people.access(who, p["rooms"], p["rights"])
        shown.append((who, p["name"], p["note"]))
    clock = DemoClock(home.tz)
    return App(home, people, Demo(home, clock), clock), shown


def main(args):
    what, path = args[0] if args else "", args[1] if len(args) > 1 else ROOT / "home.json"
    try:
        if what == "check":
            h = Home.read(path)
            print(f"{h.name}: {len(h.data['floors'])} floors, {len(h.rooms)} rooms, {len(h.lights)} lamps, {sum(bool(r.get('heating')) for r in h.rooms.values())} heaters. No mistakes found.")
        elif what == "demo":
            port = int(args[2]) if len(args) > 2 else 47870
            with tempfile.TemporaryDirectory(prefix="our-home-demo-") as folder:  # nothing is kept when the demo stops
                app, shown = make(path, folder)
                server = serve(app, port, shown)
                print(f"Open http://127.0.0.1:{port}", flush=True)
                try:
                    server.serve_forever()
                except KeyboardInterrupt:
                    pass
        else:
            sys.exit(__doc__)
    except Wrong as e:
        sys.exit(f"The home file needs a change:\n{e}")
    except OSError as e:
        sys.exit(f"It could not start: {e.strerror or e}")


main(sys.argv[1:])
