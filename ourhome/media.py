"""Speakers and televisions, and an invented music library. No sound is made: the program only keeps the place in each song."""
import math

from .demo import chance

# Every artist, album, song, playlist and station here is made up for this demo.
ALBUMS = [
    ("tidemarks", "Tidemarks", "Harrowgate Lane", "Folk", ["Low Water", "The Ferryman's Coat", "Salt on the Sill", "Nine Mile Light", "Tidemarks", "Home by Lantern"]),
    ("glasshouse", "Glasshouse", "Ottoline Vey", "Jazz", ["Condensation", "Fern, Slowly", "A Pane for Marian", "Late Watering", "Glasshouse", "Tomato Blues"]),
    ("northfacing", "North Facing", "Pale Orchard", "Indie", ["North Facing", "Borrowed Bicycle", "Tuesday's Weather", "Cold Tap", "Half a Postcode", "Loft Conversion"]),
    ("smallhours", "Small Hours", "Ines Calloway Trio", "Jazz", ["One Lamp On", "Nobody's Stairs", "Kettle at Three", "Small Hours", "Slippers", "First Bus"]),
    ("engines", "Quiet Engines", "Varde", "Electronic", ["Ignition", "Quiet Engines", "Idle Lights", "Overnight Ferry", "Copper Coil", "Arrival, Fog"]),
    ("allotment", "Allotment Songs", "The Marrow Sisters", "Folk", ["Plot Thirty-One", "Runner Beans", "Rain Gauge", "The Shed Has Windows", "Wheelbarrow Waltz"]),
    ("lanterns", "Paper Lanterns", "Sol Aranda Quintet", "Latin", ["Paper Lanterns", "Patio at Nine", "Lime and Ice", "Your Other Shoes", "Dance, Then Dishes", "Last Guests"]),
    ("kites", "Kite Weather", "Bramble and Finch", "Pop", ["Kite Weather", "Seven Jumpers", "Ice Cream Van", "Long Way Round", "Pocket Money", "Sunburn"]),
    ("weather", "Studies for Weather", "Emil Hartvig", "Classical", ["Drizzle, in C", "Study for Wind", "Clearing", "Three Clouds", "Study for Snow", "Evening Pressure"]),
    ("atlas", "Pocket Atlas", "Nightboat", "Electronic", ["Pocket Atlas", "Inland Sea", "Twelve Bridges", "Customs", "Slow Train East", "The Map Folds Wrong"]),
    ("denim", "Second-Hand Denim", "Rusty Alder", "Rock", ["Second-Hand Denim", "Gravel Drive", "Amp in the Kitchen", "Neighbours Don't Mind", "Two Chords Down"]),
    ("moon", "The Moon Has Slippers", "Auntie Plum", "Children", ["The Moon Has Slippers", "Badger on a Bus", "Count the Spoons", "Sleepy Tractor", "Goodnight, Radiator"]),
]
PLAYLISTS = [
    ("morning", "Easy morning", ["glasshouse", "tidemarks", "weather"]), ("party", "Garden evening", ["lanterns", "kites", "denim"]),
    ("dinner", "Dinner", ["smallhours", "glasshouse"]), ("focus", "Homework", ["weather", "engines", "atlas"]),
    ("kitchen", "Loud in the kitchen", ["denim", "kites", "northfacing"]), ("bedtime", "Bedtime", ["moon", "weather"]),
]
RADIO = [("harbour", "Harbour FM", "Easy songs and the shipping news"), ("meridian", "Radio Meridian", "Classical, day and night"),
         ("kiosk", "Kiosk", "New songs, few words"), ("talk", "The Long Table", "Talk and stories")]
SOURCES = {"tv": ["Channels", "Larkfield Films", "Pinwheel", "Games console"], "projector": ["Larkfield Films", "Pinwheel", "Games console"]}
SHOWN = {"Channels": "Gardens of the North", "Larkfield Films": "The Lighthouse Keeper's Holiday", "Pinwheel": "Captain Teapot", "Games console": "Marble Run 4"}


def library():
    tracks, albums = {}, []
    for id, name, artist, style, songs in ALBUMS:
        ids = []
        for i, song in enumerate(songs):
            key = f"{id}_{i + 1}"
            tracks[key] = dict(name=song, artist=artist, album=id, len=round(140 + 160 * chance("song", key)))
            ids.append(key)
        albums.append(dict(id=id, name=name, artist=artist, style=style, tracks=ids))
    of = {a["id"]: a["tracks"] for a in albums}
    lists = [dict(id=i, name=n, tracks=[t for k in range(6) for a in parts if k < len(of[a]) for t in [of[a][k]]]) for i, n, parts in PLAYLISTS]
    return dict(tracks=tracks, albums=albums, playlists=lists, radio=[dict(id=i, name=n, note=t) for i, n, t in RADIO])


LIBRARY = library()
KINDS = {"speaker", "shelf", "ceiling", "garden", "tv", "projector"}


class Wrong(ValueError):
    pass


def tracks_of(what):
    """What is played for a name like album:tidemarks, playlist:dinner, track:tidemarks_2 or radio:kiosk."""
    kind, _, id = str(what).partition(":")
    if kind == "track" and id in LIBRARY["tracks"]:
        return [id], None
    if kind in ("album", "playlist"):
        q = next((q for q in LIBRARY[kind + "s"] if q["id"] == id), None)
        if q:
            return list(q["tracks"]), None
    if kind == "radio" and any(q["id"] == id for q in LIBRARY["radio"]):
        return [], id
    raise Wrong("That is not in the library")


class Media:
    """Rooms that play together share one queue, kept under the player that leads them."""
    def __init__(self, home, t):
        self.players = {p["id"]: p for p in home.data.get("media", [])}
        self.lead = {i: i for i in self.players}
        self.volume = {i: 12 + round(18 * chance("volume", i)) for i in self.players}
        self.queues = {i: self.empty() for i in self.players}
        self.tv = {i: dict(on=False, source=SOURCES[p["kind"]][0], playing=True) for i, p in self.players.items() if p["kind"] in SOURCES}
        self.t = t
        for i, what in home.data.get("demo_music", {}).items():
            self.start(i, what)

    @staticmethod
    def empty():
        return dict(tracks=[], at=0, pos=0.0, playing=False, radio=None, shuffle=False, repeat=False, name=None)

    def group(self, id):
        return [i for i in self.players if self.lead[i] == self.lead[id]]

    def queue(self, id):
        return self.queues[self.lead[id]]

    def advance(self, t):
        dt, self.t = max(0, t - self.t), t
        for q in self.queues.values():
            if not q["playing"] or q["radio"] or not q["tracks"]:
                continue
            q["pos"] += dt
            total = sum(LIBRARY["tracks"][i]["len"] for i in q["tracks"])
            if q["repeat"] and q["pos"] > total:
                q["pos"] = q["pos"] % total
            while q["pos"] >= (n := LIBRARY["tracks"][q["tracks"][q["at"]]]["len"]):
                q["pos"] -= n
                if q["at"] + 1 < len(q["tracks"]):
                    q["at"] += 1
                elif q["repeat"]:
                    q["at"] = 0
                else:
                    q.update(playing=False, at=0, pos=0.0)
                    break

    def quiet_tv(self, id):
        for i in self.group(id):
            if i in self.tv:
                self.tv[i]["on"] = False

    def start(self, id, what, at=0):
        tracks, radio = tracks_of(what)
        q = self.queue(id)
        if tracks and not (type(at) is int and 0 <= at < len(tracks)):
            raise Wrong("That is not in the library")
        q.update(tracks=tracks, radio=radio, at=at, pos=0.0, playing=True, name=what)
        if q["shuffle"] and tracks:
            self.mix(q)
        self.quiet_tv(id)

    def mix(self, q):
        now, rest = q["tracks"][q["at"]], q["tracks"][:q["at"]] + q["tracks"][q["at"] + 1:]
        q.update(tracks=[now] + sorted(rest, key=lambda i: chance("mix", i, int(self.t))), at=0)

    def leave(self, id):
        """One room goes out of its group and becomes silent. The others go on."""
        others = [i for i in self.group(id) if i != id]
        if others and self.lead[id] == id:  # the leader leaves: the next room keeps the music
            self.queues[others[0]] = self.queues[id]
            for i in others:
                self.lead[i] = others[0]
        self.lead[id], self.queues[id] = id, self.empty()

    def do(self, act, id, mine, **data):
        p = self.players[id]
        q = self.queue(id)
        song = bool(q["tracks"])
        only = lambda *keys: data.keys() == set(keys)
        if act == "play" and data.keys() <= {"what", "at"} and "what" in data:
            self.start(id, data["what"], data.get("at", 0))
        elif act == "toggle" and only():
            if p["id"] in self.tv and self.tv[id]["on"]:
                self.tv[id]["playing"] = not self.tv[id]["playing"]
            elif song or q["radio"]:
                q["playing"] = not q["playing"]
                if q["playing"]:
                    self.quiet_tv(id)
            else:
                raise Wrong("Choose some music first")
        elif act in ("next", "previous") and only() and song:
            if act == "previous" and q["pos"] > 4:
                q["pos"] = 0.0
            else:
                q.update(at=(q["at"] + (1 if act == "next" else -1)) % len(q["tracks"]), pos=0.0)
        elif act == "seek" and only("to") and song and type(data["to"]) in (int, float) and math.isfinite(data["to"]) and 0 <= data["to"] < LIBRARY["tracks"][q["tracks"][q["at"]]]["len"]:
            q["pos"] = float(data["to"])
        elif act == "volume" and only("value") and type(data["value"]) is int and 0 <= data["value"] <= 100:
            self.volume[id] = data["value"]
        elif act == "add" and only("what"):
            tracks, radio = tracks_of(data["what"])
            if radio or len(q["tracks"]) + len(tracks) > 200:
                raise Wrong("That cannot be put in the queue")
            if not song:
                self.start(id, data["what"])
            else:
                q["tracks"] += tracks
        elif act == "drop" and only("at") and type(data["at"]) is int and 0 <= data["at"] < len(q["tracks"]) and data["at"] != q["at"]:
            del q["tracks"][data["at"]]
            q["at"] -= data["at"] < q["at"]
        elif act == "jump" and only("at") and type(data["at"]) is int and 0 <= data["at"] < len(q["tracks"]):
            q.update(at=data["at"], pos=0.0, playing=True)
        elif act == "shuffle" and only("on") and type(data["on"]) is bool:
            q["shuffle"] = data["on"]
            if data["on"] and song:
                self.mix(q)
        elif act == "repeat" and only("on") and type(data["on"]) is bool:
            q["repeat"] = data["on"]
        elif act == "join" and only("to") and data["to"] in mine and data["to"] != id and self.lead[data["to"]] != self.lead[id]:
            self.leave(id)
            self.lead[id] = self.lead[data["to"]]
            if id in self.tv:
                self.tv[id]["on"] = False
        elif act == "leave" and only() and len(self.group(id)) > 1:
            self.leave(id)
        elif act == "move" and only("to") and data["to"] in mine and data["to"] not in self.group(id) and (song or q["radio"]):
            to, was = data["to"], q
            self.leave(to)
            self.leave(id) if len(self.group(id)) > 1 else None
            if was is self.queues.get(id):
                self.queues[id] = self.empty()
                self.queues[to] = was
            else:  # the rest of the group goes on, so the new room gets a copy
                self.queues[to] = {**was, "tracks": list(was["tracks"])}
            self.quiet_tv(to)
        elif act == "tv" and only("on") and type(data["on"]) is bool and id in self.tv:
            self.tv[id].update(on=data["on"], playing=True)
            if data["on"]:
                if len(self.group(id)) > 1:
                    self.leave(id)
                self.queues[id]["playing"] = False
        elif act == "source" and only("source") and id in self.tv and data["source"] in SOURCES[p["kind"]]:
            self.do("tv", id, mine, on=True)
            self.tv[id]["source"] = data["source"]
        else:
            raise Wrong("That cannot be done")

    def view(self, mine):
        """The players of some rooms. A group is shown with the names this person may see, and how many more there are."""
        out = []
        for i in mine:
            p, q, tv = self.players[i], self.queue(i), self.tv.get(i)
            now = None
            if q["radio"]:
                r = next(r for r in LIBRARY["radio"] if r["id"] == q["radio"])
                now = dict(radio=r["id"], title=r["name"], artist=r["note"])
            elif q["tracks"]:
                t = LIBRARY["tracks"][q["tracks"][q["at"]]]
                now = dict(id=q["tracks"][q["at"]], title=t["name"], artist=t["artist"], album=t["album"], len=t["len"], pos=round(q["pos"], 1))
            group = self.group(i)
            row = dict(id=i, name=p["name"], room=p["room"], kind=p["kind"], volume=self.volume[i], playing=q["playing"], now=now, group=[j for j in group if j in mine], more=sum(j not in mine for j in group),
                       leader=self.lead[i] if self.lead[i] in mine else None, queue=q["tracks"], at=q["at"], shuffle=q["shuffle"], repeat=q["repeat"])
            if tv:
                row["tv"] = dict(tv, title=SHOWN[tv["source"]], sources=SOURCES[p["kind"]])
                if tv["on"]:
                    row["playing"] = tv["playing"]
            out.append(row)
        return out
