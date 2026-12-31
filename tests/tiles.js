// Load the page's own scripts. No timers, requests or browser.
const assert = require("node:assert/strict"), fs = require("node:fs"), vm = require("node:vm");
const [owner, guest] = JSON.parse(fs.readFileSync(0, "utf8"));
const noop = () => {}, element = {querySelector: noop, addEventListener: noop, setAttribute: noop, append: noop};
const storage = new Map();
const context = vm.createContext({
  document: {querySelector: () => element, createElement: () => element, addEventListener: noop, body: element},
  localStorage: {getItem: k => storage.get(k), setItem: (k, v) => storage.set(k, v)},
  LIVE: {works: false}, innerWidth: 320, setInterval: noop, addEventListener: noop,
  requestAnimationFrame: noop, performance
});
for (const name of ["shows", "plan", "app", "watch", "media", "machines"]) {
  vm.runInContext(fs.readFileSync("web/" + name + ".js", "utf8"), context, {filename: name + ".js"});
}
const {SEE, VIEW, ACT, SHEETS, tilePanel, tileRows, rooms, tileSettings} =
  vm.runInContext("({SEE, VIEW, ACT, SHEETS, tilePanel, tileRows, rooms, tileSettings})", context);
SEE.S = owner;
const panel = () => tilePanel(rooms());
const ids = html => Array.from(html.matchAll(/data-k="tile-([^"]+)"/g), m => m[1]);
const initial = ids(panel());
for (const width of [320, 390, 768, 1280, 1920]) {
  context.innerWidth = width;
  const html = VIEW.home();
  assert.doesNotMatch(html, /NaN|undefined|Infinity/);
  assert.deepEqual(ids(html), initial);
  for (let n = 0; n <= initial.length; n++) {
    const shown = initial.slice(0, n).map(id => ({id}));
    const rows = tileRows(shown, width);
    assert(rows.every(row => row.length === 2 || row.length === 3));
    assert.deepEqual(Array.from(rows.flat(), t => t.id).filter(id => id !== "choose"), initial.slice(0, n));
  }
}
const html = panel();
for (const [id, target] of Object.entries({weather:"yard", lights:"plan", heat:"heat", power:"power",
  washer:"machines", tasks:"board", shopping:"board", dates:"board"})) {
  assert(html.includes(`data-a="view" data-v="${target}" data-k="tile-${id}"`));
}
for (const id of ["doors", "alarm", "garage", "roof", "car"]) {
  assert(html.includes(`data-a="sheet" data-v="${id}"`));
}
assert.doesNotMatch(html, /data-a="(lock|unlock|gate|alarm)"/);
assert.match(html, /<\/button>\s*<button data-a="alloff"/);
assert.match(html, /class="dial"/);
assert.match(html, /class="trace"/);
assert.match(html, /Dinner with the neighbours/);

SEE.S = structuredClone(owner);
const s = SEE.S;
s.allow.change = false;
s.car.battery = 42;
s.energy.now = 200;
s.energy.solar = 500;
s.appliances.find(m => m.id === "washer").end = s.at + 661;
s.media.players[0].playing = true;
s.media.players[0].now = {title: "<Song>", artist: "A & B", album: "Blue"};
s.board.dates.unshift({day: "2027-06-12", time: "09:00", text: "Too early"});
s.locks = [{state: null, name: "Back"}, {state: "unlocked", name: "<Front>"}];
s.alarm = "triggered";
const changed = panel();
assert.doesNotMatch(changed, /alloff|Too early|<Song>|<Front>/);
for (const bit of ["width:42%", "100% from the sun", "12 min left", "&#60;Song&#62;", "A &#38; B",
  "1 not locked", "Back · no contact", "ALARM", "Dinner with the neighbours"]) assert(changed.includes(bit), bit);
s.energy.now = 0;
s.car.battery = null;
s.energy.recent = [null, null];
assert.doesNotMatch(panel(), /NaN|Infinity|class="trace"|width:42%/);

// Exercise the actions, including a reload and lost access with old preferences.
context.draw = noop;
SEE.sheet = {kind: "tiles"};
ACT.tileUp(initial[1]);
ACT.tileShow("doors");
tileSettings.clear();
assert.deepEqual(ids(panel()), [initial[1], initial[0], ...initial.slice(2)].filter(id => id !== "doors"));
assert.match(SHEETS.tiles()[1], /aria-checked="false"/);
assert(![...storage.values()].join("").includes("Song"));
SEE.S = guest;
assert.deepEqual(ids(panel()), ["weather", "lights", "heat"]);
assert.doesNotMatch(SHEETS.tiles()[1], /Doors|Power now|Washing machine|TV and music|Tasks|Car/);
SEE.S = {...guest, me: owner.me};
assert.deepEqual(ids(panel()), ["lights", "weather", "heat"]);
SEE.S = owner;
ACT.tileReset();
assert.deepEqual(ids(panel()), initial);
for (const id of initial) ACT.tileShow(id);
assert.deepEqual(ids(panel()), []);
assert.match(panel(), /Choose tiles/);
tileSettings.clear();
storage.set([...storage.keys()][0], "{bad");
assert.deepEqual(ids(panel()), initial);

// Storage may be unavailable. Changes should still last for this visit.
tileSettings.clear();
context.localStorage = {
  getItem() { throw Error("Unavailable"); },
  setItem() { throw Error("Unavailable"); }
};
assert.deepEqual(ids(panel()), initial);
ACT.tileDown("weather");
ACT.tileShow("heat");
assert.equal(ids(panel())[0], "lights");
assert(!ids(panel()).includes("heat"));

SEE.S = structuredClone(guest);
SEE.S.me.name = "Robin";
SEE.S.me.seat = 2;
assert.deepEqual(ids(panel()), ["weather", "lights", "heat"]);
for (const r of Object.values(SEE.S.rooms)) r.want = null;
for (const l of Object.values(SEE.S.lights)) l.on = null;
assert.doesNotMatch(panel(), /alloff|class="dial"|NaN|All off/);
assert.match(panel(), /No contact/);
