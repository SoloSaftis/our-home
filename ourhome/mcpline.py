"""For an AI program that starts its helpers itself: passes each line on to the page that runs, and the answer back.

This is a program of its own (python3 -m ourhome mcp). The page never uses it. It speaks only to this computer, or over https.
"""
import base64
import http.client
import json
import re
import sys
from urllib.parse import urlsplit

from .mcp import P
from .people import No


def line(url, key, read=sys.stdin.buffer, write=sys.stdout.buffer):
    u = urlsplit(url)
    if u.scheme not in ("http", "https") or not u.hostname or u.scheme == "http" and u.hostname not in ("127.0.0.1", "localhost"): raise No(400, "The address must be this computer, or begin with https")
    for raw in iter(read.readline, b""):
        if not raw.strip(): continue
        id = None
        try:
            m = json.loads(raw)
            id = m.get("id") if isinstance(m, dict) else None
            params = m.get("params") if isinstance(m, dict) and isinstance(m.get("params"), dict) else {}
            said = (params.get("_meta") or {}).get(P + "protocolVersion") if isinstance(params.get("_meta") or {}, dict) else None
            heads = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "Authorization": "Bearer " + key}
            wrap = lambda v: "=?base64?" + base64.b64encode(v.encode()).decode() + "?="
            if isinstance(said, str): heads.update({"MCP-Protocol-Version": said if re.fullmatch("[0-9-]{1,20}", said) else "unknown", "Mcp-Method": str(m.get("method")) if re.fullmatch("[A-Za-z/_]{1,60}", str(m.get("method"))) else "unknown"})
            if isinstance(said, str) and isinstance(params.get("name"), str): heads["Mcp-Name"] = params["name"] if re.fullmatch(r"[\w.-]{1,128}", params["name"], re.A) else wrap(params["name"])
            c = (http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection)(u.hostname, u.port, timeout=60)
            try:
                c.request("POST", u.path or "/mcp", raw.strip(), heads)
                r = c.getresponse()
                back = r.read()
            finally:
                c.close()
            if r.status == 401: raise OSError("This AI key is not known. The owner can make a new one under People")
            if r.status == 202: continue
            json.loads(back)
        except ValueError:
            back = json.dumps(dict(jsonrpc="2.0", **({"id": id} if id is not None else {}), error=dict(code=-32700, message="That cannot be read"))).encode()
        except OSError as e:
            if id is None: continue
            back = json.dumps(dict(jsonrpc="2.0", id=id, error=dict(code=-32603, message=str(e) if "AI key" in str(e) else "The page of Our Home does not answer. Is it running?"))).encode()
        write.write(back.strip().replace(b"\n", b" ") + b"\n")
        write.flush()
