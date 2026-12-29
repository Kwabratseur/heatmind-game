# heatmind-game

Run a house. Turn the thermostat down at night, buy electricity when it is cheap, keep the battery for the evening, find out
which sensor is lying, and decide what the savings should buy. Eight chapters, and a cat called Grumbles who finds everything
too cold, too warm, too expensive or too complicated.

You play around the simulated house of [HeatMind Lab](https://github.com/Kwabratseur/moprecont): the weather, the heat pump, the
battery and the bill come from the same simulator that tests the controller. The house is never your real one, and the game never
controls anything in Home Assistant.

## Install

The game is a tab in HeatMind Lab, in English and Dutch. It needs Python 3.12 or newer.

```bash
pip install moprecont heatmind-game
```

```bash
moprecont-app --get-pages
```

```bash
moprecont-app
```

It is not on PyPI yet, and needs moprecont 1.33. Until then: every [run of the workflow *app*](https://github.com/Kwabratseur/heatmind-game/actions/workflows/app.yml)
has a test app for Linux, Windows and macOS under *Artifacts* (you have to be signed in to GitHub).

Without this package HeatMind Lab is the same program without the tab. Your progress is in `game.json` in the data folder of the
app (`~/.heatmind-lab`).

## In a browser, without installing anything

```bash
python tools/build_web.py --out play
```

makes a folder that any web server can give out. The simulated house runs in the browser itself (Python in WebAssembly, by
[Pyodide](https://pyodide.org)), and so does HeatMind when it plans. The progress stays in that browser; nothing is sent
anywhere. The first visit fetches about 21 MB. The missions in a house of your own are played in the example house: your own
house needs HeatMind Lab. In that folder are also Pyodide (Mozilla Public License 2.0) and numpy (BSD license), unchanged.

## For who wants to build along

- [The plan](docs/plan.md): what every chapter teaches.
- [How it is built](docs/how-it-is-built.md), and the recipe for a mission. Missions and jokes are data: `src/heatmind_game/data/missions.json`.

```bash
pip install -e ".[test]"
```

```bash
pytest -q tests/test_game.py
```

```bash
python -m heatmind_game.game --try 1.1 night_k=3 night_to=5
```

MIT license.
