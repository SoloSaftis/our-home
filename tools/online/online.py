"""The demo without a server: one question in, one answer out, through the same rules as in the download. Everything lives in this browser page only."""
import hashlib
import io
import tempfile
from email.message import Message

if not hasattr(hashlib, "scrypt"):  # not in every browser Python. Here a password guards nothing: the house is invented and is forgotten with the page
    hashlib.scrypt = lambda password, *, salt, n, r, p, dklen: hashlib.pbkdf2_hmac("sha256", password, salt, 1000, dklen) if hasattr(hashlib, "pbkdf2_hmac") else hashlib.sha256(salt + password).digest()[:dklen]

from ourhome.house import make  # noqa: E402
from ourhome.server import handler  # noqa: E402

app, shown = make("home.json", tempfile.mkdtemp())
Page = handler(app, {"demo"}, shown)
token = ""


class Here(Page):
    def __init__(self, method, path, body, kind, mark):
        self.path, self.rfile, self.close_connection, self.out = path, io.BytesIO(body), False, (500, "{}")
        self.headers = Message()
        for k, v in {"Host": "demo", "Content-Length": str(len(body)), "Content-Type": kind, "X-Our-Home": mark}.items():
            self.headers[k] = v
        self.do_POST() if method == "POST" else self.do_GET()

    def token(self): return token

    def send(self, code, data, kind="", cookie=None, sign=None):
        global token
        if cookie is not None:
            token = cookie
        self.out = code, data.decode() if isinstance(data, bytes) else __import__("json").dumps(data)


def answer(method, path, body, kind, mark): return list(Here(method, path, body.encode(), kind, mark).out)
def look(): app.look()
