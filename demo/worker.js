// The same Python program as in the download, run by Pyodide.
import {loadPyodide} from "./pyodide/pyodide.mjs";
const up = (async () => {
  const py = await loadPyodide({indexURL: new URL("pyodide/", import.meta.url).href});
  const r = await fetch("program.zip"); if (!r.ok) throw Error("program");
  py.unpackArchive(await r.arrayBuffer(), "zip", {extractDir: "/home/pyodide"});
  py.runPython("import online"); const answer = py.globals.get("online").answer, look = py.globals.get("online").look;
  setInterval(() => { try { look() } catch (e) { console.error(e) } }, 5000); return answer;
})();
up.then(() => postMessage({ready: true}), e => { console.error(e); postMessage({failed: true}); });
onmessage = async ({data: d}) => { try { const a = await up, r = a(d.method, d.path, d.body, d.kind, d.mark), [code, body] = r.toJs(); r.destroy(); postMessage({n: d.n, code, body}); } catch (e) { console.error(e); postMessage({n: d.n, code: 500, body: '{"error":"Something went wrong"}'}); } };
