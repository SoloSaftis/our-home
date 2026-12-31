# For an AI that helps somebody with this

> Part 1 is the demo and a drawing. Part 2 connects a real home, which is new and early. Use only the commands of this program for it. Do not write your own code against somebody's real home, and do not change anything in Home Assistant yourself.

You are helping a person who may not be a programmer. Use plain words. Do one step at a time, and do the check before the next step.

## Rules

1. Look before you change anything.
2. Never ask for a password, token or key in the chat, and never read one aloud from a file. If one is needed, the person types it into the program themselves, in their own terminal. Never open `my/connection.json` or `my/people.json`.
3. Real homes stay in the folder `my`. Never put it in git, in a picture, or in a question to an outside service.
4. Locks and the alarm come last, are off until the person asks for them, and are tried only while the person stands at the door.
5. Say what you have not tested.

To look at the home and help with it day by day, an AI gets a key of its own from the owner: see `docs/AI.md`. The person makes it on the page. It is a key too, so rule 2 counts.

## Part 1: the demo, and a drawing of the person's own home

1. **Is Python there?** Run `python3 --version`.
   Check: 3.11 or newer.
2. **Do the tests pass?** Run `python3 -m unittest discover tests`.
   Check: the last line is `OK`. It takes two to three minutes and shows only dots until then.
3. **Start.** Run `./start.sh`.
   Check: the person opens <http://127.0.0.1:47870>, presses Robin and sees Willow House.
4. **Make their file.** `mkdir -p my && cp home.json my/home.json`. Ask for floors, rooms and rough lengths in metres, one floor at a time. See `docs/HOME-FILE.md`. Set `allow` to `{}`. Keep only `name`, `time_zone`, `allow`, `floors` and `demo_people`, and add another part only if they have it. In `demo_people` put themselves, such as `[{"name": "Fern", "owner": true, "note": "Sees everything"}]`. That is who they come in as in the preview.
   Check: `python3 -m ourhome check my/home.json` says "No mistakes found".
5. **Show it.** `./stop.sh`, then `./start.sh my/home.json`.
   Check: the person says that the rooms are where they should be. The page says "Look only".
6. **Tell them plainly** that the readings are still made up and that nothing is connected.

To undo: `./stop.sh`, and delete `my/home.json`.

## Part 2: a real home

Read [docs/REAL-HOME.md](docs/REAL-HOME.md) first. Do these in order, and stop when a check fails.

1. **Backup.** The person makes a full Home Assistant backup and downloads it.
   Check: they can see the file, with today's date.
2. **Connect.** The person runs `python3 -m ourhome connect` in their own terminal, and pastes the key there. You never see it.
   Check: it says "Connected to Home Assistant". If this folder came from git, `git status` shows nothing from the folder `my`.
3. **The home file.** If there is no `my/home.json`, run `python3 -m ourhome draft`. If there is one from part 1, keep it, and put the real names of the devices in it: `python3 -m ourhome names light` shows them, one kind at a time. Read what the program was not sure about, and ask the person. Locks, the alarm and the meter may be in the file now: they are only shown until `allow` says more.
   Check: `python3 -m ourhome check my/home.json` says "No mistakes found".
4. **The shapes.** With a floor plan, photos or measures from the person, put right the corners, doors, windows, furniture and the places of lamps. Say what you guessed, and ask about what the plan does not show, such as stairs. Leave `allow` as it is. `./start.sh my/home.json` shows the drawing with made-up readings at <http://127.0.0.1:47870>, and `./stop.sh` stops it.
   Check: the person says that the rooms are where they should be.
5. **Compare.** Run `python3 -m ourhome compare`.
   Check: 0 missing. Ask about the silent ones.
6. **The owner.** The person runs `python3 -m ourhome owner` in their own terminal.
7. **Look.** Run `python3 -m ourhome run`. It keeps its terminal busy, so run it in the background, and stop it by its process number. If the port is taken, write another one after `run`. The person signs in at <http://127.0.0.1:47880>.
   Check: the person compares up to five readings with Home Assistant's own page, and they are the same. The page is always in Celsius: 68 °F is 20 °C. The page says "Look only". You cannot do this check for them.
8. **One lamp.** Only when the person asks for it: in `my/home.json`, under `allow`, set `change` to true (`"allow": {"change": true, "locks": false, "alarm": false, "automations": false}`), stop the program and start it again. This allows all lamps, heating and blinds, so only the person presses, and only that lamp.
   Check: the person sees the right lamp go on and off. Ask if `change` should stay true.
9. **One heater.** Half a degree Celsius up and back (about one degree Fahrenheit).
   Check: Home Assistant shows the same.
10. **People.** Add one person with one room, under More, People.
    Check: sign in as them in a private window on this computer. Only that room and the weather are there. They can do nothing before the rights are ticked. Their own phone needs [https first](docs/REAL-HOME.md#on-your-phone).
11. **Alarm, then locks,** only if the person asks, one at a time, at the door, with a real key in their hand.

12. **The rest,** one at a time and only what the person has: cameras, media, energy, the car, the pool, the robots, the lists. Use the table "With a real home" in [the file guide](docs/HOME-FILE.md). Leave out what they do not have. Never invent a name to fill a gap.
    Check: `check` finds no mistakes, `compare` says 0 missing, and the person sees the right reading.
13. **Watering** needs a safety stop in Home Assistant. First set `change` back to false and start again. Follow [the watering guide](docs/WATERING.md), with a bucket, and with the person at the hand tap. You do not write in Home Assistant yourself: the person pastes it in and checks it.
    Check: with the program stopped, the water still stops by itself.
14. **Automations** (`allow.automations`) last, after the person has looked through them.

To undo: stop the program, delete its key in Home Assistant (the person's name, Security), and delete the folder `my`. Nothing in Home Assistant was installed or set up differently. What was turned on, off, up or down stays that way.

## From a plan and photos to a drawing

Use Willow House as the standard for detail. Read [the plan](docs/HOUSE-PLAN.md) and [the file guide](docs/HOME-FILE.md). Look up similar rooms in `home.json`. Keep the person's drawing in `my/home.json`. Leave permissions, device names and controls alone.

1. **Make a key to the photos.** For each picture, identify the room, the corner the photographer stood in and the wall they faced. Match a door, window or fitted cupboard to the plan. Follow the walls round in order. Note each opening, the hinge and swing, sill height, full-height glass, steps, changes of floor finish, posts and beams. Match landmarks in the next picture so you count a sofa or lamp only once. Ask about hidden corners and where stairs start and finish. Never send pictures or the home file to another service.
2. **Draw one floor at a time.** Use a written dimension to set the scale. Check it against a second length. Ask for a measurement if the plan has no scale. A wide-angle photo can stretch distances. Use metres, right and down from the same corner on every indoor floor. Trace the outside first, then shared walls with identical coordinates on both sides. Record each door once in the room it opens into, hinge first. Match stairs on both floors, including their size, direction, rails and clear landings. For the plot, add the offset in `house`. Check the outline and neighbours with the person.
3. **Choose the finishes.** Match the room's use to `kind`. The page uses oak for kitchens and living rooms, walnut for bedrooms and studies, tiles for halls and bathrooms and concrete for garages. Compare exterior photos with the plan. Set `outer` to `render`, `timber`, `stone` or `glass` where seen. Use `beams` only for a glass roof. Check what carries it and what stands below a balcony before adding supports.
4. **Place the big pieces first.** From each photo record the head of the bed, sofa back, fronts of cupboards, worktop runs, screen, desk and seats. Measure from two walls. Choose the nearest Willow House piece and use its proportions and a `look` used for that kind, such as a table with `coffee`, a chair with `office` or a bed with `blue`. Leave off `look` for the plain model. Write the top left and size before turning about the centre. At zero the back is at the top. Add small tables, plants and outdoor furniture last. Keep a view past posts, room to stand up, open cupboards and walk round the bed, and clear space by glass and doors.
5. **Match each light.** Check ceilings, walls, desks and the garden in each photo. Match a real lamp only when the person knows which it is. Use `spots` for recessed lights, a `pendant` over the table, a `panel` in a garage or a `bollard` beside a path. Use `also` only for fittings that work together. For a first pass in empty rooms, run `python3 -m ourhome furnish my/home.json`. Keep the backup. List guesses for the person, including any finish or fitting you could not see.
6. **Check the drawing.** Run `python3 -m ourhome check my/home.json`. Resolve mistakes first. Preview Willow House with `./start.sh`, open <http://127.0.0.1:47870> and choose Robin. Stop with `./stop.sh`. Run `./start.sh my/home.json` and open the same address. These previews use made-up readings. Compare each floor from above, then walk from the front door to each room and up the stairs. Look from the same corners as the photos, in daylight and with the lights on. Check door swings, window views, lamp heights, garden paths and seats. Ask the person to confirm the result. Stop with `./stop.sh` before trying a revised file. Say which views you could not check yourself.
