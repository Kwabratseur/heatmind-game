// The simulated house, in the browser: Python (Pyodide) in a worker, so that the page keeps moving while it calculates.
import { loadPyodide } from "./py/pyodide.mjs";
const text = new TextDecoder(), here = new URL("./", import.meta.url).href;
let page = null, timer = 0, chain = Promise.resolve();

async function load(progress, zone) {
  const list = await (await fetch(here + "files.json", { cache: "no-store" })).json(), all = Object.values(list).reduce((n, f) => n + f[0], 0), got = {}; let had = 0;
  for (const name of Object.keys(list)) {                      // one by one and counted: this is what takes time on a phone
    const answer = await fetch(here + name + (name.startsWith("py/") ? "" : "?" + list[name][1])); if (!answer.ok) throw new Error(name + ": HTTP " + answer.status);
    const reader = answer.body.getReader(), parts = [];
    for (;;) { const { done, value } = await reader.read(); if (done) break; parts.push(value); had += value.length; postMessage({ part: Math.min(1, had / all) }); }
    if (!name.startsWith("py/")) got[name] = new Uint8Array(await new Blob(parts).arrayBuffer());
  }
  const py = await loadPyodide({ indexURL: here + "py/", env: { TZ: zone } });
  py.unpackArchive(got["numpy.whl"], "wheel"); py.unpackArchive(got["game.zip"], "zip", { extractDir: "/game" });
  py.globals.set("tell", (name, body) => postMessage({ file: name, body })); py.globals.set("kept", progress || "");
  return py.runPython(`
import sys
sys.path.insert(0, "/game")
from heatmind_game.web import Page
Page("/data", tell, kept or None)`);
}
const wait = seconds => { clearTimeout(timer); if (seconds != null) timer = setTimeout(() => { chain = chain.then(tick); }, seconds * 1000); };
const broken = e => { console.error(e); clearTimeout(timer); postMessage({ file: "status.json", body: '{"state": "failed"}' }); };
function tick() { try { wait(page.tick()); } catch (e) { broken(e); } }

onmessage = ({ data }) => {
  if (data.load) { chain = load(data.progress, data.zone).then(p => { page = p; postMessage({ ready: true }); }).catch(e => postMessage({ error: String(e.message || e) })); return; }
  chain = chain.then(() => { let code = 500, body = '{"error": "the game stopped"}';
    try { const answer = page.ask(data.path, data.body); [code, body] = answer.toJs(); answer.destroy(); wait(page.wait); } catch (e) { broken(e); }
    postMessage({ id: data.id, code, body }); });
};
