"""Kostenlose Pruefung ohne Richter: Stehen die Terminangaben in den Antworten wirklich in den Daten?

  python -m scripts.pruefe_termine results/matrix_X [results/matrix_Y ...]

Fuer jede Zeile einer Antwort, die eine Uhrzeit UND einen bekannten Stuecktitel nennt, wird geprueft, ob es in data/*/termine.jsonl
einen Termin dieses Stuecks mit dieser Uhrzeit gibt (und mit diesem Datum, falls die Zeile eines nennt). Zeilen ohne bekannten Titel
sind "nicht pruefbar" (ein erfundener Titel faellt hier durch das Raster; dafuer ist der Richter da). Kein Modell, keine Kosten.
Ergebnis je Ordner: pruefe_termine.md
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

TIME = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")
END = re.compile(r"(ende|endet|enden|bis)[^0-9]{0,20}\d{1,2}:\d{2}")
DATE = re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})?")


def load_events():
    ev = defaultdict(set)
    for f in Path("data").glob("*/termine.jsonl"):
        for line in f.read_text(encoding="utf-8").splitlines():
            m = json.loads(line)["metadata"]
            ev[m["production_name"].lower().strip()].add((m["date"], m["time"]))
    return ev


def clean(line):
    line = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", line)  # Links auf Linktext kuerzen
    return line.replace("**", "").lower()


def check(answer, ev, titles):
    ok = bad = unk = 0
    for raw in answer.splitlines():
        line = clean(raw)
        if not TIME.search(line):
            continue
        title = next((t for t in titles if t in line), None)
        if not title:
            unk += 1
            continue
        line = line.replace(title, " ")  # Titel wie "2:22" enthalten selbst eine Uhrzeit
        line = END.sub(" ", line)  # Endzeiten ("Ende 20:55", "endet um ...", "bis ...") sind keine Beginnzeiten
        times = ["%02d:%s" % (int(h), m) for h, m in TIME.findall(line)]
        if not times:
            continue
        dates = []
        for d, mo, y in DATE.findall(line):
            years = [y] if y else ["2026", "2027"]
            dates += ["%s-%02d-%02d" % (yy, int(mo), int(d)) for yy in years]
        for t in times:
            hit = any(tm == t and (not dates or dt in dates) for dt, tm in ev[title])
            if hit:
                ok += 1
            else:
                bad += 1
    return ok, bad, unk


def main():
    ev = load_events()
    titles = sorted((t for t in ev if len(t) >= 4), key=len, reverse=True)
    for folder in map(Path, sys.argv[1:]):
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        agg = defaultdict(lambda: [0, 0, 0, 0, 0])  # Antworten, ok, bad, unk, Antworten mit bad
        for job in manifest:
            if job.get("status") != "ok" or not job.get("result_file"):
                continue
            path = Path(job["result_file"])
            for cand in (path, folder.parent / path.name, folder / path.name):
                if cand.exists():
                    path = cand
                    break
            else:
                continue
            for r in json.loads(path.read_text(encoding="utf-8"))["results"]:
                f = r.get("filter")
                writer = "python" if (isinstance(f, dict) and f.get("rendered")) else "modell"
                ok, bad, unk = check(r.get("answer") or "", ev, titles)
                for key in ((job["model"], job["variant"], writer), (job["model"], job["variant"], "alle")):
                    g = agg[key]
                    g[0] += 1; g[1] += ok; g[2] += bad; g[3] += unk; g[4] += int(bad > 0)
        L = ["# Terminpruefung ohne Richter (kostenlos, gegen die Daten)", "",
             "Geprueft werden Zeilen mit Uhrzeit und bekanntem Stuecktitel. 'nicht in Daten' = es gibt keinen Termin dieses Stuecks mit dieser Uhrzeit (und diesem Datum, falls genannt).", "",
             "| Modell | Variante | Schreiber | Antworten | Zeilen geprueft | davon nicht in Daten | Antworten mit mindestens einer | Zeilen ohne bekannten Titel |",
             "|---|---|---|---|---|---|---|---|"]
        for (m, v, w), (n, ok, bad, unk, nb) in sorted(agg.items()):
            tot = ok + bad
            L.append(f"| {m} | {v} | {w} | {n} | {tot} | {bad} ({(100*bad/tot if tot else 0):.1f} %) | {nb} | {unk} |")
        (folder / "pruefe_termine.md").write_text("\n".join(L) + "\n", encoding="utf-8")
        print("\n".join(L))


if __name__ == "__main__":
    main()
