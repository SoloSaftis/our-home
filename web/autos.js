"use strict";
ICON.autos = ICON.list;
(() => {
  let search = "";
  function list() {
    const rows = SEE.S.autos;
    if (!rows || SEE.lost) return "<p>No contact with Home Assistant.</p>";
    const found = rows.filter(q => q.name.toLowerCase().includes(search.trim().toLowerCase()));
    return found.map(q => {
      const state = q.on == null ? "No reading" : q.on ? "On" : "Off";
      const ran = q.last == null ? "Last run unknown" : "Last ran " + time(q.last, {dateStyle: "medium", timeStyle: "short"});
      const action = (act, title) => button("automation", q.id + "," + act, title, 'class="act quiet"');
      return `<section class="card"><b>${esc(q.name)}</b><p>${state} · ${esc(ran)}</p>${q.warn.length ? `<p class="note">${q.stop ? "This is the safety stop for watering. Keep it on." : `May affect ${esc(q.warn.join(", "))}.`}</p>` : ""}
        ${q.on == null ? "" : `<div class="line">${q.on ? q.stop ? "" : action("turn_off", "Turn off") : action("turn_on", "Turn on")}${action("trigger", "Run now")}</div>`}</section>`;
    }).join("") || (rows.length ? "<p>No matches.</p>" : "<p>No automations found.</p>");
  }
  VIEW.autos = () => !SEE.S.me.owner || SEE.S.autos === undefined ? head("Automations") :
    head("Automations") + warn() + `<label>Search<input id="findauto" type="search" maxlength="100" value="${esc(search)}"></label><div id="autolist">${list()}</div>`;
  document.addEventListener("input", e => {
    if (e.target.id === "findauto") { search = e.target.value; put($("#autolist"), list()); }
  });
  HOOKS.push(() => {
    if (!SEE.S) { search = ""; return; }
    if (SEE.view === "autos" && $("#findauto") === document.activeElement) put($("#autolist"), list());
  });
  ACT.automation = v => {
    const [id, act] = v.split(","), q = SEE.S.autos?.find(a => a.id === id);
    if (!q || SEE.lost) return;
    const title = {turn_on: "Turn on", turn_off: "Turn off", trigger: "Run now"}[act];
    const warning = q.warn.length ? "This may affect " + q.warn.join(", ") + ". " : "";
    if (confirm(title + " — " + q.name + "?\n\n" + warning + "Some devices may be hidden. Check the automation in Home Assistant first."))
      return go({do: "automation", id, act, confirm: true});
  };
})();
