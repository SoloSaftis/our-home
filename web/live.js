// The home in three dimensions. This small part answers at once; the picture itself is fetched after the page, from live/.
// Without WebGL 2 the page shows the floor plan instead.
const LIVE = (() => {
  const canvas = document.createElement("canvas"); canvas.className = "live"; canvas.tabIndex = 0; canvas.setAttribute("role", "img"); globalThis.HOME_SHOWS = SHOWS;
  let ok = null, w = null, asked = false, S = null, mode = "all", hour = "now", pick = () => {}, tags = null, change = () => {}, told = () => {};
  const works = () => { if (ok === null) { try { const c = document.createElement("canvas"), g = c.getContext("webgl2"); ok = !!g; g?.getExtension("WEBGL_lose_context")?.loseContext(); } catch { ok = false; } } return ok; };
  const this_level = () => LIVE.level;
  async function load() { if (asked || !works()) return; asked = true; try { const m = await import("./live/world.js"); w = m.world(canvas); w.onpick = r => pick(r); w.tags(tags); w.told = (...a) => told(...a); if (this_level() !== "auto") w.quality(this_level()); w.time(hour); w.show(mode); if (S) w.feed(S); canvas.classList.add("ready"); } catch (x) { console.error(x); ok = false; canvas.remove(); change(); } }
  return {
    canvas, get works() { return works(); }, get mode() { return w ? w.mode : mode; }, get hour() { return hour; }, set onpick(f) { pick = f; }, set onfail(f) { change = f; }, get world() { return w; },
    feed(s) { S = s; if (w) w.feed(s); else load(); }, show(m) { mode = m; w?.show(m); }, time(h) { hour = h; w?.time(h); }, zoom(k) { w?.zoom(k); }, tags(e) { tags = e; w?.tags(e); }, turn(d) { w?.turn(d); }, home() { w?.home(); }, pad(x, y) { w?.pad(x, y); }, stairs() { w?.stairs(); }, shot(...a) { return w ? w.shot(...a) : null; }, fly(n = 0) { if (w?.ready) { if (w.mode === "all" && canvas.isConnected) w.fly(); } else if (n < 80) setTimeout(() => this.fly(n + 1), 100); }, photo() { return w ? w.photo() : false; }, picture() { return w?.fine?.picture() || null; }, get fine() { return w?.fine; }, quality(v) { try { localStorage.quality = v; } catch {} w?.quality(v); }, get level() { try { return ["high", "light"].includes(localStorage.quality) ? localStorage.quality : "auto"; } catch { return "auto"; } }, get told() { return told; }, set told(f) { told = f; if (w) w.told = f; }, still(t) { return w ? w.still(t) : canvas; }
  };
})();
