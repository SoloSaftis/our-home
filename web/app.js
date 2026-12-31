"use strict";
const $ = s => document.querySelector(s), page = $("#page"), box = $("#box");
const SEE = {in: null, view: "home", floor: null, layer: "light", room: null, sheet: null, note: null, at: "all", show: null, S: null, curves: null, acts: null, folk: null, lost: false};
const ICON = {
  moon: "M20 15A9 9 0 0 1 9 4a8.5 8.5 0 1 0 11 11z", unlocked: "M7 11V8a5 5 0 0 1 10 0M5 11h14v9H5zM12 14v3",
  calendar: "M4 6h16v14H4zM8 3v5M16 3v5M4 11h16M8 15h3", tasks: "m3 7 2 2 4-5M12 7h9M3 16l2 2 4-5M12 16h9",
  arrange: "M4 7h3m4 0h9M4 17h9m4 0h3M7 4h4v6H7zM13 14h4v6h-4z", up: "m5 14 7-7 7 7", down: "m5 10 7 7 7-7",
  empty: "M4 4h16v16H4z", checked: "M4 4h16v16H4zM8 12l3 3 5-6",
  home: "M4 11 12 4l8 7M6 9.5V20h12V9.5", plan: "M4 5h16v14H4zM11 5v6H4M11 15v4M20 12h-5", heat: "M6 5v14M10 5v14M14 5v14M18 5v14M4 8h16M4 16h16", power: "M13 3 6 13h5l-1 8 7-10h-5z", more: "M5 7h14M5 12h14M5 17h14",
  door: "M7 11V8a5 5 0 0 1 10 0v3M5 11h14v9H5zM12 14v3", alarm: "M12 3 5 6v6c0 4.500 3 7.500 7 9 4-1.500 7-4.500 7-9V6z", bulb: "M9 18h6M10 21h4M8 14a6 6 0 1 1 8 0c-.7.700-1 1.300-1 2H9c0-.700-.3-1.300-1-2z", next: "m9 6 6 6-6 6", people: "M9 11a3.500 3.500 0 1 0 0-7 3.500 3.500 0 0 0 0 7zM3 20c0-3.500 2.500-6 6-6s6 2.500 6 6M16 5a3 3 0 0 1 0 6M18 14c2 .8 3 3 3 6", list: "M12 7v5l3 2M4 12a8 8 0 1 0 2.500-5.800M4 4v3.500h3.500", out: "M14 4h5v16h-5M10 8l-4 4 4 4M6 12h9",
  gate2: "M4 5v15M20 5v15M4 9h16M4 17h16M8 9v8M12 9v8M16 9v8", security: "M4 7l12-3 1.500 4.500L6 12zM9 11.500V20M5 20h8M18 6l3-1", media: "M9 18V6l10-2v11M9 18a2.500 2.500 0 1 1-5 0 2.500 2.500 0 0 1 5 0zM19 15a2.500 2.500 0 1 1-5 0 2.500 2.500 0 0 1 5 0z", machines: "M5 4h14v16H5zM8 7h2M12 17a4 4 0 1 0 0-8 4 4 0 0 0 0 8z", play: "M8 5v14l11-7z", pause: "M8 5v14M16 5v14", ahead: "M6 5v14l9-7zM18 5v14", back: "M18 5v14l-9-7zM6 5v14", tv: "M4 6h16v11H4zM9 20h6", speaker: "M7 3h10v18H7zM12 17a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM12 7h.01",
  heart: "M12 20C5 15.500 3 12 3 8.500A4.500 4.500 0 0 1 12 7a4.500 4.500 0 0 1 9 1.500C21 12 19 15.500 12 20z",
  live: "M12 3 4 7.500v9L12 21l8-4.500v-9zM4 7.500l8 4.500 8-4.500M12 12v9", board: "M5 4h14v16H5zM8 9h8M8 13h8M8 17h5", yard: "M12 21v-8M12 13a5 5 0 1 0-4.500-7.200A4 4 0 0 0 8 13zM5 21h14", shows: "M12 3v3M12 18v3M3 12h3M18 12h3M5.600 5.600l2.100 2.100M16.300 16.300l2.100 2.100M18.400 5.600l-2.100 2.100M7.700 16.300l-2.100 2.100M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z",
  car: "M4 16v-4l2-5h12l2 5v4zM4 12h16M7 16v2M17 16v2M7.500 14h.01M16.500 14h.01", roof: "M3 7l18-2M3 11l18-2M5 7v13M19 5.300V20M3 20h18", gate: "M4 20V9l8-5 8 5v11M7 20v-8h10v8M7 14.500h10M7 17h10", sun: "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2", partly: "M8 9a4 4 0 0 1 7-2.600M8 3v1M3 8h1M4.500 4.500l1 1M7 19h10a3.500 3.500 0 0 0 .3-7A5 5 0 0 0 8 11.500 3.800 3.800 0 0 0 7 19z", cloud: "M7 18h10a4 4 0 0 0 .4-8A6 6 0 0 0 6 9.500 4.300 4.300 0 0 0 7 18z", rain: "M7 14h10a3.500 3.500 0 0 0 .3-7A5.500 5.500 0 0 0 7 6.500 3.800 3.800 0 0 0 7 14zM8 17l-1 3M12.500 17l-1 3M17 17l-1 3", drop: "M12 3c4 5 6 7.500 6 11a6 6 0 0 1-12 0c0-3.500 2-6 6-11z"
};
const icon = k => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="${ICON[k]}"/></svg>`;
const deg = v => v == null ? "No reading" : (Math.round(v * 2) / 2 === v ? v : v.toFixed(1)) + "°";
const watts = v => v == null ? "No reading" : v >= 1000 ? (v / 1000).toFixed(1) + " kW" : Math.round(v) + " W";
// Keep the handful of clock formats between the three-second updates.
const clocks = new Map();
function time(t, options = {hour: "2-digit", minute: "2-digit"}, locale = "en-GB") {
  const timeZone = SEE.S?.zone, key = JSON.stringify([locale, timeZone, options]);
  if (!clocks.has(key)) clocks.set(key, new Intl.DateTimeFormat(locale, {timeZone, ...options}));
  return clocks.get(key).format(t * 1000);
}
const localDay = t => time(t, {year: "numeric", month: "2-digit", day: "2-digit"}, "sv-SE");
const rooms = () => SEE.S.floors.flatMap(f => f.rooms.map(r => ({...r, floor: f.name, where: f.id, ...SEE.S.rooms[r.id]})));
const SKY = {Clear: "sun", "Partly cloudy": "partly", Cloudy: "cloud", "Light rain": "rain", Rain: "rain", "Heavy rain": "rain", Snow: "cloud", Sleet: "rain", Hail: "rain", Fog: "cloud", Windy: "cloud", Thunder: "rain", "Unusual weather": "cloud"}, DOOR = {open: "Open", closed: "Closed", opening: "Opening", closing: "Closing"};
const COLOURS = {"#ffe1b8": "Warm white", "#ffb347": "Amber", "#ff7a3c": "Orange", "#ff5a6e": "Rose", "#ff4fb0": "Pink", "#8f5bff": "Violet", "#3f7bff": "Blue"};
const day = d => { const now = localDay(SEE.S.at), n = Math.round((Date.parse(d) - Date.parse(now)) / 864e5); return n === 0 ? "Today" : n === 1 ? "Tomorrow" : n === -1 ? "Yesterday" : time(Date.parse(d) / 1000, {timeZone: "UTC", weekday: "short", day: "numeric", month: "short"}); };
const kwh = v => (v ?? 0).toFixed(1) + " kWh";
const right = k => SEE.S.me.rights.includes(k), lit = r => r.lights.filter(l => SEE.S.lights[l.id].on).length;
const button = (a, v, text, extra = "", key = a + ":" + v) => `<button data-a="${a}" data-v="${esc(v)}" data-k="${esc(key)}" ${extra}>${text}</button>`;
const toggle = (a, v, on, name) => button(a, v, "<i></i>", `class="sw" role="switch" aria-checked="${!!on}" aria-label="${esc(name)}" ${on == null ? "disabled" : ""}`);

async function ask(path, body) {
  const r = await fetch(path, body ? {method: "POST", headers: {"Content-Type": "application/json", "X-Our-Home": "1"}, body: JSON.stringify(body), signal: AbortSignal.timeout(30000)} : {signal: AbortSignal.timeout(10000)}).catch(e => { throw Error(e.name === "TimeoutError" ? "No answer yet. Look again in a moment" : "No contact with the home"); });
  const d = await r.json().catch(() => ({}));
  if (r.status === 401 && path !== "api/sign-in") { SEE.S = null; signIn(); throw Error(""); }
  if (!r.ok) throw Error(d.error || "It did not work");
  return d;
}
function say(t) { if (!t) return; $("#toast").textContent = t; $("#toast").classList.add("on"); clearTimeout(say.t); say.t = setTimeout(() => $("#toast").classList.remove("on"), 3500); }
function put(el, html) { // only what changed, and the button in use keeps its place
  if (el.was === html) return; const k = document.activeElement?.dataset?.k, in_ = el.contains(document.activeElement); el.was = html; el.innerHTML = html; for (const e of el.querySelectorAll("[data-css]")) e.style.cssText = e.dataset.css; // the page's rules allow no styles inside the text
  if (in_ && k) el.querySelector(`[data-k="${CSS.escape(k)}"]`)?.focus({preventScroll: true});
}

// ---- signing in
async function signIn() {
  box.close(); SEE.later = SEE.cam = null; for (const f of HOOKS) f(); document.body.className = "door"; put($("#nav"), "");
  const d = await ask("api/start"); if (d.home === "Willow House") document.body.classList.add("willow"); signIn.key = false;
  const draw = () => put(page, `<section class="card enter"><h1>${esc(d.home)}</h1>${d.demo.length ? `<p class="soft">An invented home with made-up readings. Nothing here is connected to a real house.</p><h2>Come in as</h2><div class="who">${d.demo.map(p => button("demo", p.id, `<b>${esc(p.name)}</b><small>${esc(p.note)}</small>`, 'class="pick"')).join("")}</div>` : ""}
    <form id="in"><h2>${d.demo.length ? "Or sign in" : "Sign in"}</h2>${signIn.key ? `<label>Key<input name="key" autocomplete="off" required></label>` : `<label>Username<input name="user" autocomplete="username" required></label><label>Password<input name="password" type="password" autocomplete="current-password" required></label>`}
    <div class="line"><button class="act">Sign in</button>${button("way", "", signIn.key ? "Use a username" : "Use a key instead", 'type="button" class="plain"')}</div></form></section>`);
  signIn.draw = draw; draw();
}
document.addEventListener("submit", async e => {
  e.preventDefault(); const v = Object.fromEntries(new FormData(e.target));
  try {
    if (e.target.id === "in") { await ask("api/sign-in", v); e.target.reset(); await start(); }
    if (e.target.id === "add") { const d = await ask("api/do", {do: "person", act: "add", name: v.name}); SEE.sheet = {kind: "person", id: d.id}; await people(); sheet(); }
    if (e.target.dataset.list) { const l = e.target.dataset.list, b = {do: "board", list: l, act: "add", text: v.text}; if (v.who) b.who = v.who; if (v.day) b.day = v.day; if (v.time) b.time = v.time; await ask("api/do", b); e.target.reset(); document.activeElement?.blur(); await look(); page.querySelector(`[data-list=${l}] input`)?.focus(); }
    if (e.target.id === "pass") { await ask("api/do", {do: "person", act: "password", id: SEE.sheet.id, ...v}); say("Saved. That person signs in again"); await people(); sheet(); }
  } catch (x) { say(x.message); }
});

// ---- the pages
const head = (t, extra = "") => `<header><h1>${t}</h1>${extra}</header>`;
const row = (a, v, i, t, s = "") => button(a, v, `${icon(i)}<span><b>${t}</b>${s ? `<small>${s}</small>` : ""}</span>${icon("next")}`, 'class="row"');
const warn = () => (SEE.S.alarm === "triggered" ? `<p class="note alarm" role="alert"><b>The alarm has gone off.</b></p>` : "") + (SEE.S.contact === false ? `<p class="note" role="alert">Home Assistant does not answer, so there are no readings now.</p>` : "") + (SEE.lost ? `<p class="note" role="alert">No contact with the home. What you see may be old.</p>` : "") + (SEE.S.allow.change ? "" : `<p class="note">Look only. This home file does not allow changes.</p>`);
const ALARM = {disarmed: "Off", armed_home: "On for the night", armed_away: "On, nobody home", armed_night: "On for the night", armed_vacation: "On, holiday", armed_custom_bypass: "On, in part", arming: "Being set", pending: "Waits for the code", disarming: "Being turned off", triggered: "ALARM"};
const alarmWord = v => v == null ? "No contact" : ALARM[v] || esc(v);
const HEATER = {warming: "Warming", cooling: "Cooling", idle: "Warm enough", off: "Off", on: "On"}, heater = r => HEATER[r.heater] || "No contact";
const silent = r => r.lights.length && r.lights.every(l => SEE.S.lights[l.id].on == null);
const doors = () => { const l = SEE.S.locks; return !l ? null : l.some(k => k.state == null) ? "No contact" : l.every(k => k.state === "locked") ? "Locked" : l.filter(k => k.state !== "locked").map(k => esc(k.name)).join(", ") + " not locked"; };

const wet = S => { const h = S.weather.hours, i = h.findIndex(q => q.rain); return !h.length ? "" : i === 0 && !S.demo && !S.weather.wet ? "Rain is likely this hour" : i === 0 ? "It is raining now" : i > 0 ? "Rain from about " + time(h[i].t) : "Dry for the next hours"; };
const SHEETS = {}, HOOKS = []; // the other files add to these
const PAGES = () => { const S = SEE.S; return [["home", "Home"], ["live", "Live"], ["plan", "Floor plan"], ...(S.cameras || S.bells || S.locks || S.alarm !== undefined || S.gate || (!S.demo && S.garage_door) ? [["security", "Security"]] : []), ...(S.media ? [["media", innerWidth < 1000 ? "Media" : "TV and music"]] : []), ...(S.energy ? [["power", "Energy"]] : [["heat", "Heating"]]), ...(S.energy ? [["heat", "Heating"]] : []), ...(S.pool || S.vacuum || S.mower || S.air || S.blinds || S.safety || (!S.demo && S.appliances) ? [["machines", "Machines"]] : []), ...(S.weather || !S.demo && S.watering?.length ? [["yard", "Outside"]] : []), ...(S.autos !== undefined ? [["autos", "Automations"]] : []), ...(S.shows ? [["shows", "Light shows"]] : []), ...(S.board ? [["board", "Board"]] : [])]; };
function realCar(S) {
  const c = S.car, may = S.allow.change, names = {off: "Off", sun: "Own sun", ready: "Ready by", now: "Now"};
  const limit = d => {
    if (!may || !c.step) return "";
    const v = +(c.limit + d * c.step).toFixed(10);
    return button("limit", d * c.step, d < 0 ? "−" : "+", `aria-label="${d < 0 ? "Less" : "More"}" ${v < c.min || v > c.max ? "disabled" : ""}`);
  };
  return `<h2>${esc(c.name)}</h2><div class="now"><b>${c.battery == null ? "No reading" : Math.round(c.battery) + "%"}</b></div>
    ${c.battery == null ? "" : `<div class="charge"><i data-css="width:${c.battery}%"></i>${c.limit == null ? "" : `<u data-css="left:${c.limit}%"></u>`}</div>`}
    <p>${c.plugged == null ? "Plug state unknown" : c.plugged ? "Plugged in" : "Not plugged in"} · ${watts(c.watts)}</p>
    ${c.mode == null ? "<p>Charging mode unknown</p>" : ""}${!c.modes.length ? "" : `<div class="tabs">${c.modes.map(k => button("carmode", k, names[k], `aria-pressed="${c.mode === k}" ${may ? "" : "disabled"}`)).join("")}</div>`}
    ${c.ready == null ? "" : `<label class="lamp">Ready by<input type="time" data-ready value="${c.ready}" ${may ? "" : "disabled"}></label>`}
    ${c.limit == null ? "" : `<div class="want"><span>Charge up to</span>${limit(-1)}<b>${c.limit}%</b>${limit(1)}</div>`}`;
}
const carBox = S => { if (!S.demo) return realCar(S); const c = S.car, may = S.allow.change, full = c.battery >= c.limit; return `<h2>${esc(c.name)}</h2><div class="now"><b>${c.battery == null ? "No reading" : Math.round(c.battery) + "%"}</b><span>${c.km == null ? "" : "about " + c.km + " km"}</span></div><div class="charge"><i data-css="width:${c.battery ?? 0}%"></i><u data-css="left:${c.limit}%"></u></div><p>${!c.plugged ? "Not plugged in" : c.watts ? `Charging with ${watts(c.watts)}${c.done ? ", ready at about " + time(c.done) : ""}` : full ? "Charged as far as you want" : c.mode === "sun" ? "Waiting for more sun" : c.mode === "ready" ? `Takes what the sun gives, and starts at ${time(c.latest)} at the latest` : "Plugged in, not charging"}</p><div class="tabs">${[["off", "Off"], ["sun", "Own sun"], ["ready", "Ready by"], ["now", "Now"]].map(([k, n]) => button("carmode", k, n, `aria-pressed="${c.mode === k}" ${may ? "" : "disabled"}`)).join("")}</div>${c.mode === "ready" ? `<label class="lamp">Ready by<input type="time" data-ready value="${c.ready}" ${may ? "" : "disabled"}></label>` : ""}<div class="want"><span>Charge up to</span>${may ? button("limit", "-5", "−", `aria-label="Less" ${c.limit <= 50 ? "disabled" : ""}`) : ""}<b>${c.limit}%</b>${may ? button("limit", "5", "+", `aria-label="More" ${c.limit >= 100 ? "disabled" : ""}`) : ""}</div>`; };
const ROOF = {open: "Out", closed: "In", opening: "Going out", closing: "Going in"};
const waterZone = (z, may) => {
  const stamp = t => time(t, {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", second: "2-digit"});
  const state = z.on == null ? "Valve state unknown" : !z.on ? "Closed" : z.since ? "Open since " + stamp(z.since) : "Open, start unknown";
  const plan = z.end ? "Planned end " + stamp(z.end) : z.on ? "End unknown" : z.minutes + " min each time";
  const warning = z.overdue ? "Still open past the planned end. Turn off the tap." : z.warning;
  const start = !z.end && z.on === false && !z.wait;
  return `<div class="zone"><div><b>${esc(z.name)}</b><small>${esc(state)} · ${esc(plan)}</small>
    ${warning ? `<b class="warm" role="alert">${esc(warning)}</b>` : ""}${z.wait ? `<small>${esc(z.wait)}</small>` : ""}</div>
    ${z.moisture == null ? "" : `<div class="soil" title="Moisture in the soil"><i data-css="width:${Math.round(z.moisture)}%"></i></div>`}
    <small class="mm">${z.moisture == null ? "Soil unknown" : Math.round(z.moisture) + "%"}</small>
    ${!may || !z.stop ? "" : start ? button("waterStart", z.id, "Start", 'class="act"') : button("waterStop", z.id, "Stop", 'class="act red"')}</div>`;
};
const roofBox = S => { if (!S.demo) return coverBox("roof", S.sun_roof); const g = S.sun_roof, out = g.state === "open" || g.state === "opening", can = S.allow.change && g.state; return `<h2>${esc(g.name)}</h2><div class="now"><b>${ROOF[g.state] || "No contact"}</b></div>${g.wait ? `<p class="note">${esc(g.wait)}. It stays in until the wind is calmer.</p>` : ""}${can ? button("roof", out ? "" : "1", out ? "Take it in" : "Put it out", `class="act${out ? "" : " quiet"}" ${g.wait && !out ? "disabled" : ""}`) : '<p class="soft">Look only.</p>'}<div class="lamp"><div><b>Moves by itself</b><small>Out in strong sun and in rain, in when it is windy</small></div>${toggle("roofauto", "", can ? g.auto : null, "The sun roof moves by itself")}</div>`; };
const gateBox = S => { if (!S.demo) return coverBox("garage", S.garage_door); const g = S.garage_door, shut = g.state === "closed" || g.state === "closing", can = S.allow.change && S.allow.locks && g.state; return `<h2>${esc(g.name)}</h2><div class="now"><b>${DOOR[g.state] || "No contact"}</b></div>${!can ? '<p class="soft">Look only.</p>' : shut ? SEE.gate ? `<div class="line">${button("gate", "1", "Yes, open it", 'class="act red"')}${button("gatesure", "", "Leave it closed", 'class="act quiet"')}</div>` : button("gatesure", "1", "Open", 'class="act quiet"') : button("gate", "", "Close", 'class="act"')}`; };

// The front page uses only the readings in this person's latest answer.
function warmth(measured, wanted) {
  const angle = t => Math.max(0, Math.min(1, (t - 5) / 30)) * 270;
  const arc = 'cx="20" cy="20" r="16" pathLength="360" transform="rotate(135 20 20)"';
  return `<svg class="dial" viewBox="0 0 40 36" aria-hidden="true">
    <circle ${arc} stroke-dasharray="270 360" class="track"/>
    <circle ${arc} stroke-dasharray="${n2(angle(measured))} 360"/>
    <path d="M20 1V9" transform="rotate(${n2(angle(wanted) - 135)} 20 20)"/>
    <path class="radiator" transform="translate(10 10) scale(.83)" d="${ICON.heat}"/></svg>`;
}
function powerLine(values) {
  const readings = values?.filter(Number.isFinite);
  if (!readings || readings.length < 2) return "";
  const lo = Math.min(...readings), hi = Math.max(...readings);
  let pen = "M", d = "";
  values.forEach((v, i) => {
    if (!Number.isFinite(v)) { pen = "M"; return; }
    d += pen + n2(2 + i * 156 / (values.length - 1)) + " " + (hi === lo ? 14 : n2(25 - (v - lo) * 22 / (hi - lo)));
    pen = "L";
  });
  return `<svg class="trace" viewBox="0 0 160 28" preserveAspectRatio="none" role="img" aria-label="Last three hours, ${watts(lo)} to ${watts(hi)}"><path d="${d}" vector-effect="non-scaling-stroke"/></svg>`;
}
function tileBar(percent) {
  return `<span class="tilebar" aria-hidden="true"><i data-css="width:${n2(Math.min(100, Math.max(0, percent)))}%"></i></span>`;
}
function homeTiles(S, all) {
  const tiles = [];
  function add(id, label, picture, value, detail = "", options = {}) {
    tiles.push({id, label, picture, value, detail, action: "sheet", target: id, ...options});
  }
  const view = target => ({action: "view", target});
  const w = S.weather;
  if (w) {
    const sky = SKY[w.word] || "cloud", dark = w.sun && daylight(S) < .5;
    const hills = `<svg class="hills" viewBox="0 0 180 36" preserveAspectRatio="none" aria-hidden="true">
      <path d="M0 12Q48 2 98 18T180 6V36H0Z"/><path d="M0 26Q39 30 94 16T180 20V36H0Z"/></svg>`;
    add("weather", "Weather", icon(dark && sky === "sun" ? "moon" : sky) + hills,
      `${w.temp == null ? "No reading" : Math.round(w.temp) + "°"} ${esc(w.word.toLowerCase())}`, wet(S),
      {...view("yard"), tone: dark ? "dusk" : sky === "sun" ? "clear" : "overcast", wide: true});
  }
  const lights = Object.values(S.lights), on = lights.filter(l => l.on).length, missing = lights.some(l => l.on == null);
  if (lights.length) add("lights", "Lights", icon("bulb"), on ? on + " on" : missing ? "No contact" : "All off",
    on && missing ? "Some have no contact" : "", {...view("plan"), tone: on ? "glow" : "",
      extra: on && S.allow.change && !SEE.lost && S.contact !== false ?
        button("alloff", "", "Turn all lights off", 'class="lightsOff"') : ""});

  // Compare the same rooms on both sides of the dial, even if a sensor is silent.
  const heated = all.filter(r => r.heating), pairs = heated.filter(r => r.temp != null && r.want != null);
  if (heated.length) {
    const mean = key => pairs.reduce((sum, r) => sum + r[key], 0) / pairs.length;
    const temp = pairs.length ? mean("temp") : null, want = pairs.length ? mean("want") : null;
    add("heat", "Heating", pairs.length ? warmth(temp, want) : icon("heat"), deg(temp) + (pairs.length > 1 ? " average" : ""),
      pairs.length ? `Wanted ${deg(want)} · ${pairs.length === 1 ? esc(pairs[0].name) : pairs.length + " rooms"}` : "No temperature to compare",
      {...view("heat"), tone: pairs.some(r => r.warming) ? "heating" : "", wide: true});
  }
  const e = S.energy;
  if (e) {
    const share = e.solar != null && e.now > 0 ? Math.min(100, Math.round(100 * e.solar / e.now)) : null;
    const sun = share == null ? (e.now === 0 ? "No power in use" : "Sun share unknown") :
      `<svg class="sunShare" viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="4" pathLength="100" stroke-dasharray="${share} 100"/></svg>${share}% from the sun`;
    add("power", "Power now", icon("power"), watts(e.now), "solar" in e ? sun : "Used now",
      {...view("power"), wide: true, graph: powerLine(e.recent)});
  }
  if (S.locks?.length) {
    const unknown = S.locks.filter(k => !k.state), loose = S.locks.filter(k => k.state && k.state !== "locked");
    add("doors", "Doors", icon(loose.length ? "unlocked" : "door"),
      loose.length ? loose.length + " not locked" : unknown.length ? "No contact" : "Locked",
      [...loose.map(k => esc(k.name)), ...unknown.map(k => esc(k.name) + " · no contact")].join(", "),
      {tone: loose.length || unknown.length ? "attention" : "calm"});
  }
  if (S.alarm !== undefined) {
    const calm = S.alarm === "disarmed" || S.alarm?.startsWith("armed_");
    add("alarm", "Alarm", icon("alarm"), alarmWord(S.alarm), "", {tone: calm ? "calm" : "attention"});
  }
  const c = S.car;
  if (c) add("car", "Car", icon("car"), c.battery == null ? "No reading" : Math.round(c.battery) + "%",
    c.watts ? "Charging · " + watts(c.watts) : c.plugged == null ? "Plug state unknown" : c.plugged ? "Plugged in" : "Unplugged",
    {graph: c.battery == null ? "" : tileBar(c.battery)});
  const m = S.appliances?.find(a => a.id === "washer");
  if (m) add("washer", "Washing machine", icon("machines"),
    m.end ? until(m.end) : S.demo ? "Off" : ({running: "Running", done: "Done", idle: "Idle"})[m.status] || "No reading",
    m.end ? "Ready at " + time(m.end) : m.last ? "Finished " + atDay(m.last) : "", {...view("machines"), tone: m.end ? "washing" : ""});
  const players = S.media?.players || [], p = players.find(q => q.playing && q.now) || players.find(q => q.playing) || players.find(q => q.now) || players[0];
  if (p) {
    const music = p.playing || p.now || p.tv?.on, [title, artist] = p.now || p.tv?.on ? what(p) : [];
    add("media", "TV and music", music && S.demo ? art(p) : icon("media"),
      music ? esc(title || "Playing") : p.playing == null ? "No contact" : "Nothing playing",
      music ? esc([p.playing === false && "Paused", artist, p.name].filter(Boolean).join(" · ")) : "",
      {action: "toplayer", target: p.id, wide: true});
  }
  const b = S.board, has = k => b?.[k] && (!b.lists || b.lists.includes(k));
  function board(id, label, picture, value, detail, graph = "") {
    const warning = b.options?.[id]?.warning;
    add(id, label, icon(picture), warning ? "No reading" : value, warning ? esc(warning) : detail,
      {...view("board"), graph: warning ? "" : graph, wide: id === "dates"});
  }
  if (has("tasks")) {
    const left = b.tasks.filter(t => !t.done), t = left[0];
    board("tasks", "Tasks", "tasks", t ? left.length + " to do" : "All done",
      t ? esc([t.text, t.who, t.day && day(t.day)].filter(Boolean).join(" · ")) : "",
      b.tasks.length ? tileBar(100 * (1 - left.length / b.tasks.length)) : "");
  }
  if (has("dates")) {
    const today = localDay(S.at);
    const now = time(S.at);
    const d = b.dates.find(d => d.day > today || d.day === today && (!d.time || d.time >= now));
    board("dates", "Next event", "calendar", d ? day(d.day) + (d.time ? " · " + esc(d.time) : "") : "Nothing planned", d ? esc(d.text) : "");
  }
  if (has("shopping")) {
    const left = b.shopping.filter(t => !t.done);
    board("shopping", "Shopping", "board", left.length ? left.length + " to buy" : "Nothing to buy", esc(left.map(t => t.text).join(", ")));
  }
  if (S.garage_door) add("garage", "Garage door", icon("gate"), DOOR[S.garage_door.state] || "No contact", "",
    {tone: S.garage_door.state === "closed" ? "calm" : "attention"});
  if (S.sun_roof) add("roof", "Sun roof", icon("roof"), ROOF[S.sun_roof.state] || "No contact", esc(S.sun_roof.wait));
  return tiles;
}

// Save tile names only. A saved choice can never add a tile to the current answer.
const tileSettings = new Map();
function tileOrder(tiles) {
  const S = SEE.S, key = "tiles:" + JSON.stringify([S.home, S.demo, S.me.seat, S.me.name]);
  if (!tileSettings.has(key)) {
    let saved;
    try { saved = JSON.parse(localStorage.getItem(key)); } catch {}
    const list = a => Array.isArray(a) ? a.filter(v => typeof v === "string") : [];
    tileSettings.set(key, {order: [...new Set(list(saved?.order))], hidden: list(saved?.hidden)});
  }
  const settings = tileSettings.get(key), {order, hidden} = settings;
  const rank = id => order.includes(id) ? order.indexOf(id) : order.length;
  tiles.sort((a, b) => rank(a.id) - rank(b.id));
  return {tiles, key, settings, shown: tiles.filter(t => !hidden.includes(t.id))};
}

// Keep reading and tab order identical. Leave two pairs instead of a last row of one.
function tileRows(shown, width) {
  const three = width >= 540 && width < 1000 || width >= 1280;
  const rows = [], items = shown.slice();
  if (items.length === 1 || !three && items.length % 2) items.push({id: "choose"});
  while (items.length) rows.push(items.splice(0, three && items.length !== 4 ? 3 : 2));
  return rows;
}
function tilePanel(all) {
  const {tiles, shown} = tileOrder(homeTiles(SEE.S, all));
  if (!tiles.length) return "";
  const rows = tileRows(shown, innerWidth);
  const choose = inRow => button("sheet", "tiles", icon("arrange") + "Choose tiles",
    inRow ? 'class="tile choose"' : 'class="choose"');
  function tile(t) {
    if (t.id === "choose") return choose(true);
    const face = `<span class="tileTitle"><span aria-hidden="true">${t.picture}</span>${t.label}</span>
      <b>${t.value}</b>${t.graph || ""}${t.detail ? `<small>${t.detail}</small>` : ""}`;
    return `<div class="tile ${t.id} ${t.tone || ""}${t.wide ? " wide" : ""}">
      ${button(t.action, t.target, face, 'class="tileFace"', "tile-" + t.id)}${t.extra || ""}</div>`;
  }
  return `<div class="tiles">${rows.map(row => `<div class="tileRow">${row.map(tile).join("")}</div>`).join("")}</div>` +
    (rows.at(-1)?.at(-1).id === "choose" ? "" : choose(false));
}
SHEETS.tiles = () => {
  const {tiles, settings} = tileOrder(homeTiles(SEE.S, rooms()));
  const move = (t, up, edge) => button(up ? "tileUp" : "tileDown", t.id, icon(up ? "up" : "down"),
    `aria-label="Move ${t.label} ${up ? "up" : "down"}" aria-disabled="${edge}" ${edge ? 'tabindex="-1"' : ""}`);
  const rows = tiles.map((t, i) => {
    const show = !settings.hidden.includes(t.id);
    return `<div class="tileOption">${button("tileShow", t.id, icon(show ? "checked" : "empty") + t.label,
      `role="checkbox" aria-checked="${show}"`)}${move(t, true, i === 0)}${move(t, false, i === tiles.length - 1)}</div>`;
  });
  return ["Choose tiles", `<div class="tileEditor"><p>Tick the tiles to show. Use the arrows to change their order.</p>
    ${rows.join("")}${button("tileReset", "", "Restore original tiles", 'class="plain"')}<small role="status"></small></div>`];
};
function editTiles(id, step) {
  const {tiles, key, settings} = tileOrder(homeTiles(SEE.S, rooms()));
  const i = tiles.findIndex(t => t.id === id);
  let message;
  if (!id) {
    settings.order = []; settings.hidden = [];
    message = "Original tiles restored.";
  } else if (i < 0) return;
  else if (!step) {
    const shown = !settings.hidden.includes(id);
    settings.hidden = shown ? [...settings.hidden, id] : settings.hidden.filter(k => k !== id);
    message = tiles[i].label + (shown ? " hidden." : " shown.");
  } else {
    if (!tiles[i + step]) return;
    const order = tiles.map(t => t.id);
    [order[i], order[i + step]] = [order[i + step], id];
    settings.order = order;
    message = `${tiles[i].label} moved to ${i + step + 1} of ${tiles.length}.`;
  }
  try { localStorage.setItem(key, JSON.stringify(settings)); }
  catch { message += " This browser could not save the change."; }
  draw();
  const status = box.querySelector(".tileEditor [role=status]");
  if (status) status.textContent = message;
  document.activeElement?.scrollIntoView({block: "nearest"});
}

const VIEW = {
  home() {
    const S = SEE.S, all = rooms(), h = +time(S.at, {hour: "2-digit", hourCycle: "h23"}), warming = all.filter(r => r.warming), open = all.filter(r => r.open.length);
    return `<div class="split"><div class="side">${head(`Good ${h < 5 ? "night" : h < 12 ? "morning" : h < 18 ? "afternoon" : "evening"}, ${esc(S.me.name)}`, `<div class="clock">${time(S.at)}</div><div class="soft">${time(S.at, {weekday: "long", day: "numeric", month: "long"})}</div>`)}${warn()}
      ${tilePanel(all)}
      ${open.length ? `<p class="note">Open now: ${open.flatMap(r => r.open.map(o => esc(r.name) + ", " + esc(o).toLowerCase())).join("; ")}</p>` : ""}
      ${S.floors.map(f => `<h2>${esc(f.name)}</h2><div class="card list">${f.rooms.map(r => { const q = S.rooms[r.id], n = lit(r); return `<div class="room">${button("room", r.id, `<span><b>${esc(r.name)}${q.here ? '<i class="here" title="Somebody is there"></i>' : ""}</b><small>${r.lights.length ? n ? n === r.lights.length ? "Lights on" : n + " of " + r.lights.length + " on" : silent(r) ? "No contact" : "Lights off" : ""}</small></span><em class="${q.warming ? "warm" : ""}">${f.outside && q.temp == null ? "" : deg(q.temp)}</em>`, 'class="name"')}${r.lights.length ? toggle("lights", r.id, r.lights.every(l => S.lights[l.id].on == null) ? null : n > 0, "Lights, " + r.name) : ""}</div>`; }).join("")}</div>`).join("")}
      ${warming.length ? `<h2>Warming</h2><div class="card groups">${S.floors.map(f => [f, warming.filter(r => r.floor === f.name)]).filter(q => q[1].length).map(([f, l]) => `<div><span class="soft">${esc(f.name)}</span><div class="chips">${l.map(r => button("room", r.id, esc(r.name), 'class="chip"')).join("")}</div></div>`).join("")}</div>` : ""}
    </div><div class="plans">${LIVE.works ? '<figure class="peep"><div class="stage" data-stage></div></figure>' : ""}${S.floors.map(f => `<figure><figcaption>${esc(f.name)}</figcaption>${drawFloor(f, S, "light", true)}</figure>`).join("")}</div></div>`;
  },
  plan() {
    const S = SEE.S, f = S.floors.find(f => f.id === SEE.floor) || S.floors[0], n = f.rooms.reduce((n, r) => n + lit(r), 0);
    return head("Floor plan") + warn() + `<div class="bar"><div class="tabs">${S.floors.map(q => button("floor", q.id, esc(q.name), `aria-pressed="${q === f}"`)).join("")}</div><div class="tabs">${[["light", "Light"], ["temp", "Temperature"], ["hum", "Humidity"]].map(([k, t]) => button("layer", k, t, `aria-pressed="${SEE.layer === k}"`)).join("")}</div>${n && S.allow.change ? button("alloff", f.id, `${icon("bulb")}Turn off lights`, 'class="act quiet"') : ""}</div><div class="big">${drawFloor(f, S, SEE.layer, true)}</div><p class="soft">Press a room to see its lamps and heating.</p>`;
  },
  heat() {
    const S = SEE.S, all = rooms().filter(r => r.heating), may = right("heating") && S.allow.change;
    return head("Heating") + warn() + `<div class="cards c${[4, 3, 5, 2].find(c => all.length % c === 0) || 3}">${all.map(r => `<section class="card heat"><h2>${esc(r.name)}</h2><small class="soft">${esc(r.floor)}</small><div class="now"><b class="${r.warming ? "warm" : ""}">${deg(r.temp)}</b><span>${heater(r)}</span></div>${curve(r)}<div class="want"><span>Wanted</span>${may ? button("heat", r.id + "," + -.5, "−", `aria-label="Colder, ${esc(r.name)}" ${r.want == null || r.want <= r.heating.min ? "disabled" : ""}`) : ""}<b>${deg(r.want)}</b>${may ? button("heat", r.id + "," + .5, "+", `aria-label="Warmer, ${esc(r.name)}" ${r.want == null || r.want >= r.heating.max ? "disabled" : ""}`) : ""}</div>${heatPlan(r, may)}</section>`).join("")}</div>`;
  },
  live() {
    const S = SEE.S; if (!LIVE.works) return head("Live") + "<p>This browser cannot draw in three dimensions. The floor plan shows the same rooms.</p>";
    if (!whole(S) && SEE.at === "all") SEE.at = inner(S)[0]?.id || "all"; const all = rooms(), walking = SEE.at === "in"; if (!all.some(r => r.id === SEE.in)) SEE.in = (all.find(r => r.kind === "living") || all[0]).id;
    const tabs = [...(whole(S) ? [["all", S.floors.some(f => f.outside) ? "Property" : "House"]] : []), ...S.floors.filter(f => !f.outside).map(f => [f.id, f.name]), ["in", "Step inside"]], may = S.allow.change;
    const spots = all.flatMap(r => r.lights.map(l => button("light", l.id, "<i></i>", `class="bulb" data-lamp="${l.id}" aria-label="${esc(l.name)}, ${esc(r.name)}" title="${esc(l.name)}" aria-pressed="${!!S.lights[l.id].on}" ${may && S.lights[l.id].on != null ? "" : "disabled"} hidden`))).join("");
    const things = !walking ? "" : [S.garage_door && ["sheet", "garage", "garage", S.garage_door.name], S.car && ["sheet", "car", "car", S.car.name], S.sun_roof && ["sheet", "roof", "roof", S.sun_roof.name], inner(S).length > 1 && ["stairs", "", "stairs", "Stairs"], S.gate && ["sheet", "gate", "gate", S.gate.name], S.car && S.energy && ["view", "power", "charger", "Charger"], S.pool && ["sheet", "pool", "pool", "Pool"], S.mower && ["sheet", "mower", "mower", S.mower.name], S.vacuum && ["sheet", "vacuum", "vacuum", S.vacuum.name], ...(S.blinds || []).map(b => ["blindof", b.id, b.id, b.name]), ...(S.media ? S.media.players.map(p => ["toplayer", p.id, p.id, p.name]) : []), ...(S.cameras || []).map(c => ["opencam", c.id, c.id, "Camera, " + c.name.toLowerCase()]), ...(S.cameras ? S.bells || [] : []).map(b => ["opencam", b.id, b.id, b.name])].filter(Boolean).map(([a, v, k, n]) => button(a, v, esc(n), `class="label thing" data-thing="${k}" hidden`)).join("");
    return head("Live") + warn() + `<div class="bar"><div class="tabs">${tabs.map(([k, n]) => button("at", k, esc(n), `aria-pressed="${SEE.at === k}"`)).join("")}</div><div class="tabs">${[["now", "Now"], ["morning", "Morning"], ["noon", "Midday"], ["evening", "Evening"], ["night", "Night"]].map(([k, n]) => button("hour", k, n, `aria-pressed="${LIVE.hour === k}"`)).join("")}</div></div>
      ${walking ? `<div class="chips row1" role="group" aria-label="Rooms">${all.map(r => button("goto", r.id, esc(r.name), `class="chip" aria-pressed="${SEE.in === r.id}"`)).join("")}</div>` : ""}
      <div class="stage big3${walking ? " walk" : ""}" data-stage><div class="labels">${walking ? "" : S.floors.filter(f => !f.outside).flatMap(f => f.rooms).map(r => `<span class="label" data-v="${r.id}" hidden><b>${esc(r.name)}</b> ${S.rooms[r.id].temp == null ? "" : deg(S.rooms[r.id].temp)}</span>`).join("")}${spots}${things}</div>${walking ? '<div class="pad" data-pad aria-hidden="true"><i></i></div>' : ""}<div class="knobs">${walking ? button("room", SEE.in, "Lights") : ""}${button("zoom", ".8", "+", `aria-label="${walking ? "Forwards" : "Closer"}"`)}${button("zoom", "1.25", "−", `aria-label="${walking ? "Backwards" : "Further away"}"`)}${walking ? "" : button("turn", "", "Reset", "")}${LIVE.fine?.able === false ? "" : button("photo", "", "Photo", `title="Draws this view slowly and finely"`)}</div><div class="fine" role="status" hidden><i><b></b></i><span></span>${button("savephoto", "", "Save picture", "hidden")}</div></div>
      <p class="soft">${walking ? "Drag to look around. Press the floor to walk there, or use the wheel, the arrows or W, A, S and D. Press a lamp to turn it on or off." : "Drag to turn, use two fingers or the wheel to go closer. Press a room to open it."} ${LIVE.hour === "now" ? "The light follows the sun and the weather." : "Another time of day, only to look at."}</p><div class="picks"><span id="qual">Picture quality</span><div class="tabs" role="group" aria-labelledby="qual">${[["auto", "Automatic"], ["high", "High"], ["light", "Light"]].map(([k, n]) => button("quality", k, n, `aria-pressed="${LIVE.level === k}"`)).join("")}</div></div>`;
  },
  yard() {
    const S = SEE.S, w = S.weather, g = S.garage_door, may = S.allow.change;
    return head("Outside") + warn() + (w ? `<section class="card weather"><div class="wnow">${icon(SKY[w.word])}<b>${Math.round(w.temp)}°</b><span><b>${w.word}</b><small>${w.wind == null ? "" : `Wind ${w.wind} m/s`}${w.rain ? `, ${w.rain} mm an hour` : ""}</small><small>Sun ${time(w.sun.up)} to ${time(w.sun.down)}</small></span></div>
      <div class="hours">${w.hours.map((h, i) => `<div><small>${i ? time(h.t) : "Now"}</small>${icon(SKY[h.word])}<b>${Math.round(h.temp)}°</b><small>${h.rain ? h.rain + " mm" : "&nbsp;"}</small></div>`).join("")}</div></section>
      <section class="card list days">${w.days.map(d => `<div class="row"><span><b>${day(d.day)}</b></span><span class="what">${icon(SKY[d.word])}<small>${d.word}</small></span><small class="mm">${d.rain ? d.rain + " mm" : ""}</small><span class="deg">${Math.round(d.high)}° <i>${Math.round(d.low)}°</i></span></div>`).join("")}</section>` : "")
      + (S.watering?.length ? `<h2>Watering</h2>${S.watering_wait ? `<p class="note">${esc(S.watering_wait)}. The garden gets its water for free.</p>` : ""}<section class="card list">${S.watering.map(z => !S.demo ? waterZone(z, may) : `<div class="zone"><div><b>${esc(z.name)}</b><small>${z.on ? `Watering, ${Math.ceil(z.left / 60)} min left` : z.last ? "Watered at " + time(z.last) : z.minutes + " min each time"}</small></div><div class="soil" title="Moisture in the soil"><i data-css="width:${Math.round(z.moisture ?? 0)}%"></i></div><small class="mm">${z.moisture == null ? "No reading" : Math.round(z.moisture) + "%"}</small>${toggle("water", z.id, may ? z.on : null, "Watering, " + z.name)}</div>`).join("")}</section><p class="soft">${S.demo ? "One place at a time, so that the pressure is good." : may ? "Check the tap after stopping." : "Look only."} The bar shows how moist the soil is.</p>` : "")
      + (S.sun_roof ? `<h2>${esc(rooms().find(r => r.id === S.sun_roof.room)?.name || "Outside")}</h2><section class="card">${roofBox(S)}</section>` : "")
      + (g || S.car ? `<h2>Garage</h2><div class="cards c2">${g ? `<section class="card">${gateBox(S)}</section>` : ""}${S.car ? `<section class="card">${carBox(S)}</section>` : ""}</div>` : "");
  },
  board() {
    const S = SEE.S, b = S.board, may = S.allow.change; if (!b) return head("Family board") + "<p>Ask the owner if you want to use the board.</p>";
    const has = l => !b.lists || b.lists.includes(l);
    const can = (l, act) => may && (!b.options || b.options[l][act]);
    const line = (l, t, s) => `<div class="item ${t.done ? "done" : ""}">${l === "dates" ? "" : button("tick", l + "," + t.id, "<i></i>", `class="tick" role="checkbox" aria-checked="${t.done}" aria-label="${esc(t.text)}" ${can(l, "tick") && !t.fixed ? "" : "disabled"}`)}<span><b>${esc(t.text)}</b>${s ? `<small>${s}</small>` : ""}${t.fixed ? "<small>Look only</small>" : ""}</span>${can(l, "remove") && !t.fixed ? button("drop", l + "," + t.id, "Remove", `class="plain" aria-label="Remove ${esc(t.text)}"`) : ""}</div>`;
    const form = (l, n, more = "") => can(l, "add") ? `<form class="note2" data-list="${l}"><input name="text" maxlength="80" required placeholder="${n}" aria-label="${n}">${more}<button class="act quiet">Add</button></form>` : "";
    const list = (l, empty, detail) => {
      const w = b.options?.[l].warning;
      return (w ? `<p>${esc(w)}</p>` : "") + (b[l].map(t => line(l, t, detail(t))).join("") || (w ? "" : `<p>${empty}</p>`));
    };
    const names = b.names?.length && !b.options.tasks.warning ? `<select name="who" aria-label="Who will do it"><option value="">Anyone</option>${b.names.map(n => `<option>${esc(n)}</option>`).join("")}</select>` : "";
    const people = b.people?.map(p => `<p><b>${esc(p.name)}</b> · ${p.home == null ? "No reading" : p.home ? "Home" : "Not home"}</p>`).join("") || "";
    const when = t => day(t.day) + (t.time ? " at " + esc(t.time) : t.end ? ", all day" : "") + (t.end && t.end !== t.day ? " to " + day(t.end) : "") + (t.until ? (t.end === t.day ? " to " : " at ") + esc(t.until) : "");
    return head("Family board") + warn() + people + `<div class="cards c3 boards">
      ${has("tasks") ? `<section class="card"><h2>To do</h2>${list("tasks", "Nothing to do.", t => [t.who && esc(t.who), t.day && day(t.day)].filter(Boolean).join(", "))}${form("tasks", "New task", names + (can("tasks", "due") ? '<input type="date" name="day" aria-label="Day, if it has one">' : ""))}</section>` : ""}
      ${has("shopping") ? `<section class="card"><h2>Shopping</h2>${list("shopping", "Nothing to buy.", () => "")}${form("shopping", "Something to buy")}</section>` : ""}
      ${has("dates") ? `<section class="card"><h2>Dates</h2>${b.options ? "<small>Next 90 days. Remove dates in your calendar.</small>" : ""}${list("dates", "No dates yet.", when)}${form("dates", "What happens", '<input type="date" name="day" required aria-label="Day"><input type="time" name="time" aria-label="Time, if it has one">' + (b.options ? "<small>One hour, or all day without a time.</small>" : ""))}</section>` : ""}</div>`;
  },
  shows() {
    const S = SEE.S, l = rooms().filter(r => S.shows?.rooms ? S.shows.rooms.includes(r.id) : r.lights.some(l => l.color)), r = l.find(r => r.id === SEE.show) || l[0]; if (!r || !S.shows) return head("Light shows") + "<p>None of your rooms has lamps with colour.</p>"; const on = S.shows.on[r.id];
    const duration = S.demo ? "" : `<h3>Duration</h3><div class="chips">${[5, 15, 30, 60, 120, 240].map(m => button("duration", m, m < 60 ? m + " min" : m / 60 + " h", `class="chip" aria-pressed="${m === (SEE.minutes || 30)}"`)).join("")}</div>
      ${on ? `<p>Ends at ${time(on.until)}</p>` : ""}${S.shows.notes[r.id] ? `<p class="note">${esc(S.shows.notes[r.id])}</p>` : ""}`;
    return head("Light shows") + warn() + `<h3>Where</h3><div class="chips">${l.map(q => button("showroom", q.id, esc(q.name) + (S.shows.on[q.id] ? '<i class="dot"></i>' : ""), `class="chip" aria-pressed="${q === r}"`)).join("")}</div>${duration}<h3>${on ? esc(S.shows.list.find(q => q.id === on.id).name) + " is running in " + esc(r.name) : "Choose a show for " + esc(r.name)}</h3><div class="showlist">${S.shows.list.map(q => button("show", r.id + "," + q.id, `<i class="strip" data-css="background:linear-gradient(100deg,${SHOWS.strip(q.id).map(SHOWS.css).join(",")})"></i><b>${esc(q.name)}</b>`, `class="show" aria-pressed="${on?.id === q.id}" ${S.allow.change ? "" : "disabled"}`)).join("")}</div>${on && S.allow.change ? `<div class="line">${button("show", r.id + ",", "Stop", 'class="act quiet"')}${LIVE.works ? button("seelive", r.id, "See it in Live", 'class="act"') : ""}</div>` : ""}<p class="soft">When a show stops, the lamps go back to how they were.</p>`;
  },
  acts() {
    const l = SEE.acts; let day = "";
    return head("Activity") + (!l ? "" : l.length ? `<div class="card list">${l.map(e => { const d = time(e.t, {weekday: "long", day: "numeric", month: "long"}), h = d === day ? "" : `<h3>${d}</h3>`; day = d; const r = rooms().find(r => r.id === e.room); return h + `<div class="ev"><time>${time(e.t)}</time><span><b>${esc(e.text)}</b>${r ? `<small>${esc(r.name)}</small>` : ""}</span></div>`; }).join("")}</div>` : "<p>Nothing has happened yet.</p>");
  },
  folk() {
    const d = SEE.folk; return head("People") + (d ? `<div class="card list">${d.people.map(p => row("person", p.id, "people", esc(p.name), p.owner ? "Owner, sees everything" : p.rooms.length ? `${p.rooms.length} ${p.rooms.length === 1 ? "room" : "rooms"}, ${p.user ? "username" : p.key ? "key" : "no way in yet"}` : "No rooms yet")).join("")}</div><form id="add" class="line"><label>New person<input name="name" maxlength="40" required></label><button class="act">Add</button></form>` : "");
  },
  more() {
    const S = SEE.S; return head("More") + `<div class="card list">${PAGES().slice(4).map(([k, n]) => `<div class="phone">${row("view", k, k, n)}</div>`).join("")}${right("activity") ? row("view", "acts", "list", "Activity", "What has happened in the home") : ""}${S.me.owner ? row("view", "folk", "people", "People", "Who may come in, and what they see") : ""}${row("sheet", "about", "home", "About this home", "What this is, and what it is not")}${S.board?.sharing !== undefined && S.allow.change ? row("share", S.board.sharing ? "off" : "on", "people", S.board.sharing ? "Stop sharing my status" : "Share my status", "Show Home or Not home on the family board until restart") : ""}${row("out", "", "out", "Sign out", "Signed in as " + esc(S.me.name))}</div>`;
  }
};
const hoursNow = (e, S, grid = false) => {
    const sun = S.demo && e.hours_solar, made = i => sun?.[i] == null ? 0 : Math.max(0, sun[i] - e.hours_sold[i]), sold = i => e.hours_sold?.[i] || 0, W = 720, H = 230, bw = W / 24, hNow = +time(S.at, {hour: "2-digit", hourCycle: "h23"}), step = v => [.5, 1, 2, 3, 4, 5, 6, 8, 10, 15, 20].find(q => q >= v) || Math.ceil(v), top = step(Math.max(.4, ...e.hours.map(v => v || 0))), low = sun || grid ? step(Math.max(.4, ...e.hours_sold.map(v => v || 0))) : 0, y = v => 8 + (top - v) / (top + low) * (H - 16), bar = (i, from, to, c, t) => to - from < .004 ? "" : `<rect x="${n2(41 + i * bw + 3)}" y="${n2(y(to))}" width="${n2(bw - 6)}" height="${n2(y(from) - y(to))}" rx="2" class="${c}${i === hNow ? " part" : ""}"><title>${String(i).padStart(2, "0")}:00, ${t}: ${(to - from).toFixed(2)} kWh</title></rect>`;
    return `<section class="card"><h2>${grid ? "Grid" : "Hour by hour today"}</h2><svg class="bars" viewBox="0 0 ${W + 44} ${H + 28}" role="img" aria-label="Electricity for each hour today">${[top, top / 2, 0, ...(low ? [-low] : [])].map(q => `<path d="M40 ${n2(y(q))}H${W + 40}" class="line${q ? "" : " zero"}"/><text x="34" y="${n2(y(q) + 4)}" text-anchor="end">${Math.abs(q)}</text>`).join("")}${e.hours.map((v, i) => (v == null ? "" : grid ? bar(i, 0, v, "buy", "bought") + bar(i, -sold(i), 0, "sell", "sold") : sun ? bar(i, 0, Math.min(v, made(i)), "own", "own sun") + bar(i, Math.min(v, made(i)), v, "buy", "bought") + bar(i, -sold(i), 0, "sell", "sold") : bar(i, 0, v, "own", "used")) + (i % 3 ? "" : `<text x="${n2(41 + i * bw + bw / 2)}" y="${H + 20}" text-anchor="middle">${String(i).padStart(2, "0")}</text>`)).join("")}</svg>${sun || grid ? `<div class="key2">${sun ? '<span class="own">Own sun, used here</span>' : ""}<span class="buy">Bought</span><span class="sell">Sold, below the line</span></div>` : ""}<p class="soft">kWh for each hour. The lighter bar is the hour we are in.${e.price == null ? "" : ` The cost is an estimate at ${esc(e.currency)}${e.price} for each kWh, without fixed fees.`}</p></section>`;
  };
function curve(r) {
  const c = SEE.curves, v = c?.rooms[r.id], ok = v?.filter(x => x != null) || []; if (ok.length < 2) return `<div class="curve soft">The curve begins when there are readings</div>`;
  const lo = Math.floor(Math.min(...ok)), hi = Math.max(lo + 2, Math.ceil(Math.max(...ok))), W = 300, H = 80, t0 = c.t[0], t1 = c.t.at(-1); let d = "", pen = "M";
  v.forEach((x, i) => { if (x == null) { pen = "M"; return; } d += pen + n2(30 + (c.t[i] - t0) / (t1 - t0) * (W - 34)) + " " + n2(6 + (hi - x) / (hi - lo) * (H - 12)); pen = "L"; });
  return `<svg class="curve" viewBox="0 0 ${W} ${H + 16}" role="img" aria-label="${esc(r.name)} the last 24 hours, from ${deg(Math.min(...ok))} to ${deg(Math.max(...ok))}"><path class="line" d="M30 6H${W - 4}M30 ${H - 6}H${W - 4}"/><text x="25" y="10" text-anchor="end">${hi}°</text><text x="25" y="${H - 2}" text-anchor="end">${lo}°</text><path class="t" d="${d}"/><text x="30" y="${H + 14}">${time(t0)}</text><text x="${W - 4}" y="${H + 14}" text-anchor="end">Now</text></svg>`;
}

// ---- the box on top of the page
function sheet() {
  const q = SEE.sheet, S = SEE.S; if (!q || !S) { if (box.open) box.close(); return; }
  if (q.kind === "week" && box.querySelector("input:focus")) return;
  // The owner may have removed access while a tile was open.
  if ((q.kind === "doors" && !S.locks?.length) || (q.kind === "alarm" && S.alarm === undefined) ||
      (q.kind === "garage" && !S.garage_door) || (q.kind === "roof" && !S.sun_roof) ||
      (q.kind === "car" && !S.car)) return shut();
  let t = "", h = ""; const ok = S.allow.change;
  if (q.kind === "room") {
    const r = rooms().find(r => r.id === q.id); if (!r) return; t = esc(r.name);
    h = `<p class="soft">${[esc(r.floor), r.temp == null ? "" : deg(r.temp), r.hum == null ? "" : Math.round(r.hum) + "% humidity", ...r.open.map(o => esc(o) + " open")].filter(Boolean).join(" · ")}</p>` + r.lights.map(l => { const v = S.lights[l.id]; return `<div class="lamp"><div><b>${esc(l.name)}</b><small>${v.on == null ? "No contact" : v.on ? l.dim ? v.bri + "%" : "On" : "Off"}</small></div>${toggle("light", l.id, ok ? v.on : null, l.name)}${l.dim && v.on && ok ? `<input type="range" min="1" max="100" value="${v.bri}" data-a="bri" data-v="${l.id}" data-k="bri${l.id}" aria-label="Brightness, ${esc(l.name)}">` : ""}${l.color && v.on && ok ? `<div class="dots">${Object.entries(COLOURS).map(([c, n]) => button("colour", l.id + "," + c, "", `data-css="--c:${c}" aria-label="${n}, ${esc(l.name)}" aria-pressed="${!S.shows?.on[r.id] && v.color === c}"`)).join("")}</div>` : ""}</div>`; }).join("")
      + (ok && S.shows && (S.demo || S.shows.rooms.includes(r.id)) && r.lights.some(l => l.color) ? `<div class="lamp"><div><b>Light show</b><small>${S.shows.on[r.id] ? esc(S.shows.list.find(q => q.id === S.shows.on[r.id].id).name) : "None"}</small></div>${button("toshow", r.id, S.shows.on[r.id] ? "Change" : "Choose", 'class="act quiet"')}</div>` : "")
      + (LIVE.works ? `<div class="lamp"><div><b>${S.floors.find(f => f.id === r.where)?.outside ? "Look around" : "Step inside"}</b><small>In three dimensions</small></div>${button("stepin", r.id, "Go there", 'class="act quiet"')}</div>` : "")
      + (S.blinds || []).filter(b => b.room === r.id).map(b => blindLine(b, "Blinds")).join("") + (r.heating ? `<div class="lamp"><div><b>Heating</b><small>${heater(r)}</small></div><div class="want">${ok && right("heating") ? button("heat", r.id + ",-0.5", "−", `aria-label="Colder" ${r.want <= r.heating.min ? "disabled" : ""}`) : ""}<b>${deg(r.want)}</b>${ok && right("heating") ? button("heat", r.id + ",0.5", "+", `aria-label="Warmer" ${r.want == null || r.want >= r.heating.max ? "disabled" : ""}`) : ""}</div></div>` : "");
  } else if (q.kind === "doors") {
    t = "Doors"; h = S.locks.map(k => { const shut = k.state === "locked", can = ok && S.allow.locks && k.state; return `<div class="lamp"><div><b>${esc(k.name)}</b><small>${k.state == null ? "No contact" : ({locked: "Locked", unlocked: "Unlocked", locking: "Locking", unlocking: "Unlocking", jammed: "Stuck. Look at the door", open: "Open", opening: "Opening"})[k.state] || esc(k.state)}</small></div>${!can ? "" : shut ? q.sure === k.id ? button("unlock", k.id, "Yes, unlock", 'class="act red"') : button("sure", k.id, "Unlock", 'class="act quiet"') : button("lock", k.id, "Lock", 'class="act"')}</div>`; }).join("") + (S.allow.locks ? "" : `<p class="soft">Look only. This home file does not allow the app to use the locks.</p>`);
  } else if (q.kind === "alarm") {
    t = "Alarm"; h = `<p><b>${alarmWord(S.alarm)}</b></p>` + (ok && S.allow.alarm ? `<div class="line">${Object.entries({armed_home: "Set for the night", armed_away: "Set, nobody home", disarmed: "Turn off"}).filter(([k]) => k !== S.alarm).map(([k, n]) => button("alarm", k, n, 'class="act quiet"')).join("")}</div>` : `<p class="soft">Look only. This home file does not allow the app to use the alarm.</p>`);
  } else if (q.kind === "garage" || q.kind === "car") {
    t = "Garage"; h = q.kind === "car" ? carBox(S) : gateBox(S);
  } else if (q.kind === "roof") {
    t = esc(rooms().find(r => r.id === S.sun_roof.room)?.name || "Outside"); h = roofBox(S);
  } else if (SHEETS[q.kind]) { [t, h] = SHEETS[q.kind]();
  } else if (q.kind === "about") {
    t = esc(S.home); h = !S.demo ? `<p>This is a real home, seen through Home Assistant. The drawing is made from the home file.</p><p>What a person may not see is never sent to their phone.</p><p>Furniture and materials in the Live view are from <b>Poly Haven</b> (CC0), or built for this project. It is drawn with <b>three.js</b> (MIT licence).</p>` : `<p>This home is invented. The rooms, people, weather and readings are made up by the program, on a day in June, and it has no code that can reach a real home.</p><p>The drawing is made from the file <code>home.json</code>, where every room is a list of corners in metres.</p><p>Furniture and materials in the Live view are from <b>Poly Haven</b> (CC0), or built for this demo. It is drawn with <b>three.js</b> (MIT licence).</p><p class="soft">When the demo stops, all changes are forgotten.</p>`;
  } else if (q.kind === "person") {
    const p = SEE.folk?.people.find(p => p.id === q.id); if (!p) return; t = esc(p.name);
    h = p.owner ? "<p>The owner sees everything and can change it.</p>" : `<h3>Rooms</h3><div class="chips">${rooms().map(r => button("give", "rooms," + r.id, esc(r.name), `class="chip" aria-pressed="${p.rooms.includes(r.id)}"`)).join("")}</div><h3>May also</h3><div class="chips">${Object.entries(SEE.folk.rights).map(([k, n]) => button("give", "rights," + k, esc(n), `class="chip" aria-pressed="${p.rights.includes(k)}"`)).join("")}</div>
      <h3>Way in</h3><form id="pass" class="line"><label>Username<input name="user" autocomplete="off" value="${esc(p.user || "")}" required></label><label>New password<input name="password" type="password" autocomplete="new-password" minlength="10" required></label><button class="act">Save</button></form>
      ${q.key ? `<p>The new key, shown this one time:</p><p class="key">${esc(q.key)}</p>` : `<p class="soft">A key is a long code to type in once. Making a new one signs out all phones and removes the username, for when a phone is lost.</p>`}
      <div class="line">${button("newkey", p.id, q.sure === "key" ? "Yes, make a new key" : "New key", 'class="act quiet"')}${button("remove", p.id, q.sure === "remove" ? "Yes, remove" : "Remove person", `class="act ${q.sure === "remove" ? "red" : "quiet"}"`)}</div>`;
    h += aiBox(p, q);
    if (!S.demo) h += `<p class="soft">Account number for the home file · ${esc(p.id)}</p>`;
  }
  if (box.querySelector("form input:focus") && box.was && q.kind === "person" && !sheet.force) return; // never while somebody is writing
  box.setAttribute("aria-labelledby", "sheetTitle");
  put(box, `<div class="top"><h2 id="sheetTitle">${t}</h2>${button("close", "", "Close", 'class="plain"')}</div>${h}`);
  if (!box.open) { box.showModal(); box.focus(); }
}
const AI = {change: "Change everyday things", doors: "Doors, alarm and automations", pictures: "See camera pictures"};
function aiBox(p, q) { // an AI assistant that acts for this person, with a key of its own
  if (window.INSIDE) return `<h3>AI assistant</h3><p>In the program you download, an AI such as Claude can have a key of its own here. Not in this demo on the web.</p>`;
  const may = q.may ??= p.ai ? Object.keys(AI).filter(k => p.ai[k]) : [], url = location.origin + "/mcp";
  return `<h3>AI assistant</h3><p>An AI such as Claude can look at the home for ${esc(p.name)}. It sees only what ${esc(p.name)} sees, and what it reads is sent to the company behind it. ${p.ai ? `<b>It has a key now${Object.keys(AI).some(k => p.ai[k]) ? ": " + Object.keys(AI).filter(k => p.ai[k]).map(k => AI[k].toLowerCase()).join(", ") : ", and only looks"}.</b>` : "It has no key now."}</p>
    <div class="chips">${Object.entries(AI).map(([k, n]) => button("aimay", k, esc(n), `class="chip" aria-pressed="${may.includes(k)}"`)).join("")}</div>
    ${may.includes("doors") ? `<p class="note">An AI can be mistaken, or be tricked by a text it reads. With this on, it can unlock and turn off the alarm.</p>` : ""}
    ${SEE.S.demo ? `<p class="soft">In the demo the key works until the demo stops.</p>` : ""}${q.ai ? `<p>The AI key, shown this one time:</p><p class="key">${esc(q.ai)}</p><p>In Claude Code on this computer:</p><p class="key">claude mcp add --transport http our-home ${esc(url)} --header "Authorization: Bearer ${esc(q.ai)}"</p>` : ""}
    <div class="line">${button("aikey", p.id, p.ai ? q.sure === "ai" ? "Yes, replace the key" : "New AI key" : "Make an AI key", 'class="act quiet"')}${p.ai ? button("aioff", p.id, "Turn off the AI", 'class="act quiet"') : ""}</div>`;
}
box.addEventListener("close", () => {
  if (box.open) return; // another box may already have opened
  SEE.sheet = null;
  // Editing replaces the page, including the button that opened the box.
  if (box.querySelector(".tileEditor")) page.querySelector('[data-k="sheet:tiles"]')?.focus();
});
box.addEventListener("click", e => { if (e.target === box) shut(); });
function shut() { SEE.sheet = null; box.close(); }

let typed = 0; for (const k of ["input", "focusin"]) document.addEventListener(k, () => { typed = performance.now(); });
// Somebody who writes keeps their text for two minutes. Never while there is something they must see.
const writing = () => page.querySelector("form :focus, input:focus") && performance.now() - typed < 120000 && !SEE.lost && SEE.S.contact !== false && SEE.S.alarm !== "triggered";
function draw() {
  const S = SEE.S; if (!S) return; document.body.className = "in"; document.title = S.home; if (!VIEW[SEE.view]) SEE.view = "home";
  const pages = PAGES(), more = [...pages.slice(4).map(p => p[0]), "acts", "folk"];
  put($("#nav"), [...pages, ["more", "More"]].map(([k, n], i) => button("view", k, icon(k) + `<span>${n}</span>`, `${SEE.view === k ? 'aria-current="page"' : k === "more" && more.includes(SEE.view) ? 'data-in="1"' : ""} class="${i > 3 && k !== "more" ? "wide" : ""}${["security", "heat", "board", "shows"].includes(k) && pages[i - 1] && !(k === "board" && pages[i - 1][0] === "shows") ? " gap" : ""}"`)).join(""));
  if (!writing() && !pad) put(page, `<div class="view ${SEE.view}">${S.floors.length ? VIEW[SEE.view]() : SEE.view === "more" ? VIEW.more() : head("Welcome, " + esc(S.me.name)) + "<p>The owner has not given you any rooms yet.</p>"}</div>`);
  stage(); if (!drag) sheet(); for (const f of HOOKS) f();
}
const inner = S => S.floors.filter(f => !f.outside), whole = S => S.floors.every(f => f.yard); // somebody with only some rooms sees their floors opened, not a house with holes
function stage() { // the 3D picture is one and the same all the time, and moves to where it is shown
  const row = page.querySelector(".row1"), now = row?.querySelector('[aria-pressed="true"]'); if (now && row.dataset.now !== SEE.in) { row.dataset.now = SEE.in; row.scrollLeft = now.offsetLeft - row.offsetLeft - (row.clientWidth - now.offsetWidth) / 2; } // the chosen room is always in sight
  const at = page.querySelector("[data-stage]"); if (!at || !LIVE.works) return; if (at.offsetParent === null) return; if (LIVE.canvas.parentNode !== at) at.prepend(LIVE.canvas);
  LIVE.canvas.setAttribute("aria-label", SEE.S.home + " in three dimensions"); LIVE.tags(at.querySelector(".labels")); LIVE.feed(SEE.S); if (LIVE.fine) LIVE.told(LIVE.fine.state, LIVE.fine.part || 0); if (SEE.view === "live" && SEE.at === "all" && !SEE.flown) { SEE.flown = 1; LIVE.fly(); } const S = SEE.S, want = SEE.view === "live" ? SEE.at === "in" ? "in:" + SEE.in : SEE.at : whole(S) ? "all" : inner(S)[0]?.id || "all"; if (LIVE.mode !== want) LIVE.show(want); if (SEE.view !== "live" && LIVE.hour !== "now") LIVE.time("now");
}
LIVE.onfail = () => draw();
LIVE.told = (state, part) => { const e = document.querySelector(".fine"); if (!e) return; const own = LIVE.fine?.asked, gone = state === "off" || !own; e.hidden = gone; if (gone) return; e.querySelector("b").style.width = Math.round(part * 100) + "%"; e.querySelector("i").hidden = state === "done"; e.querySelector("span").textContent = state === "done" ? "The picture is ready" : part ? "Drawing finely" : "Getting ready"; e.querySelector("button").hidden = state !== "done"; };
LIVE.onpick = r => { if (r.here) { SEE.in = r.here; if (SEE.view === "live" && SEE.at === "in") ACT.goto(r.here); return; } if (r.thing) { const S = SEE.S, k = r.thing; if (k === "garage" || k === "gate") return S[k === "gate" ? "gate" : "garage_door"] ? ACT.sheet(k) : null; if (k === "panels" || k === "charger") return S.energy ? ACT.view("power") : null; if (["pool", "mower", "vacuum"].includes(k)) return S[k] ? ACT.sheet(k) : null; if ((S.blinds || []).some(b => b.id === k)) return ACT.blindof(k); if (S.media?.players.some(p => p.id === k)) return ACT.toplayer(k); return [...(S.cameras || []), ...(S.bells || [])].some(c => c.id === k) ? ACT.opencam(k) : null; } if (r.house) { SEE.at = r.house; if (SEE.view === "live") return draw(); return ACT.view("live"); } if (SEE.S.rooms[r.id]) ACT.room(r.id); };
setInterval(() => { // the colours of a show in the drawing
  const S = SEE.S; if (!S?.demo || !S.shows || document.hidden || !document.querySelector(".floor")) return; const e = document.documentElement.style;
  for (const r of rooms()) if (S.shows.on[r.id]) for (const l of r.lights) if (l.color) { const v = SHOWS.lamp(S, r, l, showTime(S)); if (v) { e.setProperty("--c-" + l.id, SHOWS.css(v[0])); e.setProperty("--k-" + l.id, n2(.25 + .75 * v[1])); colours.add(l.id); } }
  for (const i of colours) { const l = rooms().find(r => r.lights.some(q => q.id === i)); if (!l || !S.shows.on[l.id]) { e.removeProperty("--c-" + i); e.removeProperty("--k-" + i); colours.delete(i); } }
}, 90);
const colours = new Set();
let drag = false, busy = 0, pad = null;
addEventListener("pointerdown", e => { const p = e.target.closest?.("[data-pad]"); if (!p) return; e.preventDefault(); pad = {p, id: e.pointerId}; steer(e); });
addEventListener("pointermove", e => { if (pad?.id === e.pointerId) steer(e); });
for (const k of ["pointerup", "pointercancel"]) addEventListener(k, e => { if (pad?.id !== e.pointerId) return; pad.p.firstElementChild.style.transform = ""; pad = null; LIVE.pad(0, 0); });
function steer(e) { const b = pad.p.getBoundingClientRect(), r = b.width / 2; let x = (e.clientX - b.left - r) / (r * .7), y = (b.top + r - e.clientY) / (r * .7); const l = Math.max(1, Math.hypot(x, y)); x /= l; y /= l; pad.p.firstElementChild.style.transform = `translate(${n2(x * r * .5)}px,${n2(-y * r * .5)}px)`; LIVE.pad(Math.abs(x) < .14 ? 0 : x, Math.abs(y) < .14 ? 0 : y); }
async function look() { try { const s = await ask("api/state"); if (busy) return; s.got = performance.now(); SEE.S = s; SEE.lost = false; } catch { if (!SEE.S) return; SEE.lost = true; } draw(); }
async function curves() { SEE.curves = await ask("api/curves").catch(() => SEE.curves); }
async function people() { SEE.folk = await ask("api/people"); draw(); }
async function extra() { try { if (SEE.view === "heat") await curves(); if (SEE.view === "acts") SEE.acts = await ask("api/activity"); if (SEE.view === "folk") SEE.folk = await ask("api/people"); if (SEE.view === "media" && !SEE.library && SEE.S.demo && SEE.S.media) SEE.library = await ask("api/library"); if (SEE.view === "power") await curves(); } catch (x) { say(x.message); } draw(); }
async function go(body) { busy++; try { return await ask("api/do", body); } catch (x) { say(x.message); } finally { busy--; await look(); } }
async function start() { const v = location.hash.slice(1); SEE.view = VIEW[v] ? v : "home"; await look(); extra(); }

const ACT = {
  tileShow: id => editTiles(id, 0), tileUp: id => editTiles(id, -1), tileDown: id => editTiles(id, 1), tileReset: () => editTiles("", 0),
  view(v) { document.activeElement?.blur(); SEE.gate = SEE.sure = null; SEE.view = v; history.replaceState(null, "", "#" + v); scrollTo(0, 0); draw(); extra(); }, room(v) { SEE.sheet = {kind: "room", id: v}; draw(); }, sheet(v) { SEE.gate = SEE.sure = null; SEE.sheet = {kind: v}; draw(); }, person(v) { SEE.sheet = {kind: "person", id: v}; draw(); }, close() { shut(); },
  floor(v) { SEE.floor = v; draw(); }, layer(v) { SEE.layer = v; draw(); }, way() { signIn.key = !signIn.key; signIn.draw(); },
  async demo(v) { await ask("api/sign-in", {demo: v}); await start(); }, async out() { await ask("api/sign-out", {}); location.hash = ""; SEE.S = SEE.acts = SEE.folk = SEE.curves = SEE.sheet = null; signIn(); },
  light: v => go({do: "light", id: v, on: !SEE.S.lights[v].on}),
  async lights(v) { const r = rooms().find(r => r.id === v), on = !lit(r); busy++; try { for (const l of r.lights) if (SEE.S.lights[l.id].on !== on) await ask("api/do", {do: "light", id: l.id, on}); } catch (x) { say(x.message); } finally { busy--; await look(); } },
  alloff: v => go({do: "all_off", ...(v ? {floor: v} : {})}).then(d => d && say("The lights are off")),
  heat(v) { const [id, d] = v.split(","), r = SEE.S.rooms[id], h = rooms().find(q => q.id === id).heating; r.want = Math.min(h.max, Math.max(h.min, r.want + +d)); draw(); return go({do: "heat", room: id, target: r.want}); },
  sure(v) { SEE.sheet.sure = v; sheet(); }, unlock(v) { SEE.sheet.sure = null; return go({do: "lock", id: v, locked: false}); }, lock: v => go({do: "lock", id: v, locked: true}), alarm: v => go({do: "alarm", mode: v}),
  at(v) { SEE.at = v; draw(); }, hour(v) { LIVE.time(v); draw(); }, zoom(v) { LIVE.zoom(+v); }, quality(v) { LIVE.quality(v); draw(); }, photo() { if (!LIVE.photo()) say("This device cannot draw the fine picture"); }, async savephoto() { const b = await LIVE.picture(); if (!b) return; const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = "willow-house.png"; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000); }, turn() { LIVE.home(); },
  duration(v) { SEE.minutes = +v; draw(); },
  showroom(v) { SEE.show = v; draw(); }, toshow(v) { shut(); SEE.show = v; ACT.view("shows"); }, show(v) { const [r, q] = v.split(","); return go({do: "show", room: r, show: q || null, ...(!SEE.S.demo && q ? {minutes: SEE.minutes || 30} : {})}); }, seelive(v) { SEE.at = SEE.S.floors.find(f => !f.outside && f.rooms.some(r => r.id === v))?.id || "all"; ACT.view("live"); if (SEE.at !== "all" || LIVE.hour !== "now") return; if (daylight(SEE.S) > .5) { LIVE.time("night"); draw(); } },
  waterStart: id => go({do: "water", id, on: true}), waterStop: id => go({do: "water", id, on: false}),
  colour(v) { const [id, c] = v.split(","); return go({do: "color", id, color: c}); }, water: v => go({do: "water", id: v, on: !SEE.S.watering.find(z => z.id === v).on}),
  roof: v => go({do: "roof", open: !!v}), roofauto: () => go({do: "roof", auto: !SEE.S.sun_roof.auto}), stepin(v) { shut(); SEE.in = v; SEE.at = "in"; ACT.view("live"); }, goto(v) { SEE.in = v; draw(); }, stairs() { LIVE.stairs(); },
  gatesure(v) { SEE.gate = !!v; draw(); }, gate(v) { SEE.gate = null; return go({do: "garage", open: !!v}); }, carmode: v => go({do: "car", mode: v}), limit(v) { const c = SEE.S.car; if (!SEE.S.demo) return go({do: "car", limit: +(c.limit + +v).toFixed(10)}); c.limit = Math.max(50, Math.min(100, c.limit + +v)); draw(); return go({do: "car", limit: c.limit}); },
  share(v) { return go({do: "board", list: "person", act: "share", on: v === "on"}); },
  tick(v) { const [l, id] = v.split(","); return go({do: "board", list: l, act: "tick", id, done: !SEE.S.board[l].find(t => t.id === id).done}); }, drop(v) { const [l, id] = v.split(","); return go({do: "board", list: l, act: "remove", id}); },
  async give(v) { const [k, x] = v.split(","), p = SEE.folk.people.find(p => p.id === SEE.sheet.id), l = p[k].includes(x) ? p[k].filter(q => q !== x) : [...p[k], x]; await go({do: "person", act: "access", id: p.id, rooms: p.rooms, rights: p.rights, [k]: l}); await people(); },
  async newkey(v) { if (SEE.sheet.sure !== "key") { SEE.sheet.sure = "key"; return sheet(); } const d = await go({do: "person", act: "key", id: v}); SEE.sheet = {...SEE.sheet, sure: null, key: d?.key}; await people(); },
  aimay(v) { const m = SEE.sheet.may; SEE.sheet.may = m.includes(v) ? m.filter(k => k !== v && !(v === "change" && k === "doors")) : [...m, v, ...(v === "doors" && !m.includes("change") ? ["change"] : [])]; SEE.sheet.ai = null; sheet(); },
  async aikey(v) { if (SEE.folk.people.find(p => p.id === v).ai && SEE.sheet.sure !== "ai") { SEE.sheet.sure = "ai"; return sheet(); } const d = await go({do: "person", act: "ai", id: v, may: SEE.sheet.may}); SEE.sheet = {...SEE.sheet, sure: null, ai: d?.key}; await people(); },
  async aioff(v) { await go({do: "person", act: "ai_off", id: v}); SEE.sheet = {...SEE.sheet, sure: null, ai: null, may: null}; await people(); },
  async remove(v) { if (SEE.sheet.sure !== "remove") { SEE.sheet.sure = "remove"; return sheet(); } await go({do: "person", act: "remove", id: v}); shut(); await people(); }
};
document.addEventListener("click", e => { const b = e.target.closest("[data-a]"); if (!b || b.disabled || b.dataset.a === "bri") return; Promise.resolve(ACT[b.dataset.a](b.dataset.v)).catch(x => say(x.message)); });
document.addEventListener("keydown", e => { if ((e.key === "Enter" || e.key === " ") && e.target.matches(".hit")) { e.preventDefault(); ACT.room(e.target.dataset.v); } });
document.addEventListener("input", e => { if (e.target.dataset.a === "bri") { drag = true; e.target.closest(".lamp").querySelector("small").textContent = e.target.value + "%"; } });
document.addEventListener("change", async e => { if (e.target.dataset.a === "bri") { await go({do: "light", id: e.target.dataset.v, on: true, bri: +e.target.value}); drag = false; draw(); } });
addEventListener("resize", draw);
setInterval(() => { if (SEE.S && !document.hidden) look(); }, 3000);
setInterval(() => { if (SEE.S && !document.hidden) extra(); }, 60000);
addEventListener("DOMContentLoaded", start);
