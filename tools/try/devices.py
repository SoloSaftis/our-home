"""Prints the invented devices of a home file, with the readings the demo gives them now, for the made-up Home Assistant."""
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
from ourhome.house import make  # noqa: E402

app, _ = make(sys.argv[1] if len(sys.argv) > 1 else ROOT / "home.json", tempfile.mkdtemp(prefix="our-home-try-"))
h, out = app.home, app.house.states()
for l in h.lights.values():
    out[l["entity"]]["attributes"].update(friendly_name=l["name"], dim=bool(l.get("dim")))
for r in h.rooms.values():
    if "temperature" in r:
        out[r["temperature"]]["attributes"].setdefault("unit_of_measurement", "°C")
    if r.get("heating") and "temperature" in r:
        out[r["heating"]["entity"]]["attributes"]["current_temperature"] = float(out[r["temperature"]]["state"])
for b in h.data.get("blinds", []):
    out[b["blind"]] = {"state": "open", "attributes": {"current_position": 100, "friendly_name": b["name"]}}
for s in h.data.get("safety", []):
    out[s["sensor"]] = {"state": "off", "attributes": {"friendly_name": s["name"], "device_class": "moisture" if s["kind"] == "water" else "smoke"}}
FIRST = {"climate.demo_pool": ("heat", {"temperature": 27, "current_temperature": 26}), "sensor.demo_pool_water": ("26.4", {"unit_of_measurement": "°C"}), "vacuum.demo_vacuum": ("docked", {}), "lawn_mower.demo_mower": ("docked", {}), "fan.demo_ventilation": ("on", {"percentage": 55}),
         "camera": ("idle", {}), "media_player": ("paused", {}), "todo": ("0", {}), "calendar": ("off", {}), "binary_sensor": ("off", {}), "switch": ("off", {}), "sensor": ("80", {"unit_of_measurement": "%"}), "cover": ("closed", {"current_position": 0})}


def walk(v):
    """Whatever else the home file names, so that nothing is missing."""
    if isinstance(v, dict):
        for x in v.values():
            walk(x)
    elif isinstance(v, list):
        for x in v:
            walk(x)
    elif isinstance(v, str) and re.fullmatch(r"[a-z_]+\.demo_[a-z0-9_]+", v) and v not in out and v != "weather.demo_home":
        state, a = FIRST.get(v) or FIRST[v.split(".")[0]]
        out[v] = {"state": state, "attributes": {**a, **({"unit_of_measurement": "ppm"} if v.endswith("_co2") else {})}}
        if v.endswith("_co2"):
            out[v]["state"] = "620"


walk({k: v for k, v in h.data.items() if not k.startswith("demo_")})
for e, s in out.items():
    if "moisture" in e:
        s["attributes"].setdefault("unit_of_measurement", "%")
json.dump(out, sys.stdout)
