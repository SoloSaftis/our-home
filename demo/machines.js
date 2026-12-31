"use strict";
// The Machines page: the pool, the two robots, the washing, the air, the blinds, and the sensors that warn.
const WORDS = {idle: "Idle", error: "Error", docked: "In its dock", charging: "Charging", working: "Working", returning: "On its way back", paused: "Paused", waiting: "Waiting"}, WEEK = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], LID = {open: "Open", closed: "Closed", opening: "Opening", closing: "Closing", stopped: "Stopped"};
const helm = (name, act, text, extra = "", v = "") => button("mach", `${name},${act}${v === "" ? "" : "," + v}`, text, extra), picks = (name, act, now, list) => { const may = SEE.S.allow.change; return `<div class="tabs">${list.map(([k, n]) => helm(name, act, n, `aria-pressed="${now === k}" ${may ? "" : "disabled"}`, k)).join("")}</div>`; };
const tile3 = (a, b, c = "") => `<div><small>${a}</small><b>${b}</b>${c ? `<small>${c}</small>` : ""}</div>`, until = t => t - SEE.S.at < 60 ? "Nearly done" : `${Math.ceil((t - SEE.S.at) / 60)} min left`;

const reading = (v, unit) => v == null ? "No reading" : esc(String(v)) + unit;
const realPool = S => {
  const p = S.pool, may = S.allow.change, confirm = SEE.sure === "cover" && p.state === "open" && may;
  const heat = p.mode === "off" ? "Heating off" : p.heating == null ? "Heating unknown" : p.heating ? "Heating" : "Idle";
  const step = (by, label) => {
    if (!may || p.want == null) return "";
    const v = (by > 0 ? Math.floor(p.want * 2) + 1 : Math.ceil(p.want * 2) - 1) / 2;
    return helm("pool", "want", by > 0 ? "+" : "−", `aria-label="${label}" ${v < 20 || v > 32 ? "disabled" : ""}`, v);
  };
  return `<h2>${esc(p.name)}</h2><div class="now"><b>${deg(p.water)}</b><span>${heat}</span></div>
    <div class="want"><span>Wanted</span>${step(-1, "Colder")}<b>${deg(p.want)}</b>${step(1, "Warmer")}</div>
    ${picks("pool", "heat", p.mode, [["off", "Off"], ["on", "On"]])}
    <div class="lamp"><div><b>Cover</b><small>${LID[p.state] || "No reading"}${p.cover == null ? "" : ", " + Math.round(100 * p.cover) + "% open"}</small></div>
    ${!may || !p.state ? "" : confirm ? `<span class="line">${helm("pool", "cover", "Yes, close it", 'class="act red"', 0)}${button("ask", "", "No", 'class="act quiet"')}</span>` : p.state === "open" ? button("ask", "cover", "Close", 'class="act quiet"') : helm("pool", "cover", "Open", 'class="act quiet"', 1)}
    ${may && p.state ? helm("pool", "stop", "Stop", 'class="act quiet"') : ""}</div>
    ${confirm ? '<p class="note">Look that nobody is in the water. Watch the cover until it stops.</p>' : ""}
    <div class="lamp"><div><b>Filter pump</b><small>${p.pump == null ? "No reading" : p.pump ? "Running" : "Off"}</small></div>
    ${may && p.pump != null ? helm("pool", "pump", p.pump ? "Turn off" : "Turn on", 'class="act quiet"', +!p.pump) : ""}</div>`;
};
const realRobot = (S, name) => {
  const r = S[name], vacuum = name === "vacuum", state = r.state === "working" ? vacuum ? "Cleaning" : "Mowing" : WORDS[r.state] || "No reading";
  return `<h2>${esc(r.name)}</h2><div class="now"><b>${reading(r.battery, "%")}</b><span>${state}</span></div>
    ${vacuum ? `<div class="planbox">${drawFloor(S.floors.find(f => f.id === r.floor), S, "light", false)}</div><div class="lamp"><b>Dustbin</b>${reading(r.bin, "% full")}</div>` : ""}
    ${r.state ? robotKeys(name, r) : ""}`;
};
const realAir = a => `<h2>${esc(a.name)}</h2>${a.fan ? `<div class="now"><b>${a.percentage === 0 ? "Off" : reading(a.percentage, "%")}</b><span>Fan</span></div>
  ${picks("air", "level", a.level, [["off", "Off"], ["low", "Low"], ["normal", "Normal"], ["high", "High"]])}
  <div class="lamp"><b>Filter</b>${reading(a.filter, "% left")}</div>` : ""}
  ${a.rooms.length ? `<table><tr><th>Air</th><th>CO₂</th></tr>${a.rooms.map(r => `<tr><td>${esc(r.name)}</td><td>${reading(r.co2, " ppm")}${r.co2 > 1000 ? ", stale" : ""}</td></tr>`).join("")}</table>` : ""}`;

const poolBox = S => { if (!S.demo) return realPool(S); const p = S.pool, may = S.allow.change; return `<h2>${esc(p.name)}</h2><div class="now"><b>${deg(p.water)}</b><span>${p.heating ? `Heating with ${watts(p.watts)}` : p.water >= p.want ? "Warm enough" : p.mode === "off" ? "Heating off" : "Waiting for more sun"}</span></div>
  <div class="want"><span>Wanted</span>${may ? helm("pool", "want", "−", `aria-label="Colder" ${p.want <= 20 ? "disabled" : ""}`, p.want - .5) : ""}<b>${deg(p.want)}</b>${may ? helm("pool", "want", "+", `aria-label="Warmer" ${p.want >= 32 ? "disabled" : ""}`, p.want + .5) : ""}</div>
  ${picks("pool", "heat", p.mode, [["off", "Off"], ["sun", "Own sun"], ["on", "On"]])}<p class="soft">“Own sun” heats when the roof gives enough after the house and the car.</p>
  <div class="lamp"><div><b>Cover</b><small>${LID[p.state]}${p.swimmers ? ". Somebody is at the pool" : p.state === "stopped" ? ". Somebody came" : ""}</small></div>${!may ? "" : p.state === "open" || p.state === "opening" ? SEE.sure === "cover" ? `<span class="line">${helm("pool", "cover", "Yes, close it", 'class="act red"', 0)}${button("ask", "", "No", 'class="act quiet"')}</span>` : button("ask", "cover", "Close", `class="act quiet" ${p.swimmers ? "disabled" : ""}`) : helm("pool", "cover", "Open", 'class="act quiet"', 1)}</div>${SEE.sure === "cover" ? '<p class="note">Look first that nobody is in the water. The cover stops if somebody comes.</p>' : ""}
  <div class="lamp"><div><b>Filter pump</b><small>${p.pump ? "Running" : "Resting"}, from ${p.hours[0]}:00 to ${p.hours[1]}:00</small></div>${may ? `<div class="want">${helm("pool", "hours", "−", `aria-label="An hour less" ${p.hours[1] - p.hours[0] <= 2 ? "disabled" : ""}`, p.hours[1] - 1)}<b>${p.hours[1] - p.hours[0]} h</b>${helm("pool", "hours", "+", `aria-label="An hour more" ${p.hours[1] >= 24 ? "disabled" : ""}`, p.hours[1] + 1)}</div>` : ""}</div>
  ${(l => l ? `<div class="lamp"><div><b>${esc(l.name)}</b><small>${S.lights[l.id].on ? "On" : "Off"}</small></div>${toggle("light", l.id, may ? S.lights[l.id].on : null, l.name)}</div>` : "")(rooms().find(r => r.id === p.room)?.lights.find(l => l.fitting === "underwater"))}`; };
const plan7 = (name, r) => `<div class="week" role="group" aria-label="Days">${WEEK.map((d, i) => helm(name, "days", d[0], `aria-label="${d}" aria-pressed="${r.days.includes(i)}" ${SEE.S.allow.change ? "" : "disabled"}`, i)).join("")}</div>`;
const robotLine = (r, extra = "") => `<div class="now"><b>${r.battery}%</b><span>${r.state === "docked" && r.why ? "In its dock. " + r.why : r.why ? `${WORDS[r.state]}. ${r.why}` : extra && r.state === "working" ? extra : WORDS[r.state]}</span></div>`;
const robotKeys = (name, r) => !SEE.S.allow.change ? "" : `<div class="line">${["working", "waiting"].includes(r.state) ? helm(name, "pause", "Pause", 'class="act quiet"') : helm(name, "start", r.state === "paused" ? "Go on" : "Start", 'class="act"')}${["docked", "charging", "returning"].includes(r.state) ? "" : helm(name, "dock", "Back to the dock", 'class="act quiet"')}</div>`;
const mowerBox = S => { if (!S.demo) return realRobot(S, "mower"); const m = S.mower; return `<h2>${esc(m.name)}</h2>${robotLine(m, "Mowing")}<p>${m.cut ? `${m.cut} of ${m.area} m² mown today` : `Nothing mown today. The lawns are ${m.area} m²`}</p>${robotKeys("mower", m)}<h3>Mows by itself</h3>${plan7("mower", m)}<label class="lamp">Begins at<input type="time" min="08:00" max="18:00" data-mow value="${m.at}" ${S.allow.change ? "" : "disabled"}></label><p class="soft">It waits while it rains, on wet grass and while the lawn is watered. It stops when somebody is on the lawn.</p>`; };
const vacuumBox = S => { if (!S.demo) return realRobot(S, "vacuum"); const v = S.vacuum, idle = ["docked", "charging"].includes(v.state), some = SEE.sweep ??= new Set(), f = S.floors.find(f => f.id === v.floor), ago = t => { const h = Math.round((S.at - t) / 3600); return h < 1 ? "Just now" : h < 24 ? h + " h ago" : Math.round(h / 24) + (h < 36 ? " day ago" : " days ago"); };
  return `<h2>${esc(v.name)}</h2>${robotLine(v, v.now ? "Cleaning, " + esc(v.now).toLowerCase() : "")}<div class="planbox">${drawFloor(f, S, "light", false)}</div>
  ${idle ? `<p class="soft">${v.quiet ? "Quiet time from 21:00 to 08:00." : some.size ? "Only the chosen rooms" : "Choose rooms, or start for the whole floor"}</p>` : ""}<div class="rooms7">${v.rooms.map(r => button("sweep", r.id, `<b>${esc(r.name)}</b><small>${v.now === r.name ? "Now" : ago(r.last)}</small>`, `aria-pressed="${some.has(r.id)}" ${idle && S.allow.change ? "" : "disabled"}`)).join("")}</div>${idle && S.allow.change ? `<div class="line">${helm("vacuum", "start", some.size ? "Clean " + some.size + (some.size > 1 ? " rooms" : " room") : "Clean the floor", `class="act" ${v.quiet ? "disabled" : ""}`)}</div>` : robotKeys("vacuum", v)}
  <div class="lamp"><div><b>Dustbin</b><small>${v.bin}% full</small></div>${S.allow.change ? helm("vacuum", "empty", "I have emptied it", `class="act quiet" ${idle && v.bin > 5 ? "" : "disabled"}`) : ""}</div><p class="soft">By itself on ${v.days.map(d => WEEK[d]).join(", ")} at ${v.at}.</p>`; };
const airBox = S => { if (!S.demo) return realAir(S.air); const a = S.air; return `<h2>${esc(a.name)}</h2><div class="now"><b>${{low: "Low", normal: "Normal", high: "High"}[a.now]}</b><span>${watts(a.watts)}</span></div>${picks("air", "level", a.level, [["auto", "By itself"], ["low", "Low"], ["normal", "Normal"], ["high", "High"]])}<p class="soft">By itself it goes up when a bathroom is damp or the air is stale.</p>
  <table><tr><th>Air</th><th>CO₂</th></tr>${a.rooms.map(r => `<tr><td>${esc(r.name)}</td><td>${r.co2} ppm${r.co2 > 1000 ? ", stale" : ""}</td></tr>`).join("")}</table><table><tr><th>Bathrooms</th><th>Humidity</th></tr>${a.baths.map(r => `<tr><td>${esc(r.name)}</td><td>${r.hum}%${r.damp ? ", fan on" : ""}</td></tr>`).join("")}</table>
  <div class="lamp"><div><b>Filter</b><small>${a.filter}% left</small></div>${S.allow.change ? helm("air", "filter", "New filter", `class="act quiet" ${a.filter >= 100 ? "disabled" : ""}`) : ""}</div>`; };
const blindLine = (b, name) => `<div class="lamp"><div><b>${esc(name)}</b><small>${b.shut === b.to ? b.shut === 0 ? "Up" : b.shut === 100 ? "Down" : b.shut + "% down" : b.to > b.shut ? "Going down" : "Going up"}</small></div><div class="tabs three3">${[[0, "Up"], [50, "Half"], [100, "Down"]].map(([v, n]) => button("blind", b.id + "," + v, n, `aria-pressed="${b.to === v}" aria-label="${n}, ${esc(name)}" ${SEE.S.allow.change ? "" : "disabled"}`)).join("")}</div></div>`;

VIEW.machines = () => {
  const S = SEE.S, card = h => `<section class="card">${h}</section>`, low = S.safety?.filter(s => s.warn).length;
  return head("Machines") + warn() + `<div class="cards c2 tops mach">${S.pool ? card(poolBox(S)) : ""}${S.vacuum ? card(vacuumBox(S)) : ""}${S.mower ? card(mowerBox(S)) : ""}
    ${S.appliances ? card(`<h2>Washing and dishes</h2>${S.appliances.map(m => !S.demo ? `<div class="lamp"><div><b>${esc(m.name)}</b>${m.last ? `<small>Finished ${atDay(m.last)}</small>` : ""}</div><b>${({running: "Running", done: "Done", idle: "Idle"})[m.status] || "No reading"}</b></div>` : `<div class="lamp"><div><b>${esc(m.name)}</b><small>${m.end ? "Ready at " + time(m.end) : m.last ? "Finished " + (atDay(m.last)) : "Not used lately"}</small></div><b class="${m.end ? "" : "soft"}">${m.end ? until(m.end) : "Off"}</b></div>`).join("")}`) : ""}
    ${S.blinds ? card(`<h2>Blinds</h2>${S.blinds.length > 1 && S.allow.change ? `<div class="line">${button("allblinds", "0", "All up", 'class="act quiet"')}${button("allblinds", "100", "All down", 'class="act quiet"')}</div>` : ""}${S.blinds.map(b => blindLine(b, b.name)).join("")}`) : ""}${S.air ? card(airBox(S)) : ""}
    ${S.safety ? card(`<h2>Water and smoke</h2><div class="now"><b>${low ? low + (low > 1 ? " warnings" : " warning") : S.safety.some(s => s.lost) ? "Not all answer" : "All well"}</b><span>${S.safety.length} sensors</span></div>${S.safety.length > 4 ? button("sensors", "", SEE.sensors ? "Show less" : "Show all", 'class="act quiet"') : ""}${S.safety.filter(s => s.warn || SEE.sensors || S.safety.length <= 4).map(s => `<div class="lamp"><div><b>${esc(s.name)}</b><small class="${s.warn ? "warm" : ""}">${s.lost && !s.warn ? "No contact" : s.warn ? (s.kind === "water" ? "Water on the floor" : "Smoke") + (s.lost ? ", then no contact" : "") : s.kind === "water" ? "Dry" : "No smoke"}</small></div>${S.allow.change && S.demo ? button("trywarn", s.id, "Try it", `class="act quiet" ${s.warn ? "disabled" : ""}`) : ""}</div>`).join("")}`) : ""}</div>`;
};
Object.assign(SHEETS, {pool: () => ["Pool", poolBox(SEE.S)], mower: () => ["Mower", mowerBox(SEE.S)], vacuum: () => ["Vacuum cleaner", vacuumBox(SEE.S)], blind: () => { const b = SEE.S.blinds.find(b => b.id === SEE.sheet.id); return [esc(b.name), blindLine(b, b.name)]; }});
Object.assign(ACT, {
  async mach(v) {
    const [name, act, x] = v.split(","), S = SEE.S, body = {do: "machine", name, act};
    if (!S.demo && name === "pool" && act === "cover" && x === "0") body.confirm = SEE.sure === "cover";
    if (name === "pool" && act === "pump") body.on = x === "1";
    SEE.sure = null;
    if (name === "pool") { if (act === "want") body.value = +x; else if (act === "heat") body.value = x; else if (act === "cover") body.open = x === "1"; else if (act === "hours") body.value = [S.pool.hours[0], +x]; }
    if (name === "air" && act === "level") body.value = x;
    if (act === "days") { const d = new Set(S.mower.days); d.has(+x) ? d.delete(+x) : d.add(+x); body.act = "plan"; body.days = [...d]; }
    if (S.demo && name === "vacuum" && act === "start" && SEE.sweep?.size && S.vacuum.state !== "paused") body.rooms = [...SEE.sweep];
    if (await go(body) && name === "vacuum") SEE.sweep = new Set(); draw();
  },
  sweep(v) { const s = SEE.sweep; s.has(v) ? s.delete(v) : s.add(v); draw(); }, blind(v) { const [id, n] = v.split(","); return go({do: "blind", id, shut: +n}); },
  async allblinds(v) { for (const b of SEE.S.blinds) if (b.to !== +v && !await go({do: "blind", id: b.id, shut: +v})) break; }, blindof(v) { SEE.sheet = {kind: "blind", id: v}; draw(); },
  sensors() { SEE.sensors = !SEE.sensors; draw(); }, trywarn: v => go({do: "warning", act: "try", id: v}), seenwarn: v => go({do: "warning", act: "seen", id: v})
});
document.addEventListener("change", e => { if (e.target.matches("[data-mow]") && e.target.value) go({do: "machine", name: "mower", act: "plan", at: e.target.value}); });

// ---- water or smoke: a warning on every page
const warner = document.createElement("section"); warner.id = "warner"; warner.setAttribute("role", "alert"); warner.hidden = true; document.body.append(warner);
HOOKS.push(() => { const S = SEE.S, on = (S?.safety || []).filter(s => s.warn && !s.seen); warner.hidden = !on.length; if (on.length) put(warner, on.map(s => `<div><span><b>${s.kind === "water" ? "Water on the floor" : "Smoke"}: ${esc(rooms().find(r => r.id === s.room)?.name || "")}</b><small>${s.kind === "water" ? "Turn the water off and look what leaks." : "Leave the room, and call for help if it burns."}${S.demo ? " This is only a try in the demo." : ""}</small></span>${button("seenwarn", s.id, "I have seen it", 'class="act"')}</div>`).join("")); });
