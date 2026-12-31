"use strict";
// The Security page, and the card that comes when somebody rings. Only the demo draws its own pictures.
const LOOKS = {parcel: "Somebody with a parcel", neighbour: "A neighbour", friend: "A friend of the family"}, RANG = {missed: "Nobody answered", declined: "Not answered", answered: "Answered", talking: "Talking now", ringing: "Ringing now"};
const CAM = {
  shown: new Map(), at: new Map(), next: 0, old: new Map(), stamp: new Map(),
  canvas(id) { if (!this.shown.has(id)) { const c = document.createElement("canvas"); c.width = 480; c.height = 270; c.setAttribute("role", "img"); this.shown.set(id, c); } return this.shown.get(id); },
  all: S => !S.demo ? [...(S.cameras || []), ...(right("cameras") ? (S.bells || []).map(b => ({...b, bell: 1})) : [])] : [...(S.cameras || []), ...(whole(S) ? (S.bells || []).map(b => ({...b, bell: 1, state: "on", moved: (r => r && {t: r.t, what: LOOKS[r.look]})(S.rings.find(r => r.bell === b.id))})) : [])],
  can: S => !S.demo || LIVE.works && whole(S),
  draw(c, canvas, w, h, when) { // one picture
    const q = LIVE.shot(c, w, h, when); if (!q) return false; if (canvas.width !== w) { canvas.width = w; canvas.height = h; } const g = canvas.getContext("2d"), d = g.createImageData(w, h), row = w * 4; for (let y = 0; y < h; y++) d.data.set(q.px.subarray((h - 1 - y) * row, (h - y) * row), y * row); g.putImageData(d, 0, 0);
    if (q.face) { const [x, y, r0] = q.face, r = Math.max(4, r0 * 1.25), n = 5, s = r * 2 / n; g.imageSmoothingEnabled = true; const t = CAM.tiny ??= document.createElement("canvas"); t.width = t.height = n; t.getContext("2d").drawImage(canvas, x - r, y - r, r * 2, r * 2, 0, 0, n, n); g.save(); g.beginPath(); g.ellipse(x, y, r * .82, r, 0, 0, 7); g.clip(); g.filter = `blur(${Math.max(1, s * .3)}px)`; g.drawImage(t, x - r, y - r, r * 2, r * 2); g.restore(); }
    return true;
  }
};
const SEEWHY = {private: "Private. No picture is made", home: "Off while somebody is at home"};
const camBox = (c, big) => { if (!SEE.S.demo) return stillBox(c, big); const S = SEE.S, on = c.state === "on"; return `<div class="cam${big ? " open" : ""}${on ? "" : " off"}">${button("cam", big ? "" : c.id, `<span class="view3" ${on ? `data-cam="${c.id}"` : ""}>${on ? "" : `<em>${SEEWHY[c.state] || "No contact"}</em>`}</span>`, `aria-label="${big ? "Close" : "Open"} ${esc(c.name)}"`)}<div class="caption"><span><b>${esc(c.name)}</b><small>${c.moved ? `${esc(c.moved.what)}, ${atDay(c.moved.t)}` : "No movement seen"}</small></span>${on ? `<time data-stamp="${c.id}"></time>` : ""}${c.bell || c.state === "home" ? "" : toggle("camera", c.id, S.allow.change ? on : null, "Camera, " + c.name)}</div></div>`; };
const atDay = t => { const d = new Date(t * 1000).toLocaleDateString("en-CA", {timeZone: SEE.S.zone}); return (day(d) === "Today" ? "" : day(d) + " ") + time(t); };
const gateLine = S => { const g = S.gate; if (!g) return ""; if (!S.demo) return coverBox("gate", g); const shut = g.state === "closed" || g.state === "closing", can = S.allow.change && S.allow.locks && g.state; return `<h2>${esc(g.name)}</h2><div class="now"><b>${DOOR[g.state] || "No contact"}</b></div>${g.blocked ? '<p class="note">Something is in the way. The gate does not close.</p>' : ""}${!can ? '<p class="soft">Look only.</p>' : shut ? SEE.sure === "gate" ? `<div class="line">${button("drivegate", "1", "Yes, open it", 'class="act red"')}${button("ask", "", "Leave it closed", 'class="act quiet"')}</div>` : button("ask", "gate", "Open", 'class="act quiet"') : button("drivegate", "", "Close", `class="act" ${g.blocked ? "disabled" : ""}`)}${can ? `<div class="lamp"><div><b>Safety stop</b><small>A beam across the gate. If anything is in the way, the gate opens again</small></div>${button("gatebox", "", g.box ? "A box is there" : "Try it", `class="act quiet" ${g.box ? "disabled" : ""}`)}</div>` : ""}`; };

VIEW.security = () => {
  const S = SEE.S, cams = CAM.all(S), big = cams.find(c => c.id === SEE.cam && c.state === "on"), open = rooms().filter(r => r.open.length), g = S.gate, tile = (a, i, t, s) => button("sheet", a, `${icon(i)}<span><b>${s}</b><small>${t}</small></span>`, 'class="tile"');
  return head("Security") + warn() + `<div class="tiles four">${S.locks?.length ? tile("doors", "door", "Doors", doors()) : ""}${S.alarm !== undefined ? tile("alarm", "alarm", "Alarm", alarmWord(S.alarm)) : ""}${g ? tile("gate", "gate2", "Drive gate", DOOR[g.state] || "No contact") : ""}${S.garage_door ? tile("garage", "gate", "Garage door", DOOR[S.garage_door.state] || "No contact") : ""}</div>
    ${rooms().some(r => r.silent.length) ? `<p class="note">No contact: ${rooms().flatMap(r => r.silent.map(o => esc(r.name) + ", " + esc(o).toLowerCase())).join("; ")}</p>` : ""}<p class="${open.length ? "note" : "soft"}">${open.length ? `Open now: ${open.flatMap(r => r.open.map(o => esc(r.name) + ", " + esc(o).toLowerCase())).join("; ")}` : !rooms().some(r => r.watched) ? "No sensor on a window or door is in the home file, so this page cannot tell if they are closed." : rooms().some(r => r.silent.length) ? "The others are closed." : "All windows and doors with a sensor are closed."}</p>
    ${cams.length ? CAM.can(S) ? `${big ? camBox(big, true) : ""}<div class="cams">${cams.filter(c => c !== big).map(c => camBox(c)).join("")}</div><p class="soft">${!S.demo ? "Press a picture for live video. If unavailable, the still picture renews every three seconds. Small pictures renew every thirty seconds." : "The small pictures are renewed about four times a minute. Press one to see it live. This demo draws them from its own house, and blurs faces."}</p>` : `<p class="note">${LIVE.works ? "The demo can only draw camera pictures for somebody who has all the rooms." : "This browser cannot draw in three dimensions, so there are no camera pictures here. The rest of the page works."}</p>` : ""}
    <div class="cards c2 tops">${S.rings && !S.demo ? bellList(S) : S.rings ? `<section class="card"><h2>Doorbells</h2>${S.allow.change ? `<div class="line">${S.bells.map(b => button("trybell", b.id, "Try: " + esc(b.name).toLowerCase(), 'class="act quiet"')).join("")}</div>` : ""}<div class="lamp"><div><b>Quiet at night</b><small>From ${S.quiet.since} to ${S.quiet.until} only those who can open the door are asked</small></div>${toggle("quiet", "", S.allow.change ? S.quiet.on : null, "Doorbells quiet at night")}</div>${S.rings.slice(0, 8).map(r => `<div class="ring">${CAM.can(S) ? `<span class="view3" data-ring="${r.id}"></span>` : ""}<span><b>${esc(LOOKS[r.look])}</b><small>${esc(S.bells.find(b => b.id === r.bell).name)}, ${atDay(r.t)}</small><small class="${r.state === "missed" ? "warm" : ""}">${RANG[r.state]}${r.by && r.state === "answered" ? " by " + esc(r.by) : ""}</small></span></div>`).join("") || "<p>Nobody has rung.</p>"}</section>` : ""}
    ${S.movement ? `<section class="card"><h2>Movement</h2>${S.movement.slice(0, 12).map(m => `<div class="ev"><time>${atDay(m.t)}</time><span><b>${esc(m.what)}</b><small>${esc(S.cameras.find(c => c.id === m.camera).name)}</small></span></div>`).join("") || "<p>Nothing has moved.</p>"}</section>` : ""}</div>`;
};
SHEETS.gate = () => ["Gate", gateLine(SEE.S)];
Object.assign(ACT, {
  cam(v) { SEE.cam = v || null; draw(); if (v) scrollTo({top: page.querySelector(".cam.open")?.offsetTop - 20 || 0, behavior: "smooth"}); }, camera: v => go({do: "camera", id: v, private: SEE.S.cameras.find(c => c.id === v).state === "on"}),
  opencam(v) { SEE.cam = v; ACT.view("security"); }, ask(v) { SEE.sure = v || null; draw(); }, drivegate(v) { SEE.sure = null; return go({do: "gate", open: !!v}); }, gatebox: () => go({do: "gate", box: true}).then(d => d && say("There is a box in the gate for half a minute. Now try to close it")),
  trybell: v => go({do: "bell", act: "try", bell: v}).then(d => d && say("Somebody walks up to the bell")), quiet: () => go({do: "bell", act: "quiet", on: !SEE.S.quiet.on}),
  answer: () => go({do: "bell", act: "answer"}), endtalk: () => go({do: "bell", act: "done"}), notnow() { SEE.later = SEE.S.ringing?.id; draw(); },
  async bellopen(v) { SEE.sure = null; const d = await go(v === "gate" ? {do: "gate", open: true} : {do: "lock", id: v, locked: false}); if (d) say(v === "gate" ? "The gate opens" : "The door is unlocked"); }
});

// ---- somebody rings: a card on every page
const caller = document.createElement("section"); caller.id = "caller"; caller.setAttribute("role", "alertdialog"); caller.setAttribute("aria-label", "Somebody rings"); caller.hidden = true; document.body.append(caller);
function ringCard() {
  const S = SEE.S, r = S?.ringing, on = r && r.id !== SEE.later; if (on && caller.hidden) SEE.sure = null; caller.hidden = !on; if (!on) { caller.was = null; return; }
  const b = S.bells.find(b => b.id === r.bell), may = S.allow.change && S.allow.locks && right("locks"), lock = b.opens === "gate" ? S.gate && ["gate", "Open the gate", "Yes, open the gate", S.gate.state !== "closed"] : S.locks && ["" + b.opens, "Unlock", "Yes, unlock the door", S.locks.find(k => k.id === b.opens)?.state !== "locked"], ask = lock && SEE.sure === "bell";
  if (!S.demo) return put(caller, `${right("cameras") && b.state === "on" ? still(b) : ""}<div class="who2"><h2>${esc(b.name)}</h2><p>Rang at ${time(r.t)}</p><small data-taken="${esc(b.id)}"></small>${button("notnow", "", "Dismiss", 'class="act quiet"')}</div>`);
  put(caller, `${CAM.can(S) ? `<span class="view3" data-cam="ringing"></span>` : ""}<div class="who2"><h2>${esc(b.name.replace(/ bell$/, ""))}</h2><p>${esc(LOOKS[r.look])}, ${time(r.t)}</p>${r.state === "talking" ? `<p class="soft">${esc(r.by)} is talking. This is only pretend: the demo has no microphone and no sound.</p>` : ""}
    ${ask ? `<p><b>${b.opens === "gate" ? "Open the gate for this person?" : "Unlock the front door for this person?"}</b></p><div class="line">${button("bellopen", lock[0], lock[2], 'class="act red"')}${button("ask", "", "No", 'class="act quiet"')}</div>` : `<div class="line">${r.state === "ringing" ? button("answer", "", "Answer", 'class="act"') + button("notnow", "", "Not now", 'class="act quiet"') : button("endtalk", "", "End", 'class="act"')}${may && lock ? lock[3] ? `<span class="soft">${b.opens === "gate" ? "The gate is open" : "The door is unlocked"}</span>` : button("ask", "bell", lock[1], 'class="act quiet"') : ""}</div>`}</div>`);
}
HOOKS.push(() => { ringCard(); if (!SEE.S?.demo) return renew(); if (SEE.view === "security" || !caller.hidden) { if (CAM.can(SEE.S)) { LIVE.feed(SEE.S); } } for (const e of document.querySelectorAll("[data-cam]")) { const c = CAM.canvas(e.dataset.cam); if (c.parentNode !== e) e.prepend(c); } for (const e of document.querySelectorAll("[data-ring]")) { const c = CAM.old.get(e.dataset.ring); if (c && c.parentNode !== e) e.prepend(c); } for (const e of document.querySelectorAll("[data-stamp]")) if (!e.innerHTML) e.innerHTML = CAM.stamp.get(e.dataset.stamp) || ""; });
let camBusy = 0, camLast = 0;
function camTick(now) { // the opened picture and the caller move, the small ones take turns
  requestAnimationFrame(camTick); const S = SEE.S; if (!S?.demo || document.hidden || !CAM.can(S)) return; const all = CAM.all(S), fast = !caller.hidden ? S.ringing?.bell : SEE.view === "security" ? SEE.cam : null, one = fast && all.find(c => c.id === fast && c.state === "on"), c = one && !caller.hidden ? {...one, key: "ringing"} : one;
  const show = (c, w, h) => { const k = CAM.canvas(c.key || c.id); if (!k.isConnected || !CAM.draw(c, k, w, h)) return false; CAM.at.set(c.key || c.id, now); k.setAttribute("aria-label", "Picture from " + c.name); const s = document.querySelector(`[data-stamp="${c.id}"]`), t = time(showTime(S), {hour: "2-digit", minute: "2-digit", second: "2-digit"}); CAM.stamp.set(c.id, t); if (s) s.innerHTML = c === fastOne && !c.key ? `<i></i>Live ${t}` : t; return true; }; let fastOne = c;
  if (CAM.live !== c?.id) { const s = document.querySelector(`[data-stamp="${CAM.live}"]`); if (s) s.innerHTML = CAM.stamp.get(CAM.live) || ""; CAM.live = c?.id; }
  if (c && now - camLast > Math.max(60, camBusy * 3)) { camLast = now; const a = performance.now(), wide = SEE.view === "security" && c.id === SEE.cam && caller.hidden; show(c, wide ? 960 : 640, wide ? 540 : 360); camBusy = performance.now() - a; }
  if (SEE.view !== "security" || now - CAM.next < 0) return; const first = all.find(q => q.state === "on" && q !== (caller.hidden ? one : null) && !CAM.at.has(q.id)), ring = S.rings?.slice(0, 8).find(r => r.state !== "ringing" && r.state !== "talking" && !CAM.old.has(r.id));
  if (first) { if (show(first, 480, 270)) CAM.next = now + 90; else CAM.next = now + 300; return; }
  if (ring) { const b = S.bells.find(b => b.id === ring.bell), k = document.createElement("canvas"), at = b.stand; k.setAttribute("role", "img"); k.setAttribute("aria-label", "Picture when somebody rang"); if (CAM.draw(b, k, 320, 180, {t: ring.t, sky: ring.sky, visitor: {look: ring.look, path: [[ring.t - 20, ...b.came], [ring.t - 10, ...at]]}})) { CAM.old.set(ring.id, k); draw(); } CAM.next = now + 150; return; }
  const slow = all.filter(q => q.state === "on" && q !== (caller.hidden ? one : null) && now - (CAM.at.get(q.id) || 0) > 15000).sort((a, b) => CAM.at.get(a.id) - CAM.at.get(b.id))[0]; if (slow) show(slow, 480, 270); CAM.next = now + 400;
}
requestAnimationFrame(camTick);

// Home Assistant sends still pictures. No saved pictures of earlier rings.
function bellList(S) {
  return `<section class="card"><h2>Doorbells</h2>${S.bells.map(b => `<p>${esc(b.name)}${b.contact ? "" : " · No contact"}</p>`).join("")}
    ${S.rings.slice(0, 8).map(r => `<div class="ring"><b>${esc(S.bells.find(b => b.id === r.bell).name)}</b> Rang ${atDay(r.t)}</div>`).join("") || "<p>No rings recorded.</p>"}</section>`;
}
function coverBox(key, g) {
  if (!g) return "";
  const roof = key === "roof", can = SEE.S.allow.change && (roof || SEE.S.allow.locks && right("locks"));
  const move = (action, label) => button("moveCover", key + "," + action, label, 'class="act quiet"');
  const reason = g.blocked ? "Something is in the way" : g.wait;
  return `<h2>${esc(g.name)}</h2><div class="now"><b>${(roof ? ROOF : DOOR)[g.state] || "No contact"}</b></div>
    ${roof ? `<p class="soft">${g.wind == null ? "No wind reading" : "Wind " + g.wind + " m/s"} · Automatic switch ${g.auto == null ? "unknown" : g.auto ? "on" : "off"}</p>` : ""}
    ${reason ? `<p class="note">${esc(reason)}</p>` : ""}${g.unsure ? `<p class="note">The safety sensor does not answer. Look at the gate before you close it.</p>` : ""}
    ${!can ? '<p class="soft">Look only.</p>' : !g.state || SEE.lost ? "" : `<div class="line">${g.wait ? "" : move("open", roof ? "Put it out" : "Open")}${g.blocked ? "" : move("close", roof ? "Take it in" : "Close")}${move("stop", "Stop")}</div>`}`;
}
ACT.moveCover = value => {
  const [key, action] = value.split(","), g = SEE.S[key === "roof" ? "sun_roof" : key === "garage" ? "garage_door" : "gate"];
  if (!g?.state || action === "close" && g.unsure && !confirm("The safety sensor of the gate does not answer.\n\nCan you see that nobody is in the way?") || action === "open" && !confirm((key === "roof" ? "Put out " : "Open ") + g.name + "?")) return;
  return go({do: key, ...(action === "stop" ? {stop: true} : {open: action === "open", confirm: action === "open" || !!g.unsure})});
};
const still = c => `<span class="view3" data-still="${esc(c.id)}"><em>Waiting for a picture</em></span>`;
function stillBox(c, big) {
  const on = c.state === "on", why = c.state === "private" ? "Private" : c.state === "home" ? "Only when armed away" : "No contact";
  const picture = on ? button("cam", big ? "" : c.id, still(c), `aria-label="${big ? "Close" : "Open"} ${esc(c.name)}"`) : `<span class="view3"><em>${why}</em></span>`;
  return `<div class="cam${big ? " open" : ""}${on ? "" : " off"}">${picture}<div class="caption"><span><b>${esc(c.name)}</b><small data-taken="${esc(c.id)}"></small></span>
    ${c.bell || !c.can_hide || !SEE.S.allow.change || !(on || c.state === "private") ? "" : toggle("camera", c.id, on, "Show pictures from " + c.name)}</div></div>`;
}

const shots = new Map();
function renew() {
  const now = performance.now(), S = SEE.S, visible = new Map();
  if (S && !S.demo && !SEE.lost && !document.hidden) {
    for (const el of document.querySelectorAll("[data-still]")) {
      if (caller.hidden && caller.contains(el)) continue;
      const id = el.dataset.still;
      if (!CAM.all(S).some(c => c.id === id && c.state === "on")) {
        el.replaceChildren();
        continue;
      }
      if (!visible.has(id)) visible.set(id, []);
      visible.get(id).push(el);
    }
  }
  showFilms(visible);
  for (const [id, shot] of shots) if (!visible.has(id)) {
    shots.delete(id);
    shot.img.removeAttribute("src");
    for (const el of shot.places) el.replaceChildren();
  }
  for (const [id, places] of visible) {
    const fast = places.some(el => caller.contains(el) || el.closest(".open"));
    const film = films.get(id);
    let shot = shots.get(id);
    if (!shot || (!film?.node || places.length > 1) && !shot.busy && now - shot.at >= (fast ? 3000 : 30000)) {
      const img = new Image();
      shot = {img, at: now, busy: true, places};
      shots.set(id, shot);
      img.alt = "No picture";
      img.onload = img.onerror = () => {
        if (shots.get(id) !== shot) return;
        shot.busy = false;
        shot.received = img.naturalWidth ? performance.now() : null;
        renew();
      };
      img.src = "api/camera/" + encodeURIComponent(id) + "?at=" + Date.now();
    }
    shot.places = places;
    for (const el of places) {
      const node = film?.place === el && film.node;
      const label = el.closest(".cam, #caller")?.querySelector("[data-taken]");
      const age = Math.floor((now - shot.received) / 1000);
      if (label) label.textContent = node ? "Live" : shot.received ? "Still picture · received " + age + " s ago" : shot.busy ? "Waiting for a picture" : "No picture";
      if (node) {
        if (el.firstChild !== node) el.replaceChildren(node);
      } else if (el.firstChild?.src !== shot.img.src) el.replaceChildren(el === places[0] ? shot.img : shot.img.cloneNode());
    }
  }
}
document.addEventListener("visibilitychange", renew);
setInterval(() => { if (shots.size) renew(); }, 500);
