"use strict";

function heatPlan(r, may) {
  const p = r.plan, end = p.hold || p.until;
  const when = end ? " · " + time(end, {day:"numeric", month:"short", hour:"2-digit", minute:"2-digit"}) : "";
  return `<small>${esc(p.status + when)}</small>` + (may || p.week ? button("week", r.id, "Weekly plan", 'class="plain"') : "");
}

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
