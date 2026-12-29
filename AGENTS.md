# For an AI that helps somebody with this

> **DRAFT, step 2. Not ready for a real home.** The connection to Home Assistant is not written. Part 1 works today. Part 2 shows how it is meant to be, and must not be attempted, improvised or replaced with your own code against somebody's real home.

You are helping a person who may not be a programmer. Use plain words. Do one step at a time, and do the check before the next step.

## Rules

1. Look before you change anything.
2. Never ask for a password, token or key in the chat, and never read one aloud from a file. If one is needed, the person types it into the program themselves.
3. Real homes stay in the folder `my`. Never put it in git, in a picture, or in a question to an outside service.
4. Locks and the alarm come last, are off until the person asks for them, and are tried only while the person stands at the door.
5. Say what you have not tested.

## Part 1: the demo, and a drawing of the person's own home

1. **Is Python there?** Run `python3 --version`.
   Check: 3.11 or newer.
2. **Do the tests pass?** Run `python3 -m unittest discover tests`.
   Check: the last line is `OK`.
3. **Start.** Run `./start.sh`.
   Check: the person opens <http://127.0.0.1:47870>, presses Robin and sees Willow House.
4. **Make their file.** `mkdir -p my && cp home.json my/home.json`. Ask for floors, rooms and rough lengths in metres, one floor at a time. See `docs/HOME-FILE.md`. Set `allow` to `{}`. Remove what they do not have, such as `car`, `watering`, `garage_door`, `sun_roof`, `solar` or the floor with `outside`.
   Check: `python3 -m ourhome check my/home.json` says "No mistakes found".
5. **Show it.** `./stop.sh`, then `./start.sh my/home.json`.
   Check: the person says that the rooms are where they should be. The page says "Look only".
6. **Tell them plainly** that the readings are still made up and that nothing is connected.

To undo: `./stop.sh`, and delete `my/home.json`.

## Part 2: a real home (draft, cannot be done yet)

The order it is meant to have, when the connection exists:

1. **Backup.** The person makes a full Home Assistant backup and downloads it. Check: they can see the file, with today's date.
2. **A token of its own.** The person makes it in their Home Assistant profile and types it into the program. Check: the file is outside git and readable only by them.
3. **Look only.** Compare every name in the home file with what Home Assistant has. Check: none missing, and nothing has been changed.
4. **Compare readings** in five rooms with Home Assistant's own page. Check: the same numbers.
5. **One lamp.** Allow changes, with the person in the room. Check: the right lamp goes on and off.
6. **One heater.** Half a degree up and back. Check: Home Assistant shows the same.
7. **People.** Add one person with one room. Check on their phone: only that room is there.
8. **Alarm, then locks,** only if the person asks, one at a time, at the door, with a real key in their hand.

To undo: stop the program, delete its token in the Home Assistant profile, delete the folder. Restore the backup only if something in Home Assistant itself was changed.
