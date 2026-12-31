"""Who may come in, and what each person may see. Passwords and keys are never kept, only a one-way check of them (scrypt)."""
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from pathlib import Path

from .home import RIGHTS

STAY = 30 * 86400


class No(Exception):
    def __init__(self, code, text):
        super().__init__(text)
        self.code, self.text = code, text


def scramble(secret, salt):
    return hashlib.scrypt(secret.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1, dklen=32).hex()


class People:
    def __init__(self, path, home, clock=time.time):
        self.path, self.home, self.clock, self.mu = Path(path), home, clock, threading.RLock()
        self.sessions, self.wrong = {}, {}
        self.all, self.stamp = {}, None
        self.load()

    def load(self):
        try:
            self.stamp = self.path.stat().st_mtime_ns
            rows = json.loads(self.path.read_text(encoding="utf8"))
        except FileNotFoundError:
            self.stamp = None
            return
        except ValueError:
            rows = None
        good = lambda p: (isinstance(p, dict) and isinstance(p.get("name"), str) and type(p.get("owner")) is bool and all(isinstance(p.get(k), list) for k in ("rooms", "rights"))
                          and isinstance(p.get("user", ""), str) and all(isinstance(p.get(k, {}), dict) for k in ("password", "key", "ai")))
        if not isinstance(rows, dict) or not all(map(good, rows.values())):
            raise No(500, f"{self.path} cannot be read. Put back a copy of it, or move it away and run: python3 -m ourhome owner")
        self.all = rows

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.stamp is not None and self.path.exists() and self.path.stat().st_mtime_ns != self.stamp:
            self.load()  # such as a new password for the owner, made while the page runs. It must not be undone
            self.sessions.clear()
            raise No(409, "The list of people was changed by another program, and is read again. Sign in and try once more")
        new = self.path.with_suffix(".new")
        with os.fdopen(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            json.dump(self.all, f, indent=1)
        os.replace(new, self.path)
        self.stamp = self.path.stat().st_mtime_ns

    # ---- coming in
    def slow_down(self, name):
        until = self.wrong.get(name, (0, 0))[1]
        if self.clock() < until:
            raise No(429, f"Too many tries. Wait {int(until - self.clock()) + 1} seconds")

    def missed(self, name):
        if len(self.wrong) > 1000:  # made-up names are forgotten, never those that exist
            real = {"user " + p["user"][:40] for p in self.all.values() if "user" in p} | {"key " + i for i in self.all}
            self.wrong = {k: v for k, v in self.wrong.items() if k in real}
        n = self.wrong.get(name, (0, 0))[0] + 1
        self.wrong[name] = (n, self.clock() + min(60, 2 ** (n - 4)) if n >= 5 else 0)

    def sign_in(self, user=None, password=None, key=None):
        with self.mu:
            if key is not None:
                who, _, secret = str(key).strip().partition("-")
                name, kind = "key " + who[:20], "key"
            else:
                user, secret = str(user or "").strip().lower(), str(password or "")
                name, kind = "user " + user[:40], "password"
                who = next((i for i, p in self.all.items() if p.get("user") == user), None)
            p = self.all.get(who)
            self.slow_down(name)
            ok = p and p.get(kind)
            # The same work is done for a name that does not exist, so that the time tells nothing.
            check = scramble(secret[:200], p[kind]["salt"] if ok else "00" * 16)
            if not ok or not hmac.compare_digest(check, p[kind]["hash"]):
                self.missed(name)
                raise No(401, "That did not match")
            self.wrong.pop(name, None)
            return self.open(who)

    def open(self, who):
        token = secrets.token_urlsafe(32)
        self.sessions[hashlib.sha256(token.encode()).hexdigest()] = (who, self.clock() + STAY)
        return token

    def who(self, token):
        k = hashlib.sha256((token or "").encode()).hexdigest()
        who, until = self.sessions.get(k, (None, 0))
        if who not in self.all or self.clock() > until:
            self.sessions.pop(k, None)
            return None
        return who

    def sign_out(self, token):
        self.sessions.pop(hashlib.sha256((token or "").encode()).hexdigest(), None)

    def sign_out_all(self, who):
        self.sessions = {k: v for k, v in self.sessions.items() if v[0] != who}

    # ---- what the owner does
    @staticmethod
    def secret(value):
        salt = secrets.token_hex(16)
        return {"salt": salt, "hash": scramble(value, salt)}

    def person(self, who):
        if who not in self.all:
            raise No(404, "That person is not here")
        return self.all[who]

    def add(self, name, owner=False):
        name = str(name).strip()
        if not 1 <= len(name) <= 40:
            raise No(400, "Write a name, up to 40 letters")
        with self.mu:
            who = secrets.token_hex(4)
            self.all[who] = {"name": name, "owner": bool(owner), "rooms": [], "rights": []}
            self.save()
            return who

    def password(self, who, user, password):
        user = str(user).strip().lower()
        if not re.fullmatch(r"[\w.-]{3,30}", user):
            raise No(400, "The username needs 3 to 30 letters or numbers")
        if not 10 <= len(str(password)) <= 200:
            raise No(400, "The password needs at least 10 characters")
        with self.mu:
            p = self.person(who)
            if any(q.get("user") == user for i, q in self.all.items() if i != who):
                raise No(400, "Somebody else has that username")
            p["user"], p["password"] = user, self.secret(str(password))
            self.sign_out_all(who)
            self.save()

    def new_key(self, who):
        """Shown this one time. Every phone is signed out, and a username and password are removed: for a lost phone."""
        with self.mu:
            p = self.person(who)
            if p["owner"]:
                raise No(400, "The owner signs in with a password")
            secret = "-".join(secrets.token_hex(2) for _ in range(6))
            p["key"] = self.secret(secret)
            p.pop("user", None), p.pop("password", None), p.pop("ai", None)
            self.sign_out_all(who)
            self.save()
            return f"{who}-{secret}"

    def ai_key(self, who, change=False, doors=False, pictures=False):
        """For an AI that acts for this person. Shown this one time, and the one before stops. Kept only as a one-way check: it is too long to guess."""
        level = dict(change=change, doors=doors, pictures=pictures)
        if not all(type(v) is bool for v in level.values()) or doors and not change:
            raise No(400, "Choose what the AI may do. Doors and alarm need changes too")
        with self.mu:
            p, secret = self.person(who), secrets.token_urlsafe(32)
            p["ai"] = dict(level, hash=hashlib.sha256(secret.encode()).hexdigest())
            self.save()
            return f"ai-{who}-{secret}"

    def ai_off(self, who):
        with self.mu:
            self.person(who).pop("ai", None)
            self.save()

    def ai(self, key):
        """Who this AI acts for, and what it may do."""
        m = re.fullmatch(r"ai-([0-9a-f]{8})-([A-Za-z0-9_-]{43})", key or "")
        a = self.all.get(m[1], {}).get("ai") if m else None
        if not a or not hmac.compare_digest(hashlib.sha256(m[2].encode()).hexdigest(), str(a.get("hash"))):
            return None
        return m[1], {k: a.get(k) is True for k in ("change", "doors", "pictures")}

    def access(self, who, rooms, rights):
        if not isinstance(rooms, list) or not isinstance(rights, list) or not all(r in self.home.rooms for r in rooms) or not all(r in RIGHTS for r in rights):
            raise No(400, "That is not a room or a right in this home")
        with self.mu:
            p = self.person(who)
            if p["owner"]:
                raise No(400, "The owner has everything")
            p["rooms"], p["rights"] = [r for r in self.home.rooms if r in rooms], [r for r in RIGHTS if r in rights]
            self.save()

    def remove(self, who):
        with self.mu:
            if self.person(who)["owner"]:
                raise No(400, "The owner cannot be removed")
            del self.all[who]
            self.sign_out_all(who)
            self.save()

    def rooms(self, who):
        p = self.person(who)
        return list(self.home.rooms) if p["owner"] else [r for r in p["rooms"] if r in self.home.rooms]

    def may(self, who, right):
        p = self.person(who)
        return p["owner"] or right in p["rights"]
