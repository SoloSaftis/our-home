"""The demo on a web page asks the same program without a server. Here without a browser."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASK = """
import json, sys
sys.path[:0] = ["tools/online", "."]
import online
ask = lambda path, body=None: online.answer("POST" if body else "GET", path, json.dumps(body) if body else "", "application/json" if body else "", "1" if body else "")
out = [ask("/api/state")[0]]
start = json.loads(ask("/api/start")[1])
for seat, p in enumerate(start["demo"]):
    out.append(ask("/api/sign-in", {"demo": p["id"]})[0])
    out.append([ask(a)[0] for a in ("/api/state", "/api/curves")])
    state = json.loads(ask("/api/state")[1])
    assert state["me"]["seat"] == seat
    lamp = next(iter(state["lights"]))
    out.append(ask("/api/do", {"do": "light", "id": lamp, "on": True})[0])
online.look()
print(json.dumps([len(start["demo"]), out]))
"""


class Online(unittest.TestCase):
    def test_everybody_can_come_in(self):
        r = subprocess.run([sys.executable, "-c", ASK], cwd=ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        n, out = json.loads(r.stdout)
        self.assertGreaterEqual(n, 5)
        self.assertEqual(out, [401] + [200, [200, 200], 200] * n)
