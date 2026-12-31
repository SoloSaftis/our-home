"""An invented camera on the same local server as the invented home."""
import base64
import gzip
import hashlib
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from unittest.mock import patch

from test_real import Base, KEY
from test_real_watch import devices
from ourhome.link import NoContact
from ourhome.real_live import playlist
from ourhome.server import handler

ROOT = "/api/hls/private_token/"
MASTER = b'#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=900000,CODECS="avc1.640028,mp4a.40.2"\nplaylist.m3u8\n'
MEDIA = b'''#EXTM3U
#EXT-X-VERSION:7
#EXT-X-MAP:URI="init.mp4"
#EXT-X-TARGETDURATION:3
#EXT-X-MEDIA-SEQUENCE:4
#EXT-X-PART:DURATION=0.5,URI="./segment/5.1.m4s"
#EXTINF:3.0,camera.one
./segment/4.m4s
'''
JPEG = b"\xff\xd8\xffone\xff\xd9"


def command(page):
    def send(**msg):
        raw = json.dumps(msg).encode()
        page.wfile.write(bytes([129, len(raw)]) + raw)

    def read():
        op, size = page.rfile.read(2)
        if op != 129 or size < 128:
            raise ValueError()
        n = size - 128 if size != 254 else int.from_bytes(page.rfile.read(2), "big")
        mask = page.rfile.read(4)
        return json.loads(bytes(b ^ mask[i % 4] for i, b in enumerate(page.rfile.read(n))))

    page.send_response(101)
    page.send_header("Connection", "Upgrade")
    page.send_header("Upgrade", "websocket")
    nonce = page.headers["Sec-WebSocket-Key"]
    digest = hashlib.sha1((nonce + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()
    page.send_header("Sec-WebSocket-Accept", base64.b64encode(digest).decode())
    page.end_headers()
    send(type="auth_required")
    if read() != dict(type="auth", access_token=KEY):
        return
    send(type="auth_ok")
    msg = read()
    send(id=1, type="result", success=True, result=dict(url=ROOT + "master_playlist.m3u8"))
    return msg


class Video(Base):
    def setUp(self):
        super().setUp()
        self.f.s.update({"camera.one": ("idle", {}), "camera.path": ("streaming", {}),
                         "switch.hidden": ("off", {}), "alarm_control_panel.home": ("armed_away", {})})
        self.make(devices)
        self.home.allow.clear()
        self.people.access(self.guest, ["lounge"], ["cameras", "bell"])
        self.g, self.o = self.people.open(self.guest), self.people.open(self.owner)
        self.paths, self.commands, self.redirect = [], [], False
        self.pack = True
        self.files = {"master_playlist.m3u8": MASTER, "playlist.m3u8": MEDIA,
                      "init.mp4": b"0000ftypinit", "segment/4.m4s": b"0000moofdata"}
        parent = self.f.server.RequestHandlerClass

        class Film(parent):
            protocol_version = "HTTP/1.1"

            def do_GET(page):
                page.close_connection = True
                self.paths.append(page.path)
                if page.path == "/api/websocket":
                    if self.redirect:
                        return page.answer({}, 302)
                    self.commands.append(command(page))
                    return
                if page.path.startswith(ROOT):
                    data = self.files[page.path[len(ROOT):]]
                    kind = "application/octet-stream"
                elif page.path == "/api/camera_proxy_stream/camera.path" and page.headers["Authorization"] == "Bearer " + KEY:
                    data = (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + JPEG + b"\r\n") * 2
                    kind = "multipart/x-mixed-replace; boundary=frame"
                else:
                    return super().do_GET()
                page.send_response(200)
                page.send_header("Content-Type", kind)
                if page.path.endswith(".m3u8") and self.pack:  # as Home Assistant does, always
                    data = gzip.compress(data)
                    page.send_header("Content-Encoding", "gzip")
                page.send_header("Content-Length", str(len(data)))
                page.end_headers()
                page.wfile.write(data)

        self.f.server.RequestHandlerClass = Film
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler(self.app, {"local"}))
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.port = server.server_port

    def get(self, path, status=200, token=None):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request("GET", "/api/video/" + path, headers={"Host": "local", "Cookie": "ourhome=" + (token or self.g)})
            reply = conn.getresponse()
            raw = reply.read()
            self.assertEqual(reply.status, status, raw)
            self.assertEqual(reply.getheader("Cache-Control"), "no-store")
            for private in (KEY, "private_token", "127.0.0.1", "camera.one", "segment/"):
                self.assertNotIn(private.encode(), raw)
            return raw
        finally:
            conn.close()

    def start(self):
        data = json.loads(self.get("open/inside"))
        self.assertTrue(data["hls"])
        return data["key"] + "/"

    def segment(self):
        view = self.start()
        child = self.get(view + "index.m3u8").decode().splitlines()[-1]
        media = self.get(view + child).decode()
        self.assertEqual(self.get(view + media.split('"')[1]), self.files["init.mp4"])
        return view + media.splitlines()[-1]

    def test_stream(self):
        piece = self.segment()
        self.assertEqual(self.commands, [dict(type="camera/stream", id=1, entity_id="camera.one", format="hls")])
        self.assertEqual(self.get(piece), self.files["segment/4.m4s"])
        self.get(piece, 404, self.o)
        view = piece.split("/")[0] + "/"
        before = list(self.paths)
        for bad in ("segment/4.m4s", "../api/states", "%2e%2e/foo", "init.mp4", "start", "index.m3u8?url=x"):
            self.get(view + bad, 404)
        self.assertEqual(self.paths, before)
        self.get(view + "close")
        self.get(piece, 404)
        self.assertFalse(self.f.done())

    def test_guest_and_bell(self):
        self.people.access(self.guest, ["hall"], ["cameras", "bell"])
        self.get("open/inside", 404)
        self.people.access(self.guest, ["lounge"], ["cameras"])
        self.get("open/path", 404)
        self.redirect = True
        self.people.access(self.guest, ["lounge"], ["cameras", "bell"])
        data = json.loads(self.get("open/path"))
        self.assertFalse(data["hls"])
        path = data["key"] + "/frame"
        self.assertEqual(self.get(path), JPEG)
        self.assertEqual(self.get(path), JPEG)
        self.people.access(self.guest, ["lounge"], ["cameras"])
        self.get(path, 404)
        self.assertFalse(self.commands)

    def test_during_piece(self):
        piece = self.segment()
        waiting, resume = threading.Event(), threading.Event()

        def slow(path):
            waiting.set()
            resume.wait(3)
            return self.files["segment/4.m4s"]

        with patch.object(self.house.link, "piece", slow), ThreadPoolExecutor() as pool:
            future = pool.submit(self.get, piece, 404)
            self.assertTrue(waiting.wait(2))
            try:
                with self.app.mu, self.house.lock:
                    self.people.access(self.guest, ["lounge"], [])
                self.assertFalse(future.done())
            finally:
                resume.set()
            future.result()

    def test_privacy_and_contact(self):
        for entity, state in (("switch.hidden", "on"), ("alarm_control_panel.home", "disarmed"), ("camera.one", None)):
            piece = self.segment()
            saved = self.f.s[entity]
            self.f.s[entity] = state, {}
            self.house.poll()
            self.get(piece, 403)
            self.f.s[entity] = saved
            self.house.poll()
        piece = self.segment()
        self.f.says = 500
        self.house.poll()
        self.get(piece, 403)

    def test_limit_and_expiry(self):
        with patch("ourhome.real_live.LIMIT", 1), patch("ourhome.real_live.IDLE", .2):
            view = self.start()
            self.get("open/inside", 429)
            time.sleep(.35)
            self.get(view + "index.m3u8", 404)
            self.assertNotEqual(view, self.start())

    def test_odd_lists(self):
        for name in ("../other", "//outside/foo", "https://outside/1", "a%2fb", "a?x", "a\\b", "/api/states", ROOT + "../x", "x" * 5000):
            with self.assertRaises(NoContact):
                playlist(MEDIA.replace(b"./segment/4", name.encode()), ROOT + "playlist.m3u8", {})
        view = self.start()
        for raw in (b"bad", b"\xff", b"#EXTM3U\n#EXT-X-MAP:URI=\"../x.mp4\"", b"x" * 65537):
            self.files["master_playlist.m3u8"] = raw
            self.get(view + "index.m3u8", 502)

    def test_rolling_list(self):
        self.files["master_playlist.m3u8"] = MASTER.replace(b"avc1.640028", b"hvc1.1.6.L93.B0")
        view = self.start()
        master = self.get(view + "index.m3u8")
        self.assertIn(b"hvc1.1.6.L93.B0", master)
        path = view + master.decode().splitlines()[-1]
        old = self.get(path)
        self.assertEqual(self.get(path), old)
        self.files["playlist.m3u8"] = MEDIA.replace(b"4.m4s", b"5.m4s")
        self.assertNotEqual(self.get(path), old)
        self.get(view + old.decode().splitlines()[-1], 404)

    def test_no_video_or_session(self):
        self.redirect = True
        data = json.loads(self.get("open/inside"))
        self.assertFalse(data["hls"])
        view = data["key"] + "/"
        self.get(view + "frame", 502)
        self.people.sign_out(self.g)
        self.get(view + "frame", 401)
