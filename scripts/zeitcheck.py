"""Zeitcheck: dieselben 13 Fragen wie im Abschlusstest (Satz 17), ein lokales Modell, ruhiger Rechner.
Aufruf (Projektordner, .venv aktiv, nichts anderes auf Port 8080):
    python -m scripts.zeitcheck apertus      # oder: ministral, eurollm_yarn
Vergleicht die neuen Sekunden mit den gespeicherten aus dem Abschlusstest (matrix_20261207_154211)."""
import json, sys, os
from pathlib import Path
from scripts import run_matrix as rm

STORED = Path("results/matrix_20261207_154211/manifest.json")
model = sys.argv[1]
rm.SETS["zeit"] = "tests/zeitcheck_13.json"
out = Path("results/zeitcheck"); out.mkdir(parents=True, exist_ok=True)
srv = rm.Server(model)
if not srv.start():
    sys.exit(1)
try:
    res = rm.run_job({"model": model, "variant": "c3", "set": "zeit", "repeat": 1}, out)
finally:
    srv.stop()
print("Status:", res["status"], "Minuten:", res["minutes"])
if not res.get("result_file"):
    sys.exit(1)
new = {str(r["id"]): (float(r["seconds"]), bool((r.get("filter") or {}).get("rendered"))) for r in json.loads(Path(res["result_file"]).read_text(encoding="utf-8"))["results"]}
old = {}
for e in json.loads(STORED.read_text(encoding="utf-8")):
    if e["model"] == model and e["status"] == "ok":
        for r in json.loads(Path(os.path.join("results", os.path.basename(e["result_file"]))).read_text(encoding="utf-8"))["results"]:
            old[str(r["id"])] = float(r["seconds"])
print(f"\nFrage  Abschlusstest(s)  jetzt(s)  Python?   [{model}]")
for i, (s, py) in sorted(new.items()):
    print(f"{i}   {old.get(i, float('nan')):8.0f}   {s:8.0f}   {'ja' if py else 'nein'}")
