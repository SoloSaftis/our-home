"use strict";

// The weekly plan is the graph on each room's card. Press a point to change it, press an empty place to add one, or drag a point.
let heatPlan;
(() => {
  const W = 400, H = 178, NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"], same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const mins = s => +s.slice(0, 2) * 60 + +s.slice(3), clock = m => String(Math.floor(m / 60)).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0"), x = m => 28 + m / 1440 * (W - 38);
  const y = (v, h) => H - 22 - (Math.max(h.min, Math.min(h.max, v)) - h.min) / (h.max - h.min) * (H - 58);
  const at = {}, apart = new Set(); let pop = null, drag = null, after = 0;
  const find = id => rooms().find(r => r.id === id), fits = (h, v) => Math.min(h.max, Math.max(h.min, v));
  const weekOf = r => r.plan.week || NAMES.map(() => [["07:00", fits(r.heating, 21)], ["22:00", fits(r.heating, 17)]]);
  const today = () => (new Date(localDay(SEE.S.at) + "T12:00Z").getUTCDay() + 6) % 7, nowMin = () => mins(time(SEE.S.at));
  // Weekdays and weekend, as long as their days are alike. Otherwise each day by itself.
  function parts(r) {
    const w = weekOf(r), two = !apart.has(r.id) && w.slice(0, 5).every(d => same(d, w[0])) && same(w[5], w[6]), t = today();
    const list = two ? [["Weekdays", [0, 1, 2, 3, 4]], ["Weekend", [5, 6]]] : NAMES.map((n, i) => [n.slice(0, 3), [i]]), i = list[at[r.id]] ? at[r.id] : list.findIndex(q => q[1].includes(t));
    return {w, list, i, days: list[i][1], day: list[i][1].includes(t) ? t : list[i][1][0]};
  }
  const may = r => right("heating") && SEE.S.allow.change;
  function inner(r) {
    const h = r.heating, p = parts(r), N = drag?.id === r.id ? drag.points : p.w[p.day], first = p.w[(p.day + 6) % 7].at(-1)[1], live = p.days.includes(today()), step = (h.max - h.min) / 2; let s = "";
    for (const v of [h.min, h.min + step, h.max]) s += `<path class="planGrid" d="M28 ${n2(y(v, h))}H${W - 10}"/><text x="23" y="${n2(y(v, h) + 4)}" text-anchor="end">${v}</text>`;
    for (const q of [0, 6, 12, 18, 24]) s += `<path class="planGrid" d="M${x(q * 60)} 24V${H - 22}"/><text x="${x(q * 60)}" y="${H - 6}" text-anchor="${q === 24 ? "end" : "middle"}">${String(q).padStart(2, "0")}</text>`;
    if (live) {
      const c = SEE.curves, start = SEE.S.at - nowMin() * 60; let d = "", pen = "M";
      (c?.rooms[r.id] || []).forEach((v, i) => { if (v == null || c.t[i] < start) { pen = "M"; return; } d += pen + n2(x(Math.min(1440, (c.t[i] - start) / 60))) + " " + n2(y(v, h)); pen = "L"; });
      if (d) s += `<path class="planWas" d="${d}"/>`; s += `<path class="planNow" d="M${n2(x(nowMin()))} 24V${H - 22}"/>`;
    }
    let v = first, d = `M${x(0)} ${n2(y(v, h))}`; for (const [t, w] of N) d += `H${n2(x(mins(t)))}V${n2(y(w, h))}`; s += `<path class="planLine" d="${d}H${x(1440)}"/>`;
    if (pop?.id === r.id && !pop.now && pop.i < 0) s += `<circle class="planNew" cx="${n2(x(mins(pop.time)))}" cy="${n2(y(pop.temp, h))}" r="8"/>`;
    let last = -99; N.forEach(([t, w], i) => {
      const cx = n2(x(mins(t))), cy = y(w, h), under = v > w && cy < H - 45, on = drag?.id === r.id ? drag.i === i : pop?.id === r.id && pop.i === i, tight = cx - last < 34 && !on; v = w; if (!tight) last = cx;
      s += `<g class="planPoint${on ? " on" : ""}" data-i="${i}" ${may(r) ? 'role="button" tabindex="0"' : ""} aria-label="${t}, ${deg(w)}"><circle class="planHit" cx="${cx}" cy="${n2(cy)}" r="19"/><circle cx="${cx}" cy="${n2(cy)}" r="${on ? 9 : 7}"/>${tight ? "" : `<text class="planTip" x="${Math.max(42, Math.min(W - (drag && on ? 44 : 22), cx))}" y="${n2(under ? cy + 23 : cy - 13)}" text-anchor="middle">${drag && on ? t + " · " : ""}${deg(w)}</text>`}</g>`; });
    return s;
  }
  function popup(r, p) {
    if (pop?.id !== r.id) return "";
    const h = r.heating, left = pop.now ? 20 : x(mins(pop.time)) / W * 100, press = (a, v, t, extra) => button(a, v, t, extra, a + v + r.id);
    const pick = (from, n, step, label) => { const now = pop.time.slice(from, from + 2), all = [...new Set([...Array.from({length: n / step}, (_, i) => String(i * step).padStart(2, "0")), now])].sort(); return `<select data-plan="${from}" data-k="plan${from}${r.id}" aria-label="${label}">${all.map(v => `<option${v === now ? " selected" : ""}>${v}</option>`).join("")}</select>`; }; // 24 hours, whatever the browser's language
    return `<div class="planPop" role="dialog" aria-label="${pop.now ? "Temperature now" : "Change this point"}" data-css="left:clamp(0px,calc(${n2(left)}% - 125px),calc(100% - 250px))"><b>${pop.now ? "Now" : pop.i < 0 ? "New point" : "Change this point"}</b>
      ${pop.now ? `<small>${r.plan.on ? "Until the next point" : "Until you change it"}</small>` : `<div class="planTime"><span>From</span>${pick(0, 24, 1, "Hour")}:${pick(3, 60, 5, "Minute")}</div>`}
      <div class="want">${press("planTemp", -.5, "−", `aria-label="Colder" ${pop.temp <= h.min ? "disabled" : ""}`)}<b>${deg(pop.temp)}</b>${press("planTemp", .5, "+", `aria-label="Warmer" ${pop.temp >= h.max ? "disabled" : ""}`)}</div>
      ${!pop.now && !r.plan.on ? `<small>This starts the plan for this room.${SEE.S.demo ? "" : " First turn off any other schedule that runs this heater."}</small>` : ""}
      <div class="planBtns">${!pop.now && pop.i >= 0 && p.w[p.day].length > 1 ? press("planGone", "", "Remove", 'class="act quiet"') : ""}${press("planShut", "", "Cancel", 'class="act quiet"')}${press("planKeep", "", pop.now || r.plan.on ? "Save" : "Start", 'class="act"')}</div></div>`;
  }
  heatPlan = (r, ok) => {
    if (!r.heating) return ""; const p = parts(r), t = today(), end = r.plan.hold || r.plan.until, open = pop?.id === r.id;
    const say = (r.plan.on ? r.plan.status : "Plan off. The heater keeps " + deg(r.want)) + (end ? " · " + time(end, {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"}) : "");
    return `<div class="planWant"><span>Wanted now</span>${ok && r.want != null ? button("planHand", r.id, deg(r.want), `aria-label="Wanted now ${deg(r.want)}, ${esc(r.name)}. Change"`) : `<b>${deg(r.want)}</b>`}</div>
      <div class="planBox${open ? " open" : ""}"><div class="planTabs" role="group" aria-label="Days">${p.list.map(([n, d], i) => button("planPart", r.id + "," + i, n + (p.list.length === 2 && d.includes(t) ? " · today" : ""), `aria-pressed="${i === p.i}"`)).join("")}</div>
      <svg class="plan${r.plan.on ? "" : " rest"}" data-plan-room="${r.id}" viewBox="0 0 ${W} ${H}" role="group" aria-label="Weekly plan, ${esc(r.name)}, ${p.list[p.i][0]}">${inner(r)}</svg>
      <small class="planSay">${esc(say)}${ok && !r.plan.on ? "<br>Press the graph to start its plan" : ""}</small>${popup(r, p)}</div>
      ${button("planAll", r.id, '<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>', `class="planMore" aria-haspopup="dialog" aria-label="Sensors and more, ${esc(r.name)}"`)}`;
  };
  async function keep(r, points) {
    const p = parts(r), week = structuredClone(p.w), was = r.plan.week, clear = !r.plan.on; points = points.slice().sort((a, b) => a[0] < b[0] ? -1 : 1);
    for (const d of p.days) week[d] = structuredClone(points);
    pop = null; Object.assign(SEE.S.rooms[r.id].plan, {week, ...(r.plan.on ? {} : {on: true, status: "Starting"})}); draw();
    await go({do: "heatplan", act: "start", rooms: [r.id], days: week, clear, ...(was ? {was} : {})});
  }
  const show = () => setTimeout(() => page.querySelector(".planPop")?.scrollIntoView({block: "nearest", behavior: "smooth"}), 40);
  const choose = (r, i) => { const p = parts(r), [t, v] = p.w[p.day][i]; pop = {id: r.id, i, time: t, temp: v}; draw(); show(); };
  const place = (svg, e, r) => { const b = svg.getBoundingClientRect(), h = r.heating, m = ((e.clientX - b.left) / b.width * W - 28) / (W - 38) * 1440, v = h.min + (H - 22 - (e.clientY - b.top) / b.height * H) / (H - 58) * (h.max - h.min); return [Math.max(0, Math.min(1425, Math.round(m / 15) * 15)), fits(h, Math.round(v * 2) / 2)]; };
  document.addEventListener("pointerdown", e => {
    const point = e.target.closest?.(".planPoint"), svg = point?.closest("[data-plan-room]"), r = svg && find(svg.dataset.planRoom); if (!r || e.button || !may(r)) return;
    const p = parts(r), from = p.w[p.day], i = +point.dataset.i, sx = e.clientX, sy = e.clientY; let moved = false; bend = true; svg.setPointerCapture(e.pointerId);
    const move = ev => { if (!moved && Math.hypot(ev.clientX - sx, ev.clientY - sy) < 6) return; moved = true; pop = null;
      const [m, v] = place(svg, ev, r), lo = i ? mins(from[i - 1][0]) + 15 : 0, hi = from[i + 1] ? mins(from[i + 1][0]) - 15 : 1425, t = lo > hi ? mins(from[i][0]) : Math.max(lo, Math.min(hi, m)); // a point stays between its neighbours
      drag = {id: r.id, i, points: from.map((q, j) => j === i ? [clock(t), v] : q)}; svg.innerHTML = inner(r); };
    const end = ev => { svg.removeEventListener("pointermove", move); svg.removeEventListener("pointerup", end); svg.removeEventListener("pointercancel", end); after = Date.now() + 350; const d = drag; drag = null; bend = false; page.was = null;
      if (ev.type === "pointercancel") return draw(); if (!moved) return choose(r, i); if (same(d.points, from)) return draw(); keep(r, d.points); };
    svg.addEventListener("pointermove", move); svg.addEventListener("pointerup", end); svg.addEventListener("pointercancel", end);
  });
  document.addEventListener("click", e => {
    const svg = e.target.closest?.("[data-plan-room]"), r = svg && Date.now() >= after && find(svg.dataset.planRoom); if (!r || !may(r)) return;
    const point = e.target.closest(".planPoint"); if (point) return choose(r, +point.dataset.i);
    if (pop) { pop = null; return draw(); } // the first press outside closes the pop-up
    const p = parts(r); let [m, v] = place(svg, e, r); if (p.w[p.day].length >= 12) return say("12 points is as many as a day can have");
    while (p.w[p.day].some(q => q[0] === clock(m))) m = (m + 15) % 1440; pop = {id: r.id, i: -1, time: clock(m), temp: v}; draw(); show();
  });
  document.addEventListener("keydown", e => {
    if (e.key === "Escape" && pop && !box.open) { pop = null; e.preventDefault(); draw(); }
    const point = e.target.closest?.(".planPoint"); if (point && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); const r = find(point.closest("svg").dataset.planRoom); if (may(r)) choose(r, +point.dataset.i); }
  });
  document.addEventListener("change", e => { const from = e.target.dataset?.plan; if (from == null || !pop) return; pop.time = from === "0" ? e.target.value + pop.time.slice(2) : pop.time.slice(0, 3) + e.target.value; e.target.blur(); draw(); });
  ACT.planPart = v => { const [id, i] = v.split(","); at[id] = +i; pop = null; draw(); };
  ACT.planTemp = d => { if (!pop) return; pop.temp = fits(find(pop.id).heating, Math.round((pop.temp + +d) * 2) / 2); draw(); };
  ACT.planShut = () => { pop = null; draw(); };
  ACT.planHand = id => { const r = find(id); pop = pop?.id === id && pop.now ? null : {id, now: true, temp: fits(r.heating, Math.round(r.want * 2) / 2)}; draw(); show(); };
  ACT.planGone = () => { const r = find(pop.id), p = parts(r); return keep(r, p.w[p.day].filter((_, i) => i !== pop.i)); };
  ACT.planKeep = () => {
    const {id, i, time: t, temp, now} = pop, r = find(id), p = parts(r), N = p.w[p.day];
    if (now) { pop = null; return go({do: "heat", room: id, target: temp}); }
    if (N.some((q, j) => j !== i && q[0] === t)) return say("There is a point at " + t + " already");
    return keep(r, i < 0 ? [...N, [t, temp]] : N.map((q, j) => j === i ? [t, temp] : q));
  };
  ACT.planAll = id => { pop = null; draw(); SEE.sheet = {kind: "heatmore", id}; sheet(); };
  ACT.planApart = id => { apart.has(id) ? apart.delete(id) : apart.add(id); delete at[id]; shut(); draw(); };
  SHEETS.heatmore = () => {
    const r = find(SEE.sheet.id); if (!r?.heating) return ["Heating", "Room unavailable"];
    const row = (n, v, bad = false) => `<div class="lamp"><div>${n}</div><b${bad ? ' class="planBad"' : ""}>${v}</b></div>`, p = parts(r), w = p.w, two = w.slice(0, 5).every(d => same(d, w[0])) && same(w[5], w[6]);
    return [esc(r.name), row("Temperature", deg(r.temp), r.temp == null) + (r.hum == null ? "" : row("Humidity", Math.round(r.hum) + "%")) + row("Wanted", deg(r.want), r.want == null) + row("Heater", heater(r), !HEATER[r.heater])
      + (r.watched ? row("Doors and windows", r.open.length ? r.open.map(o => esc(o) + " open").join("<br>") : "All closed", r.open.length > 0) : "") + (r.silent || []).map(n => row(esc(n), "No contact", true)).join("")
      + row("Plan", esc(r.plan.status)) + row("Learned", "About " + Math.round(r.plan.rate) + " min per degree") + row("Limits", r.heating.min + "° to " + r.heating.max + "°")
      + `<div class="line" data-css="margin-top:14px">${may(r) || r.plan.week ? button("week", r.id, may(r) ? "Whole week, Away and other rooms" : "Whole week", 'class="act quiet"') : ""}${two ? button("planApart", r.id, apart.has(r.id) ? "Weekdays and weekend" : "Each day by itself", 'class="act quiet"') : ""}</div>`];
  };
})();

(() => {
  const names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  const press = (act, value, text, chosen = false) => button(act, value, text, `class="act${chosen ? "" : " quiet"}"`);
  const line = html => `<div class="line" data-css="margin-top:12px">${html}</div>`;
  const minutes = s => +s.slice(0, 2) * 60 + +s.slice(3);
  function bar(days, i) {
    const points = [["00:00", days[(i + 6) % 7].at(-1)[1]], ...days[i]];
    const bands = points.map(([t, v], j) => {
      const width = ((points[j+1] ? minutes(points[j+1][0]) : 1440) - minutes(t)) / 14.4;
      const colour = v < 17 ? "#928eaf" : v < 20 ? "#e4b580" : "#ff895f";
      return `<i data-css="width:${width}%;background:${colour};border-right:1px solid var(--bg)"></i>`;
    }).join("");
    const summary = days[i].map(([t,v]) => t + " " + v + "°").join(", ");
    return button("planDay", i, `<b>${names[i]}</b><span data-css="display:flex;height:16px;border-radius:5px;overflow:hidden">${bands}</span>`,
      `aria-label="${esc(names[i] + " " + summary)}" data-css="display:grid;align-items:center;grid-template-columns:48px 1fr;width:100%"`);
  }
  ACT.week = id => {
    const r = rooms().find(r => r.id === id), h = r.heating, fit = v => Math.min(h.max, Math.max(h.min, v));
    const days = r.plan.week || names.map(() => [["07:00", fit(21)], ["22:00", fit(17)]]);
    SEE.sheet = {kind:"week", id, days:structuredClone(days), ids:[id], copy:[], away:h.min, until:""};
    sheet();
  };
  function toggleIn(list, v) {
    if (list.includes(v)) list.splice(list.indexOf(v), 1); else list.push(v);
    sheet();
  }
  ACT.planMore = () => { SEE.sheet.more = !SEE.sheet.more; sheet(); };
  ACT.planRoom = id => toggleIn(SEE.sheet.ids, id);
  ACT.planCopy = i => toggleIn(SEE.sheet.copy, +i);
  ACT.planDay = i => {
    const q = SEE.sheet;
    q.day = +i; q.rows = structuredClone(q.days[q.day]); q.copy = []; q.error = "";
    sheet(); box.scrollTop = 0;
  };
  ACT.planRow = i => {
    const a = SEE.sheet.rows;
    if (i === "+") a.push(["", a.at(-1)[1]]); else a.splice(+i, 1);
    sheet();
  };
  ACT.planBack = () => {
    const q = SEE.sheet;
    q.rows.sort((a,b) => a[0].localeCompare(b[0]));
    if (q.rows.some(([t,v],i) => !t || !v || t === q.rows[i-1]?.[0])) q.error = "Give each temperature a different time.";
    else {
      for (const i of [q.day, ...q.copy]) q.days[i] = structuredClone(q.rows);
      q.day = null; q.error = ""; box.scrollTop = 0;
    }
    sheet();
  };
  box.addEventListener("input", e => {
    const q = SEE.sheet, d = e.target.dataset;
    if (q?.kind !== "week") return;
    if (d.start != null) q.rows[d.start][0] = e.target.value;
    if (d.temp != null) q.rows[d.temp][1] = +e.target.value;
    if (d.back != null) q.until = e.target.value;
    if (d.away != null) q.away = +e.target.value;
  });
  ACT.planSave = async act => {
    const q = SEE.sheet;
    if (q.saving) return;
    const clear = act === "start" && q.ids.some(i => !SEE.S.rooms[i]?.plan.on);
    if (clear && !confirm("Does another schedule already run any of these heaters? If so, cancel and turn it off first. Press OK only if no other schedule is running.")) return;
    q.saving = true;
    try {
      await ask("api/do", {do:"heatplan", act, rooms:q.ids, days:q.days, clear, away:q.away, until:q.until});
      if (SEE.sheet === q) shut();
      await look();
    } catch (e) { q.error = e.message; sheet(); box.querySelector("[role=alert]")?.scrollIntoView(); }
    finally { q.saving = false; }
  };
  SHEETS.week = () => {
    const q = SEE.sheet, r = rooms().find(r => r.id === q.id);
    if (!r) return ["Heating", "Room unavailable"];
    const may = right("heating") && SEE.S.allow.change, p = r.plan, h = r.heating;
    const error = q.error ? `<p role="alert" class="note">${esc(q.error)}</p>` : "";
    const temp = (v, key) => `<input type="number" min="${h.min}" max="${h.max}" step="0.5" value="${esc(v)}" data-${key} data-css="min-width:0;padding:0 6px">`;
    if (q.day != null) {
      let html = q.rows.map(([t,v], i) => may ?
        `<div data-css="display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr) 44px;gap:6px;margin:10px 0">
        <label>Time<input type="time" data-start="${i}" value="${esc(t)}" data-css="min-width:0;padding:0 5px"></label>
        <label>°C${temp(v, 'temp="' + i + '"')}</label>
        ${q.rows.length > 1 ? button("planRow", i, "−", 'class="plain" aria-label="Remove time"') : ""}</div>` :
        `<p>${esc(t)} · ${esc(v)}°</p>`).join("");
      if (may) {
        if (q.rows.length < 12) html += press("planRow", "+", "Add time");
        html += "<h3>Copy this day to</h3>" + line(names.map((n,i) => i === q.day ? "" : press("planCopy", i, n, q.copy.includes(i))).join(""));
      }
      return [names[q.day], html + error + line(press("planBack", "", "Back to week", true))];
    }
    let html = `<p>${esc(p.status)}</p><small>Press a day · ${esc(SEE.S.zone)}</small>
      <div class="soft" data-css="display:flex;justify-content:space-between;margin-left:48px"><span>00</span><span>06</span><span>12</span><span>18</span><span>24</span></div>` +
      names.map((_,i) => bar(q.days, i)).join("") +
      `<p class="soft">Warming can start up to 90 minutes early. We learn slowly from the room as it warms. We estimate ${Math.round(p.rate)} min per degree.</p>
      <p class="soft">A hand change lasts until the next time.${r.watched ? " An open window or door lowers the setting to " + h.min + "°." : ""}</p>`;
    if (may) {
      const others = rooms().filter(x => x.heating && x.id !== q.id);
      if (others.length) html += button("planMore", "", (q.more ? "Hide rooms" : "Also apply to other rooms") + (q.ids.length > 1 ? " · " + q.ids.length + " selected" : ""), 'class="plain"');
      if (q.more) html += line(others.map(x => press("planRoom", x.id, esc(x.name), q.ids.includes(x.id))).join(""));
      html += line(press("planSave", "start", p.on ? "Save week" : "Start plan", true));
      if (p.on) html += `<h3>Away${p.until ? " · " + esc(deg(p.away)) + " until " + esc(time(p.until,{dateStyle:"medium",timeStyle:"short"})) : ""}</h3>
        <label>Lower to °C${temp(q.away,"away")}</label><label>Return in home time<input type="datetime-local" data-back value="${esc(q.until)}"></label>` +
        line(press("planSave", "away", "Set Away") + press("planSave", "resume", "Resume week")) +
        line(press("planSave", "stop", "Stop plan")) + "<small>Stopping leaves the heater at its last setting.</small>";
    }
    return [esc(r.name), html + error];
  };
})();
