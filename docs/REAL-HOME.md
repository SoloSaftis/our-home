# Your own home, through Home Assistant

> **Early.** Tried with a real Home Assistant 2026.12 with invented devices, on Linux. It has not been checked by an independent security expert. Begin with looking only.

You need Home Assistant, a computer at home that can reach it, and Python 3.11 or newer on that computer. Nothing is installed in Home Assistant.

## Begin

**1. Make a backup** in Home Assistant (Settings, System, Backups), and download it.

**2. Make a key.** In Home Assistant press your name at the bottom left, then Security, then Long-lived access tokens, then Create token. The key can do everything that its user can do, so treat it as a password.

**3. Connect.** Run this in the folder of the program, and paste the key when it asks. The key is not shown.

```sh
python3 -m ourhome connect
```

**4. Make the home file** from the areas in Home Assistant. This step needs the key of an administrator.

```sh
python3 -m ourhome draft
```

The first drawing guesses the layout, furniture, lamp fittings and garden from the areas. Read the notes, measure and [put the drawing right](HOME-FILE.md).

The draft holds lamps, heating, sensors, blinds, locks and the alarm. It tells you what else it saw, such as cameras and music. `python3 -m ourhome names camera` shows their names, and [the file guide](HOME-FILE.md#with-a-real-home) how to add them.

**5. Compare.** This looks for every name in the file. It changes nothing.

```sh
python3 -m ourhome check my/home.json
python3 -m ourhome compare
```

**6. Choose your own name and password** for the page:

```sh
python3 -m ourhome owner
```

**7. Start it,** and open <http://127.0.0.1:47880> on the same computer. Ctrl and C stops it. If the port is taken, write another one after `run`, such as `run 47990`.

```sh
python3 -m ourhome run
```

## Allow changes

The file begins with this, and then the page only looks:

```json
"allow": {"change": false, "locks": false, "alarm": false, "automations": false}
```

`change` is for lamps, heating, blinds, music, the car, the pool, the robots and the lists. `locks` and `alarm` each need their own yes as well. Change one at a time, stop the program and start it again. Try it while you are in the room, and a lock only while you stand at the door with a real key in your hand.

The garage door and the gate move only when they stand under `garage_door` and `gate`, with `locks` allowed, and the page asks before it opens them. Doors, garage doors and gates under `blinds` are never moved. A switch under `lights` is treated as a lamp, so never put a door opener there.

`automations` lets the owner turn Home Assistant's automations on and off and run them. One automation can do anything in the home, so look through them first. Water runs only when something in Home Assistant closes the valve again: [Watering](WATERING.md).

A person with the right "Lock and unlock" can use only the locks in the rooms you gave them. The right to set the alarm is for the whole home.

An alarm that asks for a code cannot be turned off from here: use Home Assistant.

## A key that can do less

The program does only the things on one short list, at the top of [`ourhome/link.py`](../ourhome/link.py). That list says which kinds of action are allowed. Which device each person may use is checked before that, in `ourhome/server.py` and `ourhome/real.py`. But the key itself is as strong as its user. Only step 4 needs an administrator. After it you can make a new user in Home Assistant who is **not** an administrator, sign in as them, make a key there, run `connect` again, and delete the first key.

## On your phone

The page answers only the computer it runs on. To reach it from a phone, put a program with https in front of it, such as Caddy or Tailscale Serve, and say which name it has:

```sh
python3 -m ourhome run --name home.example.ts.net
```

The name may have a port (`--name home.example:8443`). The program in front must pass on the name that the browser asked for (the Host header).

Never open port 47880 in your router, and do not put the page on the open internet. Without https, others on the network could read the password.

## What is kept, and where

Everything of your home is in the folder `my`, which git leaves out:

| File | What |
|---|---|
| `connection.json` | The address and the key. Only you can read it |
| `home.json` | The rooms and the names of the devices |
| `people.json` | Who may come in and what they may see. Passwords only as a one-way check |
| `heatplan.json`, `board.json`, `shows.json` | The weekly heating plans, who has which task, and how the lamps were before a light show |

The program talks to your Home Assistant and to nothing else. When Home Assistant does not answer for 20 seconds, the page shows no readings instead of old ones. One thing stays: a water or smoke warning that was on, until its sensor says that it is over.

**This is not a smoke alarm or a burglar alarm.** It warns only on a page that is open. A guest gets warnings only from the rooms you gave them, so tell them yourself when it smokes elsewhere. Keep the real ones.

## When something goes wrong

- A heater that did not take its new temperature is asked again after about ten minutes, and again until it does. If somebody has turned it by hand meanwhile, it is left alone until the next time in the plan.
- A window sensor that has gone silent does not stop the weekly plan. The page says that it is silent.
- A weekly plan goes on when the person who made it no longer has access. Anyone who may change the heating there can stop it.
- The name of the home is shown before anybody has signed in. Choose one that says nothing about where you live.

## Known limits

- Live video is seconds behind, has no sound, and works for six viewers at once.
- A valve, gate or lock can fail in ways the page cannot see. Keep the hand tap and the real keys within reach.
- Temperatures are shown in Celsius, also when Home Assistant uses Fahrenheit.
- Everybody signs in again after the program is restarted.
- After five wrong passwords for one name, that name must wait, up to a minute at a time. Somebody who can reach the page could keep you waiting that way.
- It asks Home Assistant for all states every three seconds.
- The electricity today is counted from the power meter, so it is about right, not exact.
- A lamp that has no area in Home Assistant is not in the first file. Add it by hand.

## Remove it

Stop the program, delete the key in Home Assistant, and delete the folder.
