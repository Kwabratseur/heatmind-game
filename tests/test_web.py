"""The game in a browser: the questions of the page, answered without a server or a second program."""
import json

import pytest

from bench import local_house
from heatmind_game import game, web


@pytest.fixture
def page(tmp_path, monkeypatch):
    monkeypatch.setattr(local_house, "write_json", local_house.write_json)       # a page puts its own in that place
    told = {}
    one = web.Page(str(tmp_path / "data"), told.__setitem__)
    yield one, told
    one.stop()


def ask(page, path, body=None):
    code, text = page.ask(path, None if body is None else json.dumps(body))
    return code, json.loads(text)


def test_a_mission_from_start_to_stars(page, tmp_path):
    one, told = page
    code, book = ask(one, "/api/game")
    assert code == 200 and book["open"] == ["1.1"] and book["status"] == {"state": "empty"}
    assert ask(one, "/api/game/start", {"mission": "1.1", "lang": "nl"}) == (202, {"ok": True, "attempt": 1})
    assert json.loads(told["status.json"])["state"] == "ready" and one.wait is None             # it waits for the player
    good = next(m for c in book["book"]["chapters"] for m in c["missions"] if m["id"] == "1.1")["players"]["good"]
    assert ask(one, "/api/game/set", {"values": good})[0] == 202
    assert ask(one, "/api/game/speed", {"x": game.SPEEDS[-1]})[0] == 202
    ticks = 0
    while json.loads(told["status.json"])["state"] != "done":
        assert one.wait is not None and ticks < 1000
        one.tick()
        ticks += 1
    assert one.wait is None                                                                    # nothing left to wait for
    now = json.loads(told["status.json"])
    assert now["stars"] >= 1 and {"mpc.json", "live.json", "states.json", "review.json"} <= set(told)
    kept = json.loads(told["game.json"])
    assert kept["missions"]["1.1"]["stars"] == now["stars"] and "1.2" in ask(one, "/api/game")[1]["open"]
    again = web.Page(str(tmp_path / "later"), told.__setitem__, told["game.json"])               # the browser gives it back at the next visit
    assert again.progress() == kept
    assert ask(again, "/api/game/forget", {})[0] == 202 and told["game.json"] == "" and again.progress()["missions"] == {}


def test_what_is_wrong_is_told_and_the_game_goes_on(page):
    one, _ = page
    assert ask(one, "/api/game/set", {"values": {}}) == (400, {"ok": False, "error": "no mission is running"})
    assert ask(one, "/api/game/start", {"mission": "1.2"}) == (400, {"ok": False, "error": "this mission is still locked"})
    assert one.ask("/api/game/start", "{")[0] == 400 and ask(one, "/api/game/dance", {})[0] == 400
    ask(one, "/api/game/start", {"mission": "1.1"})
    ask(one, "/api/game/call", {"do": "fly"})
    assert ask(one, "/api/game/status")[1]["error"]
    assert ask(one, "/api/game/speed", {"x": 3600})[0] == 202 and one.wait is not None and ask(one, "/api/game/status")[1]["state"] == "running"


def test_a_damaged_progress_counts_as_a_new_player(page, tmp_path):
    assert web.Page(str(tmp_path / "x"), lambda *_: None, "{oops").progress()["missions"] == {}
