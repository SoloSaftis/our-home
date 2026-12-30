# Our Home

One calm page for a home: the house and its rooms in 3D, furnished and lit as they are now. Lights, heating, cameras and doorbells, TV and music, solar power and the car, the pool, the robots, the garden, a family board, and who may see what.

This is a **demo**. Willow House and the people in it are invented, and all readings are made up by the program. The demo has no code that can reach a real home, so nothing you press here can turn on a real lamp or open a real door.

![Willow House from the pool, in the evening](docs/pictures/pool-evening.webp)

| | |
|---|---|
| ![The front at dusk](docs/pictures/front-dusk.webp) | ![The terrace at night](docs/pictures/terrace-night.webp) |
| ![The kitchen in the morning](docs/pictures/kitchen-morning.webp) | ![The living room](docs/pictures/living-room.webp) |

The demo has drawn these pictures itself, from the same house you walk through. They are the **slow** kind: the light is followed ray by ray, which took a few minutes for each on a fast graphics card. While you move, the page draws a quicker and simpler picture, many times a second. It looks like this:

![The living room as you see it while you walk](docs/pictures/inside-pc.webp)

The button **Photo** in the Live view makes the slow kind of whatever you are looking at. [All the pictures](docs/PICTURES.md).

## Try it

**In your browser:** [open the live demo](https://solosaftis.github.io/our-home/demo/). There is nothing to install. It downloads about 12 MB and runs inside your own browser, so what you press is sent nowhere. [How that works](tools/online/README.md).

**On your own computer:**

You need Python 3.11 or newer. There is nothing else to install. It has been tried on Linux only. The 3D view needs a browser with WebGL 2, which all new ones have. Without it the rest of the page works as before. The slow pictures need a rather strong graphics card. Phones and small laptops get the quick picture only.

```sh
./start.sh
```

Open <http://127.0.0.1:47870> and choose who to come in as:

- **Robin** owns the home and sees everything.
- **Kim** is family: the whole property, but not who may come in.
- **Nora**, **Theo** and **Ivy** are the children. Each sees and controls their own room and bathroom.
- **Alex** is a guest with three rooms, and sees nothing of the rest.

To stop it:

```sh
./stop.sh
```

The house always starts on a Saturday in June, at 10:40. All changes are forgotten when it stops. The page can only be opened on the computer that runs it.

**[The guide with pictures](docs/GUIDE.md)** shows every page.

## Draw your own home

The drawings and the 3D house are made from one file, [`home.json`](home.json). Each room is a list of corners in metres. [How the file works](docs/HOME-FILE.md). [How the house was planned](docs/HOUSE-PLAN.md).

```sh
mkdir -p my && cp home.json my/home.json    # change this copy
python3 -m ourhome check my/home.json       # tells you what is wrong, in plain words
./stop.sh; ./start.sh my/home.json          # your rooms, still with made-up readings
```

The folder `my` is left out of git, so your own home is not shared by accident.

## Signing in and access

- The owner adds people under More, People, and chooses the rooms and rights for each.
- What a person may not see is never sent to their phone. It is not just hidden.
- A person signs in with a username and password, or with a key: a long code made by the app and shown once.
- Lost phone? Make a new key. It signs out all of that person's phones and removes the username and password.
- Passwords and keys are not stored, only a one-way check of them. After five wrong tries, each new try has to wait.
- Unlocking a door, or opening the garage, always asks once more.

## What it does not do

- It does not connect to Home Assistant or any other system yet. That is the next step. [AGENTS.md](AGENTS.md) is a draft for it.
- The cameras show the invented house, the music is made by the page from a few notes, and the callers at the door do not exist. There are no notifications and no heating schedules.
- The weather, the sun and the prices are made up too. Nothing is fetched from the internet while it runs.
- The program you download is not meant to be put on the internet. It has not been checked by an independent security expert.

## Remove it

Run `./stop.sh` and delete the folder. Nothing is stored anywhere else.

## For those who change the code

```sh
python3 -m unittest discover tests
```

Before you share a copy that has been near a real home, run the [privacy check](docs/PRIVACY-CHECK.md).

The 3D view is in `web/live`, drawn with [three.js](https://threejs.org) (MIT). The slow picture also uses [three-mesh-bvh](https://github.com/gkjohnson/three-mesh-bvh) (MIT). Both are kept in `web/vendor`. `python3 tools/assets.py` fetches the furniture and materials again, checks them, makes them small and packs them. The page itself never fetches anything from the internet.

Licence: [MIT](LICENSE). Use it, change it and share it as you like. The furniture and materials from [Poly Haven](https://polyhaven.com) are CC0. [Every one is listed here](web/CREDITS.md).
