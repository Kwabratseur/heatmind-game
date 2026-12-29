"""The game as it stands on a website, in Chromium: nothing but files behind it."""
import functools
import http.server
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402

from heatmind_game import game  # noqa: E402

HERE = Path(__file__).resolve().parents[1]


class Quiet(http.server.SimpleHTTPRequestHandler):
    missing = []

    def log_message(self, *_):
        pass

    def send_error(self, code, *rest):
        self.missing.append(self.path)
        super().send_error(code, *rest)


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("web") / "play"
    pages = os.environ.get("MOPRECONT_DASHBOARD")
    subprocess.run([sys.executable, str(HERE / "tools" / "build_web.py"), "--out", str(out), *(["--dashboard", pages] if pages else [])], check=True)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(out.parent)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/play/"
    server.shutdown()


STATE = "n => SPEL.state.S.state === n"
ASK = "([what, body]) => HM_FETCH('/api/game/' + what, { method: 'POST', body: JSON.stringify(body) }).then(r => r.status)"
SHAPES = {"width": 1280, "height": 800}, {"width": 390, "height": 800}


@pytest.mark.parametrize("shape,lang", [(SHAPES[0], "nl"), (SHAPES[1], "en")])
def test_play_and_come_back(site, shape, lang):
    with sync_playwright() as p:
        browser, wrong = p.chromium.launch(), []
        page = browser.new_page(viewport=shape, reduced_motion="reduce")
        page.on("pageerror", lambda e: wrong.append(str(e)))
        page.on("console", lambda m: m.type == "error" and wrong.append(m.text))
        page.goto(f"{site}?lang={lang}")
        page.wait_for_selector("#laden", state="detached", timeout=60000)
        page.wait_for_selector("#kaart", state="visible")
        page.evaluate("SPEL.begin('1.1')")
        page.wait_for_function(STATE, arg="ready", timeout=30000)
        assert page.evaluate(ASK, ["set", {"values": game.mission("1.1")["players"]["good"]}]) == 202
        assert page.evaluate(ASK, ["speed", {"x": game.SPEEDS[-1]}]) == 202
        page.wait_for_function(STATE, arg="done", timeout=60000)
        page.wait_for_selector("#uitslag", state="visible")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.reload()                                             # the browser remembers it
        page.wait_for_selector("#laden", state="detached", timeout=60000)
        book = json.loads(page.evaluate("HM_FETCH('/api/game').then(r => r.text())"))
        assert book["progress"]["missions"]["1.1"]["stars"] >= 1 and "1.2" in book["open"]
        browser.close()
    assert not wrong and not Quiet.missing
