"""The game in a browser, without a server: the same missions and the same house, in Python that runs in the page itself
(Pyodide, in a Web Worker). The page asks what it asks from the app; web/shim.js brings those questions here.

``Page`` stands where the app has a program of its own. Every file it writes goes to the page at once, so that the page can
show how far it is while a mission is being prepared."""
import json
import os

from bench import local_house as L
from heatmind_game import game
from heatmind_game.game_ui import FILES, GameRunner


class Page(GameRunner):
    def __init__(self, data_dir, tell, progress=None):
        """``tell(name, text)``: a file for the page, or its progress ("game.json"), which the browser remembers."""
        super().__init__(data_dir)
        self.tell, self.game, self.wait = tell, None, None
        if progress:
            os.makedirs(data_dir, exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as fh:
                fh.write(progress)
        write = L.write_json

        def written(path, obj):
            write(path, obj)
            with open(path, encoding="utf-8") as fh:
                tell(os.path.basename(path), fh.read())
        L.write_json = written

    def _keep(self, progress):
        super()._keep(progress)
        self.tell("game.json", json.dumps(progress))

    # ------------------------------------------------------------------ in place of a program of its own
    def running(self):
        return self.game is not None

    def _open(self, lang):
        if self.running() and self.lang == lang:
            return
        self.stop()
        os.makedirs(self.dir, exist_ok=True)
        for name in (*FILES, "status.json"):
            if os.path.isfile(os.path.join(self.dir, name)):
                os.remove(os.path.join(self.dir, name))
        self.game, self.lang = game.worker(self.dir, lang), lang
        self.wait = next(self.game)

    def _send(self, msg):
        if not self.running():
            raise game.GameError("no mission is running")
        self.wait = self.game.send(msg)

    def status(self):
        now = super().status()
        return {"state": "empty"} if self.game is None else now

    def stop(self):
        if self.game is not None:
            self.game.close()
        self.game = self.wait = None

    # ------------------------------------------------------------------ what the page asks
    def tick(self):
        """The waiting is over: a quarter of an hour in the house. The seconds until the next one, or None."""
        if self.running():
            self.wait = self.game.send(game.QUIET)
            self.status()                                             # counts the attempt when it is done
        return self.wait

    def ask(self, path, body=None):
        """(code, text) for a request of the page: /api/game, /api/game/status, /api/game/<command>."""
        try:
            what = path.partition("/api/game")[2].strip("/")
            if body is None:
                return 200, json.dumps(self.overview() if what == "" else self.status())
            done = self.command(what, json.loads(body))
            if what == "forget":
                self.tell("game.json", "")
            self.status()
            return 202, json.dumps({"ok": True, **done})
        except ValueError as exc:
            return 400, json.dumps({"ok": False, "error": str(exc)})
