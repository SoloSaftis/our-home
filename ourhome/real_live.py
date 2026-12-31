"""Short-lived camera views. Only the server knows the stream address."""
import re
import secrets
import threading
import time

from .link import HLS, NoContact
from .people import No

LIST = "application/vnd.apple.mpegurl"
LIMIT = 6
IDLE = 30


def key():
    return secrets.token_hex(16)


def playlist(raw, path, names):
    # Rebuild just the tags we play. Drop comments, titles, dates and partial segments.
    lines = raw.decode("utf-8-sig").splitlines()
    if not lines or lines[0] != "#EXTM3U" or len(lines) > 512:
        raise NoContact()
    root = path.rsplit("/", 1)[0] + "/"
    out, used = ["#EXTM3U"], {}

    def local(name):
        if name.startswith("./"):
            name = name[2:]
        full = name if name.startswith(root) else root + name
        if not HLS.fullmatch(full) or full == path:
            raise NoContact()
        if full not in used:
            used[full] = names.get(full) or key() + "." + full.rsplit(".", 1)[1]
        return used[full]

    for line in lines[1:]:
        if len(line) > 1024 or line.startswith(("#EXT-X-KEY", "#EXT-X-SESSION-KEY", "#EXT-X-BYTERANGE", "#EXT-X-ENDLIST")):
            raise NoContact()
        if line.startswith("#EXT-X-STREAM-INF:"):
            bw = re.search(r"[:,]BANDWIDTH=(\d{1,10})(?:,|$)", line, re.ASCII)
            codecs = re.search(r'[:,]CODECS="([^"]{1,100})"', line)
            if not bw:
                raise NoContact()
            tag = "#EXT-X-STREAM-INF:BANDWIDTH=" + bw[1]
            if codecs:
                if not re.fullmatch(r"(?:(?:avc[13]|hev1|hvc1|mp4a)\.[0-9A-Fa-fHL.]{1,32},?){1,2}", codecs[1]):
                    raise NoContact()
                tag += ',CODECS="' + codecs[1] + '"'
            out.append(tag)
        elif line.startswith("#EXT-X-MAP:"):
            m = re.fullmatch(r'#EXT-X-MAP:URI="([^"]+\.mp4)"', line)
            if not m:
                raise NoContact()
            out.append('#EXT-X-MAP:URI="' + local(m[1]) + '"')
        elif re.fullmatch(r"#EXT-X-(?:VERSION|TARGETDURATION|MEDIA-SEQUENCE|DISCONTINUITY-SEQUENCE):[0-9]{1,15}", line):
            out.append(line)
        elif line in ("#EXT-X-DISCONTINUITY", "#EXT-X-INDEPENDENT-SEGMENTS"):
            out.append(line)
        elif line.startswith("#EXTINF:"):
            duration = line.split(",", 1)[0]
            if not re.fullmatch(r"#EXTINF:[0-9]{1,3}(?:\.[0-9]{1,9})?", duration):
                raise NoContact()
            out.append(duration + ",")
        elif line and not line.startswith("#"):
            out.append(local(line))
    if not used or len(used) > 128:
        raise NoContact()
    return ("\n".join(out) + "\n").encode(), used


class View:
    def __init__(self, who, i):
        self.who, self.i, self.version = who, i, None
        self.until = time.monotonic() + IDLE
        self.names, self.lists = {}, {}
        self.busy, self.frames = threading.Lock(), None
        self.started = self.last = 0

    def read(self, link, entity, name):
        if name == "start":
            try:
                self.names["index.m3u8"] = link.stream(entity)
            except NoContact:
                pass
            return "application/json", {"hls": bool(self.names)}
        if name == "frame":
            self.names.clear()
            now = time.monotonic()
            if self.frames and (now - self.started > 7 or now - self.last > 2):
                self.frames.close()
                self.frames = None
            for _ in range(2):
                if self.frames is None:
                    self.frames = link.frames(entity)
                    self.started = now
                try:
                    frame = next(self.frames)
                    self.last = time.monotonic()
                    return "image/jpeg", frame
                except StopIteration:
                    self.frames = None
            raise NoContact()
        path = self.names.get(name)
        if not path:
            raise No(404, "No such picture")
        raw = link.piece(path)
        if name.endswith(".m3u8"):
            old = self.lists.get(name, {})
            raw, used = playlist(raw, path, old)
            if name != "index.m3u8" and any(p.endswith(".m3u8") for p in used):
                raise NoContact()
            for n in old.values():
                self.names.pop(n, None)
                if n not in used.values():
                    for child in self.lists.pop(n, {}).values():
                        self.names.pop(child, None)
            self.lists[name] = used
            self.names.update({v: k for k, v in used.items()})
            if len(self.names) > 256 or len(self.lists) > 8:
                raise NoContact()
            return LIST, raw
        if name.endswith(".ts") and raw.startswith(b"G") and len(raw) % 188 == 0:
            return "video/mp2t", raw
        if name.endswith((".m4s", ".mp4")) and raw[4:8] in (b"ftyp", b"styp", b"moof", b"sidx"):
            return "video/mp4", raw
        raise NoContact()


class Live:
    def __init__(self, watch):
        self.watch, self.views, self.mu = watch, {}, threading.Lock()

    def check(self, view, allowed):
        w = self.watch
        c = w.eyes.get(view.i)
        if not c or not allowed(c, view.i in w.bells):
            raise No(404, "There is no such camera")
        e = c["camera"]
        with w.real.lock:
            if w.works(e, w.rows()) != "on" or view.version not in (None, w.version[e]):
                raise No(403, "No picture is available")
            view.version = w.version[e]
        return e

    def expire(self, token):
        with self.mu:
            view = self.views.get(token)
            if not view:
                return
            left = view.until - time.monotonic()
            if left <= 0:
                del self.views[token]
                return
            timer = threading.Timer(left, self.expire, (token,))
            timer.daemon = True
            timer.start()

    def get(self, path, who, allowed):
        token, sep, name = path.partition("/")
        opening = token == "open" and sep
        if opening:
            view = View(who, name)
            self.check(view, allowed)
            token, name = key(), "start"
            with self.mu:
                if len(self.views) >= LIMIT:
                    raise No(429, "Too many people watching")
                self.views[token] = view
            self.expire(token)
        else:
            with self.mu:
                view = self.views.get(token)
                if not view or view.who != who or view.until <= time.monotonic() or name == "start":
                    raise No(404, "No such picture")
                if name == "close":
                    del self.views[token]
                    return "application/json", {}
        if not view.busy.acquire(timeout=2):
            raise No(429, "Camera busy")
        try:
            if not opening and name != "frame" and name not in view.names:
                raise No(404, "No such picture")
            return self.serve(view, allowed, token, name)
        finally:
            view.busy.release()

    def serve(self, view, allowed, token, name):
        try:
            entity = self.check(view, allowed)
            with self.mu:
                if self.views.get(token) is not view:
                    raise No(404, "No such picture")
                view.until = time.monotonic() + IDLE
            kind, data = view.read(self.watch.real.link, entity, name)
            self.check(view, allowed)
            with self.mu:
                if self.views.get(token) is not view:
                    raise No(404, "No such picture")
            if name == "start":
                data["key"] = token
            return kind, data
        except No:
            with self.mu:
                self.views.pop(token, None)
            raise
        except (NoContact, UnicodeError):
            raise No(502, "No video") from None
