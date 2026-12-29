"""Does the packaged app have the game, and does it play? For tools/smoke_app.py of moprecont."""


def check(call, until):
    assert b"poes" in call("/app/game") and b"lab-game" in call("/app/help.js") and b'"id": "game"' in call("/app")
    call("/api/game/start", {"mission": "1.1", "lang": "en"})
    until("a mission of the game is ready", lambda: call("/api/game/status").get("state") == "ready", 120)
    call("/api/game/set", {"values": {"night_to": 3}})
    call("/api/game/speed", {"x": 14400})
    assert until("and can be won", lambda: (s := call("/api/game/status")).get("state") == "done" and s, 180)["stars"] == 3
