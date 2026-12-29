# The home file

One file describes the whole home. Copy `home.json` to `my/home.json` and change the copy. After each change, run:

```sh
python3 -m ourhome check my/home.json
```

It lists every mistake at once.

## Measuring

Lengths are in metres. `[0, 0]` is the top left corner of the floor. The first number goes right, the second goes down. Walk around the room and write each corner:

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

## The parts

| Part | What it is |
|---|---|
| `name`, `time_zone` | The name on the page, and for example `Europe/London` |
| `floors` | In the order they are shown. Each has `id`, `name` and `rooms` |
| `outside` | For the grounds, set this to true. Give the plot `size` as [width, height] and the house corner `house` as [x, y]. Leave out heating |
| `fall` | Where the ground slopes down, `from` and `to` along the plot, and `by` how much, at most 1 metre. Only on the outside floor |
| `id` | Small letters, numbers and `_`. Used once in the whole file |
| `kind` of room | `kitchen`, `living`, `bed`, `bath`, `hall`, `work`, `store`, `garden`, `garage`, `drive`, `lawn`, `terrace`, `balcony` or `beds`. Decides the floor in the drawing |
| `outer` | The outside wall of the room in 3D: `render`, `timber`, `stone` or `glass` |
| `windows`, `doors` | From x, y to x, y, along a wall |
| `furniture` | `armchair`, `basin`, `bath`, `bed`, `bench`, `bikes`, `car`, `chair`, `charger`, `counter`, `cupboards`, `desk`, `drawers`, `firepit`, `greenhouse`, `hedge`, `island`, `lounge`, `nightstand`, `path`, `picture`, `plant`, `planter`, `planting`, `pond`, `pool`, `rack`, `round`, `rug`, `screen`, `shelf`, `shower`, `sideboard`, `sofa`, `stairs`, `steps`, `stool`, `stove`, `sunbed`, `table`, `toilet`, `tree`, `wardrobe` or `washer`. `at` is the top left corner, `size` is width and depth, `turn` turns it in degrees, and `look` chooses between several designs, as in `home.json` |
| `lights` | `dim` is true when the brightness can be changed. Only dimmable lamps may have `color` set to true for colours and shows |
| `heating` | `min` and `max` are the limits for − and + |
| `temperature`, `humidity`, `presence`, `openings` | Leave out what the room does not have |
| `locks`, `alarm`, `energy` | Leave out what the home does not have |
| `weather` | A weather entity for the whole home |
| `fitting`, `also` of a lamp | What it looks like in 3D: `backlight`, `beam`, `bollard`, `desk`, `floor`, `panel`, `pendant`, `post`, `ring`, `skirting`, `soffit`, `spike`, `spots`, `steps`, `string`, `strip`, `table`, `underwater`, `updown`. `also` is a list of more places for the same lamp, such as a row of spots |
| `ends` of a string of lights | Where the wires are fixed: places on the wall, and last the pole |
| `posts`, `poles` of a room | Places of posts under a balcony, and of poles for lights |
| `beams` of a room | Steel under a glass roof, each from x, y to x, y. The room gets a glass roof. Lamps must hang from a beam |
| `rails` of `stairs` and `steps` | `["left", "right"]`: the sides with a handrail |
| `rain` | One entry for each roof: `over` (rooms), `pipes` (places of the downpipes) and `to` (`drain` or `barrel`) |
| `doors` | A door opens into the room that has it in its list, and hangs at the first of its two points |
| `sun_roof` | A cover over a balcony, with an `id`, `name`, `room`, `entity` and `auto`, the switch that lets it look after itself |
| `garage_door` | A cover with an `id`, `name` and `room`. Uses the same permissions as locks |
| `car` | Give its `id`, `name`, `room`, charging `watts`, battery `size_kwh` and entities for `plugged`, `battery`, `power`, `mode` and `limit` |
| `watering` | Each zone has an `id`, `name`, `room`, `valve` switch, `moisture` sensor and running time in `minutes` |
| `board` | Two to-do lists, `tasks` and `shopping`, and a calendar for `dates` |
| `energy` | `solar` has a `power` sensor and `peak` in watts. `grid` measures imports in watts (negative for exports). `sell` is the payment per kWh exported |
| `strings` in `solar` | The groups of panels, each with `name`, number of `panels` and `peak` in watts |
| `ready` in `car` | A time entity: when the car should be ready |
| `cameras` | Each has an `id`, `name`, `room`, a `camera` entity and a `private` switch. `at`, `height`, `turn`, `tilt` and `fov` say where it hangs and what it sees. `only_away` keeps a camera inside off while somebody is at home |
| `doorbells` | As a camera, with a `bell` sensor. `opens` is a lock or `gate`, `lamp` lights after dark, `way` is how a visitor walks up in the demo |
| `gate` | The drive gate: a cover `gate`, a `safety` sensor that stops it, and its `leaves`. The posts stand under `gate` of the drive in `floors` |
| `media` | TVs and speakers: `id`, `name`, `room`, `media` player and `kind` (`tv`, `projector`, `speaker`, `shelf`, `ceiling` or `garden`). `at` has x, y, height and turn for each box |
| `moods` | A light show and a film or music together: `room`, `show`, `player`, and `source` or `play` |
| `pool` | Entities `water`, `heater`, `pump` and `cover`, with `heat_watts`, `pump_watts` and the size in `m3` |
| `mower`, `vacuum` | The robot, its `battery`, for the vacuum cleaner its `bin`, and the `dock`: x, y and the way it faces. Their ways are worked out from the drawing |
| `ventilation`, `air` | A `fan` and its `filter` with `watts` at full power, and a `co2` sensor for each room you list |
| `blinds` | Each has an `id`, `name`, `room` and a `blind` cover. In 3D they hang in all windows of the room |
| `safety` | Sensors that warn: `kind` is `water` or `smoke` |
| `by`, `appliance` of a machine in `energy` | `by` counts the electricity of `pool_heat`, `pool_pump`, `ventilation`, `mower` or `vacuum`. `appliance` shows the time left |
| `demo_music`, `demo_movement`, `demo_rings` | What was playing, moving and ringing before the demo starts. Minutes back come first |
| `demo_board` | Up to 100 rows each. Tasks use [text, person, days from today], shopping uses text and dates use [text, days from today, HH:MM]. Use null for no person, task day or time |
| `rights` in `demo_people` | Add `board` for the family board, `garden` for watering, `car` for charging, `cameras` to see the cameras, `bell` to answer the doorbells `media` for TV and music, or `machines` for the pool, the robots and the air |
| `allow` | `change`, `locks` and `alarm`. What is left out counts as false: look only |
| `demo_people`, `demo_events`, `demo_watts` | Only for the demo |

`entity` is the name the thing has in Home Assistant. The demo makes up its readings and does not look anything up.

## Would it stand?

`ourhome/building.py` looks at the house as a builder and a visitor would: lamps with something to hang from, posts, free floor in front of seats and doors, handrails, rain from every roof, a way into every room. `tests/test_house.py` runs it. [How Willow House was planned](HOUSE-PLAN.md).
