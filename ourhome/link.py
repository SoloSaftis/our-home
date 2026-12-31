"""The line to Home Assistant. This is the only file that can reach a real home, and the demo never loads it.

It can read, and it can do the few things in DOES. Nothing else can be asked for, whatever the rest of the program wants.
The key is kept in one file that only you can read. It is sent to the one address you gave, and never follows a redirect to another.
"""
import base64
import hashlib
import socket
import threading
from contextlib import closing, contextmanager
import http.client
import ipaddress
import json
import os
import re
import urllib.error
import urllib.request
import zlib
from pathlib import Path
from urllib.parse import quote, urlsplit

DOES = {("light", "turn_on"), ("light", "turn_off"), ("switch", "turn_on"), ("switch", "turn_off"), ("climate", "set_temperature"), ("cover", "set_cover_position"), ("cover", "open_cover"), ("cover", "close_cover"),
        ("lock", "lock"), ("lock", "unlock"), ("alarm_control_panel", "alarm_disarm"), ("alarm_control_panel", "alarm_arm_home"), ("alarm_control_panel", "alarm_arm_away"), ("weather", "get_forecasts"),
        *(("media_player", a) for a in ("turn_on", "turn_off", "media_play", "media_pause", "media_stop", "media_next_track", "media_previous_track", "media_seek", "volume_set", "volume_mute", "shuffle_set", "select_source", "join", "unjoin")),
        ("cover", "stop_cover"), ("climate", "set_hvac_mode"), ("select", "select_option"), ("number", "set_value"), ("time", "set_value"), ("fan", "turn_on"), ("fan", "turn_off"), ("fan", "set_percentage"),
        ("lawn_mower", "start_mowing"), ("lawn_mower", "pause"), ("lawn_mower", "dock"), ("vacuum", "start"), ("vacuum", "pause"), ("vacuum", "return_to_base"),
        ("todo", "get_items"), ("todo", "add_item"), ("todo", "update_item"), ("todo", "remove_item"), ("calendar", "get_events"), ("calendar", "create_event")}
ASKS = {"get_forecasts", "get_items", "get_events"}  # these change nothing, and answer with a list
MOST = 40_000_000  # bytes in one answer


class NoContact(Exception):
    """Home Assistant did not answer, or said no. The message is in plain words and never holds the key."""


class Straight(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a): return None


def address(text):
    """An address that is safe to send the key to: https, or a place inside the home."""
    text = str(text).strip()
    if "://" not in text:
        text = "http://" + text
    try:
        q = urlsplit(text)
        name, port = q.hostname, q.port
    except ValueError:
        name = None
    if not name or q.scheme not in ("http", "https") or q.path not in ("", "/") or q.query or q.fragment or q.username or q.password:
        raise ValueError("Write the address as in the browser, for example http://homeassistant.local:8123")
    if q.scheme == "http":
        try:
            ip = ipaddress.ip_address(name)
            inside = ip.is_private or ip.is_loopback or ip.is_link_local
        except ValueError:
            inside = re.fullmatch(r"[a-z][a-z0-9_-]*", name) or name.endswith((".local", ".lan", ".home", ".internal", ".home.arpa"))
        if not inside:
            raise ValueError("That address is outside your home, so the key would travel without protection. Use one that begins with https://")
    return text.rstrip("/")


HLS = re.compile(r"/api/hls/[A-Za-z0-9_-]{1,256}/(?:segment/)?[A-Za-z0-9_-]{1,100}(?:\.[0-9]{1,10})?\.(?:m3u8|mp4|m4s|ts)")


class Link:
    AUTOS = {("automation", "turn_on"), ("automation", "turn_off"), ("automation", "trigger")}

    def automations(self, enabled):
        """These three only on a connection whose home file allows them."""
        self.autos = enabled is True

    def __init__(self, url, key):
        self.url, self._key = address(url), key
        self.DOES, self.valves, self.autos = {}, set(), False  # DOES: starts that belong to one home, each with one target and one exact payload
        self._open = urllib.request.build_opener(urllib.request.ProxyHandler({}), Straight).open

    def __repr__(self): return "Link"

    # Timed starts belong to one home only. Fix the target and the entire payload.
    def watering(self, valves, zones):
        self.DOES, self.valves = {}, valves
        for z in zones:
            if z["limit"] == "script":
                self.DOES["script", "turn_on", z["script"]] = {"variables": {"minutes": z["minutes"]}}
            else:
                self.DOES["rainmachine", "start_zone", z["valve"]] = {"zone_run_time": 60 * z["minutes"]}

    def permits(self, domain, act, entity, data):
        if not isinstance(entity, str):
            return False
        if entity in self.valves and (domain, act) == ("switch", "turn_on"):
            return False
        if (domain, act) in DOES or self.autos and (domain, act) in self.AUTOS:
            return entity.startswith(domain + ".")
        return self.DOES.get((domain, act, entity)) == data

    def _ask(self, path, body=None, wait=10):
        r = urllib.request.Request(self.url + path, None if body is None else json.dumps(body).encode(), {"Authorization": "Bearer " + self._key, "Content-Type": "application/json"})
        try:
            with self._open(r, timeout=wait) as a:
                raw = a.read(MOST + 1)
        except urllib.error.HTTPError as e:
            with e:
                if e.code == 401:
                    raise NoContact("Home Assistant did not accept the key, or its user may not do this") from None
                if 300 <= e.code < 400:
                    raise NoContact("That address sends us on to another one. Use the address it ends at") from None
                raise NoContact(f"Home Assistant said no (answer {e.code})") from None
        except (OSError, ValueError, http.client.HTTPException):  # also an answer that was cut off
            raise NoContact("Home Assistant did not answer") from None
        if len(raw) > MOST:
            raise NoContact("The answer was too long")
        return raw

    def _read(self, path, body=None, wait=10):
        try:
            return json.loads(self._ask(path, body, wait))
        except ValueError:
            raise NoContact("The answer was not from Home Assistant") from None

    # ---- looking
    def states(self):
        rows = self._read("/api/states")
        if not isinstance(rows, list):
            raise NoContact("The answer was not from Home Assistant")
        return {r["entity_id"]: r for r in rows if isinstance(r, dict) and isinstance(r.get("entity_id"), str)}

    def config(self):
        c = self._read("/api/config")
        if not isinstance(c, dict) or "version" not in c:
            raise NoContact("The answer was not from Home Assistant")
        return c

    def history(self, start, entities):
        path = f"/api/history/period/{quote(start)}?filter_entity_id={quote(','.join(entities))}&minimal_response&no_attributes&significant_changes_only=0"
        rows = self._read(path, wait=60)
        return [r for r in rows if r] if isinstance(rows, list) else []

    def picture(self, entity):
        """One still picture of a camera. Only real pictures, at most 5 MB. Gives the kind and the bytes."""
        if not re.fullmatch(r"camera\.[a-z0-9_]+", entity):
            raise PermissionError("not a camera")
        raw = self._ask("/api/camera_proxy/" + entity, wait=10)
        kind = "image/jpeg" if raw[:3] == b"\xff\xd8\xff" else "image/png" if raw[:8] == b"\x89PNG\r\n\x1a\n" else "image/webp" if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP" else None
        if kind is None or len(raw) > 5_000_000:
            raise NoContact("The camera gave no picture")
        return kind, raw

    @contextmanager
    def _video(self, path, headers):
        # One direct connection. Keep a deadline even if bytes keep trickling in.
        u = urlsplit(self.url)
        client = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
        try:
            with closing(client(u.hostname, u.port, timeout=8)) as line:
                line.connect()
                peer = line.sock

                def stop():
                    try:
                        peer.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass

                timer = threading.Timer(10, stop)
                timer.daemon = True
                timer.start()
                try:
                    line.request("GET", path, headers=headers)
                    with line.getresponse() as reply:
                        yield line, reply
                finally:
                    timer.cancel()
        except (OSError, ValueError, http.client.HTTPException, RecursionError, OverflowError):
            raise NoContact("No video") from None

    def stream(self, entity):
        """One Home Assistant command over a short WebSocket connection."""
        if not re.fullmatch(r"camera\.[a-z0-9_]+", entity):
            raise PermissionError("not a camera")
        nonce = base64.b64encode(os.urandom(16)).decode()
        accept = base64.b64encode(hashlib.sha1((nonce + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
        with self._video("/api/websocket", {"Connection": "Upgrade", "Upgrade": "websocket",
                          "Sec-WebSocket-Key": nonce, "Sec-WebSocket-Version": "13"}) as (line, reply):
            if (reply.status != 101 or reply.getheader("Sec-WebSocket-Accept") != accept
                    or reply.getheader("Upgrade", "").lower() != "websocket"
                    or "upgrade" not in reply.getheader("Connection", "").lower().split(", ")
                    or line.sock is None):
                raise NoContact("No video")

            def send(data, opcode=1):
                if len(data) > 16384:
                    raise NoContact("No video")
                mask = os.urandom(4)
                size = bytes([128 + len(data)]) if len(data) < 126 else b"\xfe" + len(data).to_bytes(2, "big")
                line.sock.sendall(bytes([128 + opcode]) + size + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

            def read(n):
                data = reply.fp.read(n)
                if len(data) != n:
                    raise NoContact("No video")
                return data

            def receive(kind):
                for _ in range(5):
                    op, n = read(2)
                    if op == 137 and n < 126:
                        send(read(n), 10)
                        continue
                    if op != 129 or n > 126:
                        break
                    if n == 126:
                        n = int.from_bytes(read(2), "big")
                    if n > 16384:
                        break
                    msg = json.loads(read(n).decode())
                    if isinstance(msg, dict) and msg.get("type") == kind:
                        return msg
                    break
                raise NoContact("No video")

            receive("auth_required")
            send(json.dumps(dict(type="auth", access_token=self._key)).encode())
            receive("auth_ok")
            send(json.dumps(dict(id=1, type="camera/stream", entity_id=entity, format="hls")).encode())
            msg = receive("result")
            result = msg.get("result")
            if msg.get("id") == 1 and msg.get("success") is True and isinstance(result, dict):
                path = result.get("url")
                if isinstance(path, str) and HLS.fullmatch(path) and path.endswith(".m3u8"):
                    return path
            raise NoContact("No video")

    def piece(self, path):
        if not HLS.fullmatch(path):
            raise NoContact("No video")
        limit = 65536 if path.endswith(".m3u8") else 12_000_000
        with self._video(path, {}) as (_, reply):
            if reply.status == 200:
                size = reply.length
                raw = reply.read(limit + 1)
                if raw and len(raw) <= limit and size in (None, len(raw)):
                    how = reply.getheader("Content-Encoding", "identity").lower()
                    if how == "gzip":  # Home Assistant always packs its lists
                        unpack = zlib.decompressobj(31)
                        try:
                            raw = unpack.decompress(raw, limit + 1)
                        except zlib.error:
                            raise NoContact("No video") from None
                        if len(raw) > limit or not unpack.eof:
                            raise NoContact("No video")
                    elif how != "identity":
                        raise NoContact("No video")
                    return raw
        raise NoContact("No video")

    def frames(self, entity):
        """A short run of JPEGs. Discard the camera's own headers."""
        if not re.fullmatch(r"camera\.[a-z0-9_]+", entity):
            raise PermissionError("not a camera")
        with self._video("/api/camera_proxy_stream/" + entity, {"Authorization": "Bearer " + self._key}) as (_, reply):
            if reply.status != 200 or reply.headers.get_content_type() != "multipart/x-mixed-replace":
                raise NoContact("No video")
            buf = bytearray()
            while True:
                part = reply.read1(65536)
                if not part:
                    return
                buf.extend(part)
                while True:
                    start = buf.find(b"\xff\xd8\xff")
                    end = buf.find(b"\xff\xd9", start + 3)
                    if start > 8192 or start < 0 and len(buf) > 8192 or len(buf) > 5_100_000:
                        raise NoContact("No video")
                    if start < 0 or end < 0:
                        break
                    yield bytes(buf[start:end + 2])
                    del buf[:end + 2]

    def areas(self):
        """The floors, areas and what is in them. Home Assistant answers this only to an administrator."""
        return self._read("/api/template", {"template": AREAS}, 30)

    # ---- doing
    def do(self, domain, act, entity, **data):
        """One thing, with one named device. Gives back what Home Assistant says has changed."""
        if not self.permits(domain, act, entity, data):
            raise PermissionError(f"{domain}.{act} is not something this program does")
        answer = self._read(f"/api/services/{domain}/{act}" + ("?return_response" if act in ASKS else ""), {"entity_id": entity, **data}, 15)
        if act in ASKS:
            response = answer.get("service_response") if isinstance(answer, dict) else None
            mine = response.get(entity) if isinstance(response, dict) else None
            rows = mine.get({"get_forecasts": "forecast", "get_items": "items", "get_events": "events"}[act]) if isinstance(mine, dict) else None
            if act in ("get_items", "get_events") and not isinstance(rows, list):
                raise NoContact("The list could not be read")
            return rows if isinstance(rows, list) else []
        if not isinstance(answer, list):
            raise NoContact("The answer was not from Home Assistant")
        return {r["entity_id"]: r for r in answer if isinstance(r, dict) and isinstance(r.get("entity_id"), str)}


AREAS = """{%- set out = namespace(rows=[], floors=[]) -%}
{%- for f in floors() -%}{%- set out.floors = out.floors + [{"id": f, "name": floor_name(f), "areas": floor_areas(f) | list}] -%}{%- endfor -%}
{%- for a in areas() -%}{%- set things = namespace(rows=[]) -%}
{%- for e in area_entities(a) if not is_hidden_entity(e) and states[e] -%}{%- set things.rows = things.rows + [e] -%}{%- endfor -%}
{%- set out.rows = out.rows + [{"id": a, "name": area_name(a), "things": things.rows}] -%}{%- endfor -%}
{{ {"floors": out.floors, "areas": out.rows} | to_json }}"""


# ---- the key on this computer
def keep(folder, url, key):
    folder = Path(folder)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    new = folder / "connection.new"
    new.unlink(missing_ok=True)
    with os.fdopen(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        json.dump({"address": url, "key": key}, f)
    os.replace(new, folder / "connection.json")


def kept(folder):
    file = Path(folder) / "connection.json"
    if not file.exists():
        raise NoContact("There is no connection yet. Run: python3 -m ourhome connect")
    if os.name == "posix" and file.stat().st_mode & 0o077:
        raise NoContact(f"Others on this computer can read {file}. Run: chmod 600 {file}")
    q = json.loads(file.read_text())
    return Link(q["address"], q["key"])
