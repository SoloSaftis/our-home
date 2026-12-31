"""Runs inside the made-up Home Assistant: the first user, some areas, and a key for the program, which is all it prints."""
import asyncio
import aiohttp

U = "http://127.0.0.1:8123"
AREAS = {"Living room": ("Ground floor", ["living", "ceiling", "bed_light", "hvac"]), "Kitchen": ("Ground floor", ["kitchen", "outside_temp", "outside_hum"]), "Bedroom": ("First floor", ["ecobee", "heatpump", "office"]), "Hall": ("Ground floor", ["front_door", "hall_window", "movement"]), "Terrace": (None, ["entrance_color", "pergola"])}


async def main():
    async with aiohttp.ClientSession() as s:
        async def post(path, head=None, **k):
            async with s.post(U + path, headers=head, **k) as r:
                assert r.status < 300, (path, r.status)
                return await r.json()
        code = (await post("/api/onboarding/users", json=dict(client_id=U + "/", name="Try", username="try", password="try-only-here", language="en")))["auth_code"]
        key = (await post("/auth/token", data=dict(client_id=U + "/", grant_type="authorization_code", code=code)))["access_token"]
        head = {"Authorization": "Bearer " + key}
        for step, body in (("core_config", {}), ("analytics", {}), ("integration", dict(client_id=U + "/", redirect_uri=U + "/"))):
            await post("/api/onboarding/" + step, head, json=body)
        for _ in range(90):  # the invented devices come a little later
            async with s.get(U + "/api/states", headers=head) as r:
                names = {q["entity_id"] for q in await r.json()}
            if {"light.bed_light", "lock.front_door", "climate.ecobee", "cover.pergola_roof"} <= names: break
            await asyncio.sleep(1)
        await asyncio.sleep(2)
        async with s.ws_connect(U + "/api/websocket", max_msg_size=0) as w:
            await w.receive_json(); await w.send_json(dict(type="auth", access_token=key)); await w.receive_json()
            n = 0
            async def ask(**q):
                nonlocal n
                n += 1
                await w.send_json(dict(id=n, **q))
                while (r := await w.receive_json()).get("id") != n: pass
                assert r["success"], (q["type"], r)
                return r["result"]
            floors, taken = {}, set()
            rows = await ask(type="config/entity_registry/list")
            there = {a["name"].lower(): a["area_id"] for a in await ask(type="config/area_registry/list")}  # Home Assistant begins with a few
            for name, (floor, words) in AREAS.items():
                if floor and floor not in floors: floors[floor] = (await ask(type="config/floor_registry/create", name=floor, level=len(floors)))["floor_id"]
                more = {"floor_id": floors[floor]} if floor else {}
                area = (await ask(type="config/area_registry/update", area_id=there[name.lower()], **more) if name.lower() in there else await ask(type="config/area_registry/create", name=name, **more))["area_id"]
                for r in rows:  # an area belongs to the device, or to the name itself when there is no device
                    e = r.get("device_id") or r["entity_id"]
                    if e not in taken and any(x in r["entity_id"] for x in words):
                        taken.add(e)
                        await ask(**({"type": "config/device_registry/update", "device_id": e} if r.get("device_id") else {"type": "config/entity_registry/update", "entity_id": e}), area_id=area)
            print(await ask(type="auth/long_lived_access_token", client_name="Our Home", lifespan=30), end="")
asyncio.run(main())
