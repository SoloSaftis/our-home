"""Makes the demo that runs on a web page: python3 tools/online/build.py <pyodide's npm folder> <tzdata wheel> <empty folder to fill>"""
import shutil
import sys
import zipfile
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parents[1]
pyodide, zones, out = map(Path, sys.argv[1:4])
if out.exists() and any(out.iterdir()):
    sys.exit("That folder is not empty")
shutil.copytree(root / "web", out, dirs_exist_ok=True)
(out / "pyodide").mkdir()
for f in ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"):
    shutil.copy(pyodide / f, out / "pyodide" / f)
shutil.copy(here / "LICENSE-PYODIDE", out / "pyodide/LICENSE")
with (out / "CREDITS.md").open("a") as f:
    f.write("\n## Only in the demo on the web page\n\n- [Pyodide](https://github.com/pyodide/pyodide), unchanged, Mozilla Public License 2.0 (pyodide/LICENSE). It contains Python, under the Python Software Foundation License.\n- [tzdata](https://github.com/python/tzdata), unchanged, Apache License 2.0 (its licence is inside program.zip).\n")
for f in ("start.js", "worker.js"):
    shutil.copy(here / f, out / f)
page = (out / "index.html").read_text()
rules = "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; form-action 'self'; base-uri 'none'"
page = page.replace('<meta charset="utf-8">', f'<meta charset="utf-8">\n<meta http-equiv="Content-Security-Policy" content="{rules}">', 1)
page = page.replace('<script src="shows.js">', '<script src="start.js"></script>\n<script src="shows.js">', 1)
assert page.count("start.js") == 1 and page.count("Content-Security-Policy") == 1
(out / "index.html").write_text(page)
with (out / "app.css").open("a") as f:
    f.write("\n#loading{position:fixed;inset:0;z-index:99;display:grid;place-content:center;gap:8px;text-align:center;background:#1c1b1a;color:#fff;font-size:20px}#loading span{font-size:15px;opacity:.75}\n")
with zipfile.ZipFile(out / "program.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted((root / "ourhome").glob("*.py")):
        if f.name not in ("__main__.py", "mcpline.py"):
            z.write(f, f"ourhome/{f.name}")
    z.write(root / "home.json", "home.json")
    z.write(here / "online.py", "online.py")
    z.writestr("web/index.html", "")  # the page itself comes from the web page, not from the program
    with zipfile.ZipFile(zones) as t:
        for n in t.namelist():
            if n.startswith("tzdata/") or "licen" in n.lower():
                z.writestr(n, t.read(n))
print(sum(f.stat().st_size for f in out.rglob("*") if f.is_file()) // 1000, "kB")
