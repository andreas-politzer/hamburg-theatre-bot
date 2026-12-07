"""Regression src gegen src_v3 ohne Modell. Aufruf: python -m scripts.regress_v3
Laeuft je Paket in einem Unterprozess, vergleicht Plan, Haeuser, Produktion, Zahl der Termine fuer alle Fragen aus tests/theaterbot_questions_*.json."""
import glob, json, subprocess, sys

CHILD = r'''
import sys, json, glob
pkg = sys.argv[1]
sys.path.insert(0, ".")
if pkg != "src":
    import importlib
    mod = importlib.import_module(pkg)
    sys.modules["src"] = mod
sys.argv = ["x"]
import scripts.offline_harness as h
out = {}
for f in sorted(glob.glob("tests/theaterbot_questions_*.json")):
    for q in json.load(open(f, encoding="utf-8")):
        nodes, plan, flt = h.run(q["question"])
        plan = plan or {}
        out[str(q["id"])] = {
            "q": q["question"], "kind": plan.get("kind"), "label": plan.get("label"),
            "total": plan.get("total"), "shown": len(plan.get("shown") or []),
            "houses": sorted(flt.get("houses") or []), "production": flt.get("production"),
        }
print(json.dumps(out, ensure_ascii=False))
'''

def run(pkg):
    r = subprocess.run([sys.executable, "-c", CHILD, pkg], capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-1500:]); sys.exit(1)
    return json.loads(r.stdout.strip().splitlines()[-1])

old, new = run("src"), run("src_v3")
diffs = [(k, old[k], new[k]) for k in old if old[k] != new[k]]
print(f"{len(old)} Fragen, {len(diffs)} Unterschiede")
for k, o, n in diffs:
    print(f"\n[{k}] {o['q']}")
    for key in o:
        if o[key] != n[key] and key != "q":
            print(f"   {key}: {o[key]!r} -> {n[key]!r}")
