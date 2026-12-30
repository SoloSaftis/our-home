"""One home from its file, with the people of the demo."""
from pathlib import Path

from .demo import Demo, DemoClock
from .home import Home
from .people import People
from .server import App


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
