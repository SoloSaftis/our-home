"use strict"; // The demo on a web page: the home's program runs in this browser, in a worker. Nothing is asked of any server but for the page's own files.
window.INSIDE = true; // no program outside this page, so no AI can reach it
(() => {
  const w = new Worker("worker.js", {type: "module"}), wait = new Map(), far = window.fetch.bind(window); let n = 0;
  const box = document.createElement("div"); box.id = "loading"; box.setAttribute("role", "status"); box.innerHTML = "<b>Opening Willow House</b><span>The first time takes a little while</span>"; document.body.append(box);
  w.onmessage = ({data: d}) => {
    if (d.ready) return box.remove();
    if (d.failed) { box.innerHTML = "<b>This browser could not open the demo</b><span>Try a newer browser, or download the demo</span>"; for (const q of wait.values()) q.no(Error("The demo could not start")); return wait.clear(); }
    const q = wait.get(d.n); if (!q) return; wait.delete(d.n); q.ok(new Response(d.body, {status: d.code, headers: {"Content-Type": "application/json"}}));
  };
  w.onerror = () => w.onmessage({data: {failed: true}});
  window.fetch = (path, o = {}) => typeof path === "string" && /^api\//.test(path) ? new Promise((ok, no) => { wait.set(++n, {ok, no}); w.postMessage({n, method: o.method || "GET", path: "/" + path, body: o.body || "", kind: o.headers?.["Content-Type"] || "", mark: o.headers?.["X-Our-Home"] || ""}); }) : far(path, o);
})();
