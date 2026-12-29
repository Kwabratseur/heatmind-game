"""Makes the game that runs in a browser without a server: one folder for any web server (or for an app around it).

    python tools/build_web.py --out DIR [--dashboard heatmind-dashboard.js]

It takes moprecont as it is installed here, and fetches Pyodide and numpy: always the same versions, checked by their sums."""
import argparse
import hashlib
import io
import json
import re
import shutil
import tarfile
import urllib.request
import zipfile
from pathlib import Path

import bench
import moprecont
from bench import get_dashboard

HERE = Path(__file__).resolve().parents[1]
GAME = HERE / "src" / "heatmind_game"
PYODIDE = ("https://registry.npmjs.org/pyodide/-/pyodide-314.0.8.tgz", "sha512", "ef85aad645ce0be08213301fc6e4403bbd359c070230b8dff0daf0bd6a6ef12e35755317c1798b434e5d601f85e1ee3a01d9c6a34a2aed81d2554a47b286ab2d")
NUMPY = ("https://files.pythonhosted.org/packages/03/bb/0b255999cbec85fd50dbfcbc231f2a4c2ad074e5684621e172ecb3740c42/numpy-2.6.0-cp314-cp314-pyemscripten_2026_0_wasm32.whl", "sha256", "25d2d483a1f15de63ea4a840f2ba0995bcf6e752a51394d67d3460632022a7fc")
RUNTIME = ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json")


def fetch(url, kind, wanted):
    with urllib.request.urlopen(url, timeout=120) as answer:
        body = answer.read()
    if getattr(hashlib, kind)(body).hexdigest() != wanted:
        raise SystemExit(f"{url} is not the file that was expected")
    return body


def engine():
    """The Python of the house and the game, in one file."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, root in (("moprecont", Path(moprecont.__file__).parent), ("bench", Path(next(iter(bench.__path__)))), ("heatmind_game", GAME)):
            for path in sorted([*root.rglob("*.py"), *(root / "data").glob("*.json")]):
                z.write(path, f"{name}/{path.relative_to(root).as_posix()}")
    return out.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--dashboard", type=Path, help="the pages of HeatMind; without it the release that moprecont uses")
    args = parser.parse_args()
    out = args.out
    if out.exists():
        if not (out / "files.json").is_file():
            raise SystemExit(f"{out} is not a game made by this program")
        shutil.rmtree(out)
    (out / "py").mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(fetch(*PYODIDE))) as t:
        for name in RUNTIME:
            (out / "py" / name).write_bytes(t.extractfile(f"package/{name}").read())
    (out / "numpy.whl").write_bytes(fetch(*NUMPY))
    (out / "game.zip").write_bytes(engine())
    (out / "files.json").write_text(json.dumps({p.relative_to(out).as_posix(): [p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest()[:12]] for p in sorted(out.rglob("*")) if p.is_file()}), encoding="utf-8")
    for name in ("shim.js", "worker.js"):
        shutil.copy(HERE / "web" / name, out)
    if args.dashboard:
        shutil.copy(args.dashboard, out / "heatmind-dashboard.js")
    else:
        get_dashboard.main(["--target", str(out / "heatmind-dashboard.js")])
    page = (GAME / "game.html").read_text(encoding="utf-8")
    cat = re.search(r"const CAT = `(<svg.*?</svg>)`", page, re.S)[1].replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ').replace("</svg>", "<style>.alleen{display:none}</style></svg>")
    (out / "cat.svg").write_text(cat, encoding="utf-8")
    old = '<script src="/app/heatmind-dashboard.js"></script>'
    if page.count(old) != 1:
        raise SystemExit("game.html loads the pages of HeatMind in another way than this program knows")
    (out / "index.html").write_text(page.replace(old, '<script src="shim.js"></script>\n<script src="heatmind-dashboard.js"></script>'), encoding="utf-8")
    print(f"{out}: {sum(p.stat().st_size for p in out.rglob('*') if p.is_file()) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
