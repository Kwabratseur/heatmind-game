"""Every field, button, chart and message of the game has an explanation, in both languages: the table without a browser, and
a walk through the game in HeatMind Lab with one."""
import json
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from bench.serve import dashboard
from heatmind_game.lab import Lab as Tab

TABLE = """const rows=[],lent=[];globalThis.window={HM_HELP:{add:(p,l)=>l.forEach(r=>rows.push([p,...r])),borrow:(a,b)=>lent.push([a,b])}};
require(process.argv[1]);process.stdout.write(JSON.stringify({rows,lent}));"""


def table():
    out = subprocess.run(["node", "-e", TABLE, Tab.help], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_every_explanation_is_complete_in_both_languages():
    rows = table()["rows"]
    assert len(rows) > 80
    for where, match, title, text, *_ in rows:
        assert match and len(title) == len(text) == 2 and all(title) and all(text) and where["pages"], match
        assert max(map(len, text)) <= 330, f"too long to read in one go: {title[1]}"
        assert all(t.rstrip()[-1] in ".:?" for t in text), title


# ---------- the walk
SCAN = r"""([doc, page]) => { const w = doc.defaultView, out = [], own = e => [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.nodeValue.trim()).join(" ").trim();
  const seen = e => { const r = e.getBoundingClientRect(), s = w.getComputedStyle(e); return r.width > 2 && r.height > 2 && s.visibility !== "hidden" && s.display !== "none" && s.opacity !== "0"; };
  const walk = e => { if (/^(SCRIPT|STYLE|OPTION|IFRAME)$/.test(e.tagName) || e.id === "hm-tour") return;
    if (seen(e)) { const act = e.matches("button,input,select,textarea,a[href],[role=button],summary,canvas"), t = own(e);
      if (act || t) { const f = HM_HELP.lookup(doc, page, e); if (!f || f.row.wide) out.push([page, e.tagName, e.id || (e.dataset || {}).key || String(e.className || ""), (t || e.getAttribute("aria-label") || e.textContent || "").trim().slice(0, 60)].join(" | ")); else walk.n = (walk.n || 0) + 1; } }
    for (const c of e.children) walk(c); };
  walk(doc.body); return [out, walk.n || 0]; }"""


class Lab:
    """The app with a simulated house, and a browser on it."""

    def __init__(self, browser, data, lang):
        self.app = subprocess.Popen([sys.executable, "-m", "bench.desktop_app", "--no-browser", "--with-parent", "--data", str(data)],
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        url = next(json.loads(line[6:])["url"] for line in self.app.stdout if line.startswith("[app]"))
        self.base, self.lang, self.errors, self.missing, self.told = url[:-4], lang, [], set(), 0
        self.page = browser.new_page(viewport={"width": 1440, "height": 1000}, locale=f"{lang}-{'NL' if lang == 'nl' else 'GB'}")
        self.page.set_default_timeout(30000)
        self.page.on("pageerror", lambda e: self.errors.append(e.stack or str(e)))
        self.page.add_init_script("localStorage.setItem('hm_tour_seen','1')")
        self.page.goto(f"{url}{'&' if '?' in url else '?'}lang={lang}")

    def ask(self, path, body=None):
        request = urllib.request.Request(self.base + path, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=30) as answer:
            return json.load(answer)

    def until(self, what, seconds=40):
        end = time.time() + seconds
        while time.time() < end:
            if what():
                return
            self.page.wait_for_timeout(300)
        raise AssertionError("waited too long")

    def open(self, tab, part=None, ready="body *"):
        self.page.evaluate("id => LAB.open(id)", tab)
        if not part:
            return self.page.main_frame
        self.until(lambda: any(part in f.url for f in self.page.frames))
        frame = next(f for f in self.page.frames if part in f.url)
        frame.wait_for_selector(ready)
        return frame

    def look(self, frame=None):
        """What on the pages you see now has no explanation?"""
        if frame:
            frame.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
        self.page.wait_for_timeout(250)
        for bad, good in self.page.evaluate(f"() => [[document, 'lab'], ...LAB.shown(document).filter(([, f]) => f.help.startsWith('lab')).map(([d, f]) => [d, f.help])].map({SCAN})"):
            self.missing.update(bad)
            self.told += good

    def close(self):
        self.page.close()
        self.app.stdin.close()
        self.app.wait(timeout=20)


@pytest.fixture(scope="module")
def browser():
    api = pytest.importorskip("playwright.sync_api", reason="playwright is not installed")
    if not Path(dashboard()).is_file():
        pytest.skip("the HeatMind pages are not here: python -m bench.get_dashboard")
    with api.sync_playwright() as p:
        b = p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        yield b
        b.close()


@pytest.fixture
def lab(browser, tmp_path, request):
    it = Lab(browser, tmp_path, request.param)
    yield it
    it.close()


@pytest.mark.parametrize("lab", ["nl", "en"], indirect=True)
def test_the_whole_game_explains_itself(lab, tmp_path):
    page = lab.page
    lab.until(lambda: lab.ask("/api/house")["state"] == "running" and page.locator("#t-game").is_visible())
    page.select_option("#snel", "3600")
    lab.until(lambda: lab.ask("/api/house").get("speed") == 3600)
    game = lab.open("game", "/app/game", ".missie")
    lab.look(game)
    game.evaluate("SPEL.begin('1.1')")
    lab.until(lambda: any(f.query_selector("#sp-go") for f in game.child_frames), 60)
    board = next(f for f in game.child_frames if f.query_selector("#sp-go"))
    unknown = """d => [...d.querySelectorAll('#paneel button, #paneel input, #paneel label, #paneel p, #paneel li, #paneel span')].filter(e => { const f = HM_HELP.lookup(d, 'diorama', e); return !f || f.row.wide; }).map(e => e.id || e.textContent)"""
    assert page.evaluate(f"() => LAB.shown(document).filter(([d]) => d.getElementById('sp-go')).flatMap(([d]) => ({unknown})(d))") == []
    board.evaluate("() => { const t = document.getElementById('sp-tempo'); t.value = 4; t.dispatchEvent(new Event('input')); document.getElementById('sp-go').click(); }")
    game.wait_for_selector("#uitslag:not([hidden])", timeout=90000)
    lab.look(game)
    game.click("#sp-huis")                                                                    # and back through the house
    board.wait_for_selector(".sp-moment")
    assert page.evaluate(f"() => LAB.shown(document).filter(([d]) => d.getElementById('sp-go')).flatMap(([d]) => ({unknown})(d))") == []
    kept = {m["id"]: {"stars": 1, "attempts": 1} for c in lab.ask("/api/game")["book"]["chapters"] for m in c.get("missions", [])}      # the shop has a panel of its own
    (tmp_path / "game.json").write_text(json.dumps({"attempts": 9, "counted": 9, "missions": kept}))
    game.evaluate("SPEL.begin('7.2')")
    lab.until(lambda: page.evaluate("() => LAB.shown(document).some(([d]) => d.querySelector('#sp-seizoenen button:enabled'))"), 90)      # the board of 7.2 takes the place of the other one
    assert page.evaluate(f"() => LAB.shown(document).filter(([d]) => d.getElementById('sp-winkel')).flatMap(([d]) => ({unknown})(d))") == []
    press = "sel => LAB.shown(document).map(([d]) => d.querySelector(sel)).find(e => e).click()"
    page.evaluate(press, "[data-koop=walls] button")
    lab.until(lambda: game.evaluate("SPEL.state.S.shop.basket.length") == 1)
    page.evaluate(press, "#sp-go")
    game.wait_for_selector("#sp-kasboek", timeout=90000)
    lab.look(game)
    game.evaluate("SPEL.begin('8.1')")                                                        # and so has your own house
    lab.until(lambda: page.evaluate("() => LAB.shown(document).some(([d]) => d.querySelector('[data-idee]'))"), 120)
    assert page.evaluate(f"() => LAB.shown(document).filter(([d]) => d.getElementById('sp-ideeen')).flatMap(([d]) => ({unknown})(d))") == []
    for idea in ("car", "walls", "glass"):
        page.evaluate(press, f"[data-idee={idea}] .sp-inzet")
        lab.until(lambda: idea in game.evaluate("SPEL.state.S.quest.podium"))
    lab.until(lambda: page.evaluate("() => LAB.shown(document).some(([d]) => d.querySelector('[data-idee]') && !d.getElementById('sp-go').disabled)"))
    page.evaluate(press, "#sp-go")
    game.wait_for_selector("#sp-rang", timeout=30000)
    lab.look(game)
    game.evaluate("SPEL.begin('8.3')")
    lab.until(lambda: game.evaluate("SPEL.state.S.state") == "starting")                       # the mouse leaves every graph while the next mission is being prepared
    game.evaluate("() => [document, ...[...document.querySelectorAll('iframe')].map(f => f.contentDocument)].forEach(d => d.querySelectorAll('svg').forEach(e => e.onpointerleave && e.onpointerleave()))")
    lab.until(lambda: page.evaluate("() => LAB.shown(document).some(([d]) => d.querySelector('#sp-bouw'))"), 120)
    page.evaluate("() => { for (const [d] of LAB.shown(document)) { const e = d.getElementById('sp-bouw'); if (e) e.open = true; } }")
    assert page.evaluate(f"() => LAB.shown(document).filter(([d]) => d.getElementById('sp-bouw')).flatMap(([d]) => ({unknown})(d))") == []
    page.evaluate("() => { const [d] = LAB.shown(document).find(([d]) => d.getElementById('sp-bouw')), t = d.getElementById('sp-tempo'); t.value = 4; t.dispatchEvent(new d.defaultView.Event('input')); d.getElementById('sp-go').click(); }")
    game.wait_for_selector("#sp-duel", timeout=90000)
    lab.look(game)

    assert lab.ask("/api/house")["speed"] == 0 and page.locator("#balk").is_hidden()          # the house of the app waited all the time
    lab.open("twin")
    lab.until(lambda: lab.ask("/api/house")["speed"] == 3600)
    assert sorted(lab.missing) == []
    assert lab.told > 200 and lab.errors == []
