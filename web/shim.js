// Between the page of the game and the worker: what the page asks the app, the worker answers. The files of the house are kept
// here, so the page can read them while the worker is busy. The progress stays in this browser.
{
  const KEY = "heatmind_game", files = new Map(), open = new Map(), real = window.fetch.bind(window), nl = (new URLSearchParams(location.search).get("lang") || document.documentElement.lang || navigator.language).startsWith("nl");
  const store = { get: () => { try { return localStorage.getItem(KEY); } catch (e) { return null; } }, set: v => { try { v ? localStorage.setItem(KEY, v) : localStorage.removeItem(KEY); } catch (e) { /* no storage: this visit only */ } } };
  const worker = new Worker(new URL("worker.js", document.currentScript.src), { type: "module" }); let next = 0, start, stop;
  const ready = new Promise((go, no) => { start = go; stop = no; }), answer = (body, status = 200) => new Response(body, { status, headers: { "Content-Type": "application/json" } });
  window.HM_WEB = true;
  window.HM_FETCH = window.fetch = async (to, options) => {
    const path = typeof to === "string" ? to.split("?")[0] : "";
    if (!/^\/(api\/game|game\/house)/.test(path)) return real(to, options);
    await ready;
    const name = path === "/api/game/status" ? "status.json" : path.startsWith("/game/house/") ? path.slice(12) : null;
    if (name) return files.has(name) ? answer(files.get(name)) : name === "status.json" ? answer('{"state": "empty"}') : answer('{"error": "not found"}', 404);
    return new Promise(go => { open.set(++next, go); worker.postMessage({ id: next, path, body: options && options.body }); });
  };

  const box = document.createElement("div"), bar = document.createElement("i"), words = document.createElement("p");
  box.id = "laden"; box.setAttribute("role", "status");
  box.style.cssText = "position:fixed;inset:0;z-index:9;display:grid;place-content:center;justify-items:center;gap:14px;padding:24px;background:#1d4245;color:#f8f0e2;text-align:center";
  const track = document.createElement("div"), cat = document.createElement("img"); cat.src = new URL("cat.svg", document.currentScript.src); cat.alt = ""; cat.width = 140;
  track.style.cssText = "width:min(320px,80vw);height:10px;border-radius:5px;background:#123133;overflow:hidden"; bar.style.cssText = "display:block;height:100%;width:0;background:#ff8a5c"; words.style.cssText = "margin:0;max-width:44ch;font-size:17px;line-height:1.45";
  words.textContent = nl ? "Het huis wordt gebouwd. Mopper houdt toezicht, dus het duurt iets langer." : "The house is being built. Grumbles supervises, so it takes a little longer.";
  track.append(bar); box.append(cat, words, track); document.body.append(box);

  worker.onmessage = ({ data }) => {
    if (data.file) { if (data.file === "game.json") store.set(data.body); else files.set(data.file, data.body); }
    else if (data.id) { open.get(data.id)(answer(data.body, data.code)); open.delete(data.id); if (box.isConnected) setTimeout(() => box.remove()); }      // the first answer is the map: only then the cat makes way
    else if (data.part != null) { bar.style.width = 100 * data.part + "%"; if (data.part === 1) words.textContent = nl ? "Bijna. Hij zoekt nog een warm plekje." : "Almost. He is looking for a warm spot."; }
    else if (data.ready) start();
    else fail(data.error);
  };
  const fail = why => { track.remove(); words.textContent = (nl ? "Het spel start niet in deze browser. Probeer een nieuwere, of download HeatMind Lab. " : "The game does not start in this browser. Try a newer one, or download HeatMind Lab. ") + "(" + why + ")"; stop(new Error(why)); };
  worker.onerror = e => { if (box.isConnected) fail(e.message || "worker"); };
  ready.catch(() => {});
  worker.postMessage({ load: true, progress: store.get(), zone: Intl.DateTimeFormat().resolvedOptions().timeZone });
}
