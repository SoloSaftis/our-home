"""One home from its file, with the people of the demo."""
from pathlib import Path

from .demo import Demo, DemoClock
from .home import RIGHTS, Home, pretend
from .people import People
from .server import App


def make(path, folder):
    home = Home.read(path)
    pretend(home.data)
    home = Home(home.data)
    people = People(Path(folder) / "people.json", home)
    shown = []
    known = home.data.get("demo_people", [])
    if not any(p.get("owner") is True for p in known):  # somebody must be able to come in and look
        known = [dict(name="Owner", owner=True, note="Sees everything"), *known]
    for p in known:
        owner = p.get("owner") is True
        who = people.add(p["name"], owner)
        if not owner:  # the rooms of another drawing may be gone
            people.access(who, [i for i in p.get("rooms", []) if i in home.rooms], [r for r in p.get("rights", []) if r in RIGHTS])
        shown.append((who, p["name"], str(p.get("note", ""))))
    clock = DemoClock(home.tz)
    return App(home, people, Demo(home, clock), clock), shown
