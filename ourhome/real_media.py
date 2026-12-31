"""Music and TV of a real home."""
import re
from collections import Counter
from datetime import datetime

from .people import No
from .real_part import Part

# MediaPlayerEntityFeature in Home Assistant
ACTIONS = {"pause": (1, "media_pause"), "seek": (2, "media_seek"), "volume": (4, "volume_set"),
           "previous": (16, "media_previous_track"), "next": (32, "media_next_track"),
           "on": (128, "turn_on"), "off": (256, "turn_off"), "source": (2048, "select_source"),
           "play": (16384, "media_play"), "join": (524288, "join"), "leave": (524288, "unjoin")}
SCREENS = ("tv", "projector")
STATES = ("off", "standby", "on", "idle", "playing", "paused", "buffering")
ADDRESS = re.compile(r"[/\\@]|\w+\.\w+|::|(?:[0-9a-f]+:){3}|bearer |token=", re.I)


def label(v, limit=160):
    if isinstance(v, str) and 0 < len(v) <= limit and v.strip() and v.isprintable() and not ADDRESS.search(v):
        return v


def within(v, high):
    return v if type(v) in (int, float) and 0 <= v <= high else None


def track(a, playing, t):
    length = within(a.get("media_duration"), 86400 * 7) or None
    pos = within(a.get("media_position"), length or 86400 * 7)
    at = a.get("media_position_updated_at")
    if playing and pos is not None and at is not None:
        try:
            stamp = datetime.fromisoformat(at) if isinstance(at, str) and len(at) <= 48 else None
            age = t - stamp.timestamp() if stamp and stamp.tzinfo else None
            pos = within(pos + age, length or 86400 * 7) if age is not None and age >= 0 else None
        except (ValueError, OverflowError, OSError):
            pos = None
    return dict(title=label(a.get("media_title")), artist=label(a.get("media_artist")),
                album=label(a.get("media_album_name")), len=length, pos=pos)


class Media(Part):
    parts = {"media", "moods"}

    def __init__(self, real):
        super().__init__(real)
        rows = self.data.get("media", [])
        # A player listed twice could give a second room control over it.
        counts = Counter(p["media"] for p in rows)
        self.players = {p["id"]: p for p in rows if counts[p["media"]] == 1}
        self.ids = {p["media"]: i for i, p in self.players.items()}

    def names(self):
        return {p["media"]: "Player " + p["name"] for p in self.players.values()}

    def groups(self, now, mine):
        """A player may report the group for the others too. Hide a shared group if it reaches another room."""
        groups, hidden = {}, set()
        for e, i in self.ids.items():
            members = now.get(e, {}).get("attributes", {}).get("group_members")
            if members is None or members == []:
                continue
            if isinstance(members, list) and len(members) > 128:
                return {}, mine
            if not isinstance(members, list):
                hidden.add(i)
                continue
            ids = [self.ids.get(m) if isinstance(m, str) else None for m in members]
            if i not in ids:
                ids.insert(0, i)
            if not set(ids) <= mine or len(set(ids)) != len(ids):
                hidden.update(ids)
            for j in ids:
                if j in groups and groups[j] != ids:
                    hidden.update(groups[j] + ids)
                groups[j] = ids
        return groups, hidden

    def view(self, mine):
        now, t = self.real.states(), self.real.clock()
        groups, hidden = self.groups(now, set(mine))
        out = []
        for i in mine:
            p = self.players[i]
            group = groups.get(i, [i])
            row = {} if hidden.intersection(group) else now.get(p["media"], {})
            state = row.get("state")
            if state not in STATES:
                state, group = None, [i]
            on = state not in ("off", "standby") if state else None
            playing = state == "playing" if state else None
            a = row["attributes"] if state else {}
            flags = a.get("supported_features")
            if type(flags) is not int or not 0 <= flags < 2**32:
                flags = 0
            can = {k for k, (bit, _) in ACTIONS.items() if flags & bit}
            if on:
                can.discard("on")
            else:
                can &= {"on"}
            volume = within(a.get("volume_level"), 1) if on else None
            current = track(a, playing, t) if state in ("playing", "paused", "buffering", "on") else None
            q = dict(id=i, name=p["name"], room=p["room"], kind=p["kind"], state=state, on=on, playing=playing,
                     volume=round(volume * 100) if volume is not None else None, now=current, group=group, leader=group[0])
            if p["kind"] in SCREENS:
                sources = a.get("source_list")
                q["tv"] = dict(on=on, title=current and current["title"], source=label(a.get("source")) if on else None,
                               sources=[s for s in sources[:48] if label(s, 80)] if isinstance(sources, list) else [])
                can -= {"join", "leave"}
                if not q["tv"]["sources"]:
                    can.discard("source")
            else:
                can.discard("source")
            for key, omit in (("play", playing), ("pause", not playing), ("leave", len(group) < 2),
                              ("seek", not current or not current["len"] or current["pos"] is None)):
                if omit:
                    can.discard(key)
            q["can"] = sorted(can)
            out.append(q)
        return out

    def do(self, act, i, mine, data):
        rows = {p["id"]: p for p in self.view(mine)}
        p, entity = rows[i], self.players[i]["media"]
        if act == "toggle":
            act = "pause" if p["playing"] else "play"
        if act == "tv" and set(data) == {"on"} and type(data["on"]) is bool:
            act, data = ("on" if data["on"] else "off"), {}
        if not p["state"]:
            raise No(409, "This player is not available")
        if act not in p["can"]:
            raise No(400, "This player cannot do that now")
        args = {}
        if act == "volume" and set(data) == {"value"} and within(data["value"], 100) is not None:
            args = dict(volume_level=data["value"] / 100)
        elif act == "seek" and set(data) == {"to"} and within(data["to"], p["now"]["len"]) is not None:
            args = dict(seek_position=data["to"])
        elif act == "source" and set(data) == {"source"} and data["source"] in p["tv"]["sources"]:
            args = dict(source=data["source"])
        elif act == "join" and set(data) == {"to"}:
            to = data["to"]
            if not isinstance(to, str) or to not in rows:
                raise No(404, "There is no such player")
            if to in p["group"] or len(p["group"]) > 1 or rows[to]["leader"] != to or "join" not in rows[to]["can"]:
                raise No(400, "These speakers cannot play together now")
            entity, args = self.players[to]["media"], dict(group_members=[entity])
        elif data or act in ("volume", "seek", "source", "join"):
            raise No(400, "That cannot be done")
        self.real.act(entity, ACTIONS[act][1], **args)

    def moods(self, mine, heating):
        """Only whole moods. The demo's light shows and playlists have no real settings."""
        rows = self.data.get("moods")
        out = []
        if not isinstance(rows, list):
            return out
        counts = Counter(m["id"] for m in rows if isinstance(m, dict) and isinstance(m.get("id"), str))
        for m in rows:
            if not isinstance(m, dict) or not label(m.get("id"), 64) or not label(m.get("name")) or counts[m["id"]] != 1:
                continue
            lights, heat = m.get("lights", []), m.get("heating", [])
            if not isinstance(lights, list) or not isinstance(heat, list) or not (lights or heat) or (heat and not heating):
                continue
            if "room" in m and (not isinstance(m["room"], str) or m["room"] not in mine):
                continue
            if not all(isinstance(l, dict) and isinstance(l.get("id"), str) and self.home.lights.get(l["id"], {}).get("room") in mine
                       and type(l.get("on")) is bool and l.keys() <= {"id", "on", "bri"} for l in lights):
                continue
            if not all(isinstance(h, dict) and isinstance(h.get("room"), str) and h["room"] in mine and self.home.rooms[h["room"]].get("heating")
                       and h.keys() == {"room", "target"} for h in heat):
                continue
            out.append(m)
        return out
