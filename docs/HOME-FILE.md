# The home file

One file describes the whole home. Copy `home.json` to `my/home.json` and change the copy. After each change, run:

```sh
python3 -m ourhome check my/home.json
```

It lists every mistake at once.

## A first drawing

With a connection, `python3 -m ourhome draft` makes a drawing from the areas and floors. It guesses the use of each room from its name. An unfamiliar name gets a living room. Check the floor order, especially areas with no floor. Outdoor areas share the plot. The drawing may add a hall, landing, spare rooms to fill space below a larger floor, a terrace, garden, lawn and path. These have no devices. Check the notes and replace guesses with measurements. The drawing is no guide to structural support.

For an existing drawing, run the following locally. It needs no connection.

```sh
python3 -m ourhome furnish my/home.json
python3 -m ourhome check my/home.json
```

Before saving changes, the program keeps the original beside the file as `home.json.bak`, then `home.json.bak.2` and so on. To undo, copy the backup it names over `my/home.json`. It tries furniture only in rooms where `furniture` is missing or empty. It fills missing lamp fittings separately, keeping lamp positions and existing choices. It adds no devices and leaves `allow` alone. A small or awkward room may have too little clear space. Check both sides of doors, space to sit down and the view through tall windows in the preview with `./start.sh my/home.json`. Readings in this preview are made up.

## Measuring

Lengths are in metres. `[0, 0]` is the top left corner of the floor. The first number goes right, the second goes down. The front of the house, by the street, is at the top (the second number is 0). Walk around the room and write each corner:

```json
{"id": "library", "name": "Library", "kind": "work",
 "shape": [[0, 0], [4.5, 0], [4.5, 3], [0, 3]],
 "windows": [[1, 0, 3, 0]],
 "doors": [[4.5, 1, 4.5, 1.9]],
 "furniture": [{"kind": "desk", "at": [0.3, 0.3], "size": [1.6, 0.8]}],
 "lights": [{"id": "reading", "name": "Reading lamp", "entity": "light.reading", "at": [1, 2], "dim": true}],
 "heating": {"entity": "climate.library", "at": [4.3, 2], "min": 15, "max": 23},
 "temperature": "sensor.library_temperature"}
```

Rooms that share a wall use the same corners. A room may have any number of corners.

All floors inside use the same `[0, 0]`, so an upper room lies over the room below it. Outside, `[0, 0]` is the corner of the plot. With `house` at `[2, 2]`, a terrace below a house that is 7 metres deep begins at 9. Make the plot `size` large enough for it.

## Locks, alarm and electricity

These stand beside `floors`, not inside a room:

```json
"locks": [{"id": "front_lock", "name": "Front door", "entity": "lock.front_door", "room": "hall"}],
"alarm": {"entity": "alarm_control_panel.home"},
"energy": {"power": "sensor.house_power", "price": 0.30, "currency": "£"}
```

## The parts

| Part | What it is |
|---|---|
| `name`, `time_zone` | The name on the page, and for example `Europe/London` |
| `floors` | In the order they are shown. Each has `id`, `name` and `rooms` |
| `outside` | For the grounds, set this to true. Give the plot `size` as [width, depth] and the house corner `house` as [x, y]. Leave out heating |
| `fall` | Where the ground slopes down, `from` and `to` along the plot, and `by` how much, at most 1 metre. Only on the outside floor |
| `id` | Small letters, numbers and `_`. Used once in the whole file |
| `kind` of room | `kitchen`, `living`, `bed`, `bath`, `hall`, `work`, `store`, `garden`, `garage`, `drive`, `lawn`, `terrace`, `balcony` or `beds`. Decides the floor in the drawing |
| `outer` | The outside wall of the room in 3D: `render`, `timber`, `stone` or `glass` |
| `windows`, `doors` | From x, y to x, y, along a wall |
| `furniture` | `armchair`, `basin`, `bath`, `bed`, `bench`, `bikes`, `car`, `chair`, `charger`, `counter`, `cupboards`, `desk`, `drawers`, `firepit`, `greenhouse`, `hedge`, `island`, `lounge`, `nightstand`, `path`, `picture`, `plant`, `planter`, `planting`, `pond`, `pool`, `rack`, `round`, `rug`, `screen`, `shelf`, `shower`, `sideboard`, `sofa`, `stairs`, `steps`, `stool`, `stove`, `sunbed`, `table`, `toilet`, `tree`, `wardrobe` or `washer`. `at` is the top left corner, `size` is width and depth, `turn` turns it in degrees about its middle (`at` and `size` are from before it is turned; at 0 the back, or the head of a bed, is at the top, and 180 puts it at the bottom), and `look` chooses between several designs, as in `home.json` |
| `lights` | `dim` is true when the brightness can be changed. Only dimmable lamps may have `color` set to true for colours and shows |
| `heating` | `min` and `max` are the limits for − and +. Left out, they are 15 and 25. A weekly plan stays inside them too |
| `temperature`, `humidity`, `presence`, `openings` | Leave out what the room does not have |
| `locks`, `alarm`, `energy` | Leave out what the home does not have. See the example above |
| `weather` | A weather entity for the whole home |
| `fitting`, `also` of a lamp | What it looks like in 3D: `backlight`, `beam`, `bollard`, `desk`, `floor`, `panel`, `pendant`, `post`, `ring`, `skirting`, `soffit`, `spike`, `spots`, `steps`, `string`, `strip`, `table`, `underwater`, `updown`. For a plain ceiling lamp use `pendant` or `spots`. Left out, it is `spots` inside and a `bollard` outside. `also` is a list of more places for the same lamp, such as a row of spots |
| `ends` of a string of lights | Where the wires are fixed: places on the wall, and last the pole |
| `posts`, `poles` of a room | Places of posts under a balcony, and of poles for lights |
| `beams` of a room | Steel under a glass roof, each from x, y to x, y. The room gets a glass roof. Lamps must hang from a beam |
| `stairs` in `furniture` | The foot is at the bottom of the drawing and the top step at the upper end, before `turn` |
| `rails` of `stairs` and `steps` | `["left", "right"]`: the sides with a handrail |
| `rain` | One entry for each roof: `over` (rooms), `pipes` (places of the downpipes) and `to` (`drain` or `barrel`) |
| `doors` | A door opens into the room that has it in its list, and hangs at the first of its two points. If a floor plan does not show which way it opens, guess, and say so |
| `sun_roof` | A cover over a balcony, with an `id`, `name`, `room`, `entity` and `auto`, the switch that lets it look after itself |
| `garage_door` | A cover with an `id`, `name` and `room`. Uses the same permissions as locks |
| `car` | Give its `id`, `name`, `room`, charging `watts`, battery `size_kwh` and entities for `plugged`, `battery`, `power`, `mode` and `limit` |
| `watering` | Each zone has an `id`, `name`, `room`, `valve` switch, `moisture` sensor and running time in `minutes` |
| `board` | Two to-do lists, `tasks` and `shopping`, and a calendar for `dates` |
| `energy` | `solar` has a `power` sensor and `peak` in watts. `grid` measures imports in watts (negative for exports). `sell` is the payment per kWh exported |
| `strings` in `solar` | The groups of panels, each with `name`, number of `panels` and `peak` in watts |
| `ready` in `car` | A time entity: when the car should be ready |
| `cameras` | Each has an `id`, `name`, `room`, a `camera` entity and, if there is one, a `private` switch. `at`, `height`, `turn`, `tilt` and `fov` say where it hangs and what it sees. `only_away` keeps a camera inside off while somebody is at home |
| `doorbells` | As a camera, with a `bell` sensor. `opens` is a lock or `gate`, `lamp` lights after dark, `way` is how a visitor walks up in the demo |
| `gate` | The drive gate: a cover `gate`, a `safety` sensor that stops it, and its `leaves`. The posts stand under `gate` of the drive in `floors` |
| `media` | TVs and speakers: `id`, `name`, `room`, `media` player and `kind` (`tv`, `projector`, `speaker`, `shelf`, `ceiling` or `garden`). `at` has x, y, height and turn for each box |
| `moods` | A light show and a film or music together: `room`, `show`, `player`, and `source` or `play` |
| `pool` | Entities `water`, `heater`, `pump` and `cover`, with `heat_watts`, `pump_watts` and the size in `m3` |
| `mower`, `vacuum` | The robot, its `battery`, for the vacuum cleaner its `bin`, and the `dock`: x, y and the way it faces. Their ways are worked out from the drawing |
| `ventilation`, `air` | A `fan` and its `filter` with `watts` at full power, and a `co2` sensor for each room you list |
| `blinds` | Each has an `id`, `name`, `room` and a `blind` cover. Home Assistant must say that it is a blind, shade, curtain, shutter or awning. When it says nothing, the page does not move it, since it could be a garage door. If you know that it is a blind, add `"sure": true`. In 3D they hang in all windows of the room |
| `safety` | Sensors that warn: `kind` is `water` or `smoke` |
| `by`, `appliance` of a machine in `energy` | `by` counts the electricity of `pool_heat`, `pool_pump`, `ventilation`, `mower` or `vacuum`. `appliance` shows the time left |
| `demo_music`, `demo_movement`, `demo_rings` | What was playing, moving and ringing before the demo starts. Minutes back come first |
| `demo_board` | Up to 100 rows each. Tasks use [text, person, days from today], shopping uses text and dates use [text, days from today, HH:MM]. Use null for no person, task day or time |
| `rights` in `demo_people` | Add `board` for the family board, `garden` for watering, `car` for charging, `cameras` to see the cameras, `bell` to answer the doorbells, `media` for TV and music, or `machines` for the pool, the robots and the air |
| `allow` | `change`, `locks`, `alarm` and `automations`. What is left out counts as false: look only |
| `demo_people`, `demo_events`, `demo_watts` | Only for the demo |

`entity` is the name the thing has in Home Assistant. The demo makes up its readings and does not look anything up.

## With a real home

[Connecting](REAL-HOME.md) uses the same file. Leave out what the home does not have: nothing has to be invented. `python3 -m ourhome names camera` shows the names of one kind in your Home Assistant. Every part below only shows until `allow` says more, and each person needs the right and the room as well.

| Part | In a real home |
|---|---|
| `cameras` | `camera` is enough, with an `id`, a `name` and a `room`. For one at the front door use a room of the outside floor, such as the front path. `at` is then measured on the plot. With a `private` switch (on means private) the page can hide the picture. `only_away` shows it only while the alarm is armed away. Press a picture for live video without sound, or a still every three seconds if the camera gives no video. `at`, `height`, `turn`, `tilt` and `fov` are only for the drawing |
| `doorbells` | A `bell` (an event is better than a sensor, because short presses are not missed) and its `camera`. A ring shows on every open page for up to 45 seconds. No microphone, and it opens nothing by itself |
| `gate`, `garage_door` | Need `allow.locks` too, and the page asks before it opens. A `safety` sensor that is on stops closing from here. While it does not answer, the page asks you to look first. It does not replace the gate's own safety stop |
| `sun_roof` | `wind_limit` in metres per second: not put out in more wind than that, or when the wind is not known |
| `media` | One player for each entry. `tv` and `projector` are screens |
| `moods` | See the example. Sends the settings once, and does not put them back |
| `energy` | `power` is the whole home, with the car. `grid` is positive when you buy and negative when you sell. Each group in `strings` needs its own `power` sensor. `"appliance": true` on a machine shows when it runs and when it is done |
| `car` | `mode_names` says what your charger calls the choices: `{"off": "Stop", "sun": "Green", "ready": "Timed", "now": "Boost"}` |
| `pool` | `water`, `heater`, `pump` and `cover`, each its own. From 20 to 32 °C |
| `mower`, `vacuum` | `{"id": "robot", "name": "Robot", "room": "kitchen", "vacuum": "vacuum.robot"}`, and for a mower `"mower": "lawn_mower.name"`. `dock` (x, y and the way it faces) is for the drawing. Add `battery` and `bin` if there are such sensors. Somebody needs all lawns for the mower, and the whole floor for the vacuum cleaner |
| `ventilation`, `air` | A fan with steps in percent, and CO₂ sensors in ppm |
| `watering` | Look only until something in Home Assistant itself closes the valve: [how to set that up and try it](WATERING.md) |
| `board` | One or two to-do lists (`tasks`, `shopping`) and a calendar (`dates`), those you have. `room` limits it to people with that room. Dates can be added, not removed |
| `person` | The number of a person here (More, People) and their name in Home Assistant: `{"a12b34cd": "person.robin"}`. Each person chooses under More, Share my status, if the others see "Home" or "Not home". It is off after every restart, and never shows a place |
| Weekly heating plans | Nothing in the file. Under Heating, off until you start one. Stop other schedules for that heater first. An open window or door in `openings` lowers it. A plan is not frost protection: keep the heater's own |
| Light shows | Nothing in the file but `color` on the lamps. A show ends by itself and puts the lamps back |
| `allow.automations` | The owner may see, turn on, turn off and run Home Assistant's automations. **Look through them first:** one automation can open a door or turn off the heating, and its name may not say so. The page warns when the name does |

```json
"moods": [{"id": "evening", "name": "Evening", "lights": [{"id": "lamp", "on": true, "bri": 60}], "heating": [{"room": "lounge", "target": 21.5}]}]
```

The program looks at more than `check` does when it starts, and says in plain words what it cannot use.

## Would it stand?

`ourhome/building.py` looks at the house as a builder and a visitor would: lamps with something to hang from, posts, free floor in front of seats and doors, handrails, rain from every roof, a way into every room. `tests/test_house.py` runs it. [How Willow House was planned](HOUSE-PLAN.md).
