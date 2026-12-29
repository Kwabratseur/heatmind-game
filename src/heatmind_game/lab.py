"""The tab of HeatMind Lab: what the app asks from an extension (see bench/extensions.py in moprecont)."""
import os

from heatmind_game.game_ui import FILES, GameRunner

HERE = os.path.dirname(os.path.abspath(__file__))


class Lab:
    api = 1
    name = {"nl": "Spel", "en": "Game"}
    note = {"nl": "een gesimuleerd huis, nooit je eigen", "en": "a simulated house, never your own"}
    about = {"nl": "Leer in missies hoe een huis energie gebruikt. De kat levert commentaar. Je speelt in een gesimuleerd huis, nooit in het echte.",
             "en": "Learn in missions how a house uses energy. The cat comments. You play in a simulated house, never in the real one."}
    page = os.path.join(HERE, "game.html")
    help = os.path.join(HERE, "help.js")
    rests = True

    def __init__(self, data_dir, env, houses):
        self.runner = GameRunner(data_dir, env, houses)

    def get(self, path):
        if path == "":
            return self.runner.overview()
        if path == "status":
            return self.runner.status()
        raise ValueError("unknown endpoint")

    def post(self, path, body):
        return self.runner.command(path, body)

    def file(self, path):
        folder, _, name = path.partition("/")
        return self.runner.file(name) if folder == "house" and name in FILES else None

    def stop(self):
        self.runner.stop()
