"""Auswertungshilfe fuer einen Matrix-Lauf.

  python -m scripts.auswertung vorlage results/matrix_XXXX     # erzeugt bewertung.csv und blind_stichprobe.md
  python -m scripts.auswertung auswerten results/matrix_XXXX   # liest bewertung.csv (punkte, flag_e) und rechnet

Neben den Gesamtpunkten wird der reine Modell-Subscore ausgewiesen: nur Antworten, die das Modell geschrieben hat
(nicht Python). Dazu die Stichprobe fuer die blinde Gegenbewertung ohne Modell- und Variantennamen.
"""
import csv
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

FIELDS = ["model", "variant", "satz", "lauf", "id", "geschrieben_von", "frage", "erwartet", "antwort", "punkte", "flag_e"]


def _writer_of(filter_info) -> str:
    rendered = (filter_info or {}).get("rendered") if isinstance(filter_info, dict) else None
    return "python" if rendered else "modell"


def vorlage(folder: Path):
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    rows = []
    for job in manifest:
        if job.get("status") != "ok" or not job.get("result_file"):
            continue
        path = Path(job["result_file"])
        if not path.exists():
            path = folder.parent / path.name
        data = json.loads(path.read_text(encoding="utf-8"))
        for r in data["results"]:
            rows.append({
                "model": job["model"], "variant": job["variant"], "satz": job["set"], "lauf": job["repeat"],
                "id": r["id"], "geschrieben_von": _writer_of(r.get("filter")), "frage": r["question"],
                "erwartet": r["expected"], "antwort": r["answer"], "punkte": "", "flag_e": "",
            })
    with open(folder / "bewertung.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    # Blinde Stichprobe: nur Modell-Antworten, Lauf 1, gemischt, ohne Modell- und Variantennamen.
    pool = [r for r in rows if r["geschrieben_von"] == "modell" and str(r["lauf"]) == "1"]
    random.Random(7).shuffle(pool)
    sample = pool[:15]
    lines = ["# Blinde Stichprobe (15 Antworten, ohne Modellnamen)", "",
             "Bewertung 0/1/2 plus Flag E (Erfindung) nach der jeweiligen Erwartung. Schluessel steht in bewertung.csv.", ""]
    for n, r in enumerate(sample, 1):
        lines += [f"## {n}. (Satz {r['satz']}, Frage {r['id']})", f"**Frage:** {r['frage']}", f"**Erwartet:** {r['erwartet']}",
                  f"**Antwort:**\n\n{r['antwort']}", "", "Punkte: __  E: __", ""]
    (folder / "blind_stichprobe.md").write_text("\n".join(lines), encoding="utf-8")
    (folder / "blind_schluessel.json").write_text(
        json.dumps([{"nr": n, "model": r["model"], "variant": r["variant"], "satz": r["satz"], "id": r["id"]}
                    for n, r in enumerate(sample, 1)], ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(rows)} Antworten in bewertung.csv, Stichprobe {len(sample)} in blind_stichprobe.md")


def auswerten(folder: Path):
    agg = defaultdict(lambda: {"n": 0, "pts": 0, "e": 0, "mn": 0, "mpts": 0, "me": 0})
    with open(folder / "bewertung.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["punkte"] == "":
                continue
            key = (r["satz"], r["model"], r["variant"])
            a = agg[key]
            pts, e = int(r["punkte"]), 1 if r["flag_e"].strip() else 0
            a["n"] += 1; a["pts"] += pts; a["e"] += e
            if r["geschrieben_von"] == "modell":
                a["mn"] += 1; a["mpts"] += pts; a["me"] += e
    out = ["| Satz | Modell | Variante | Fragen | Punkte | E | davon Modell: Fragen | Punkte | E |", "|---|---|---|---|---|---|---|---|---|"]
    for (satz, model, variant), a in sorted(agg.items()):
        out.append(f"| {satz} | {model} | {variant} | {a['n']} | {a['pts']}/{2 * a['n']} | {a['e']} | {a['mn']} | "
                   f"{a['mpts']}/{2 * a['mn']} | {a['me']} |")
    text = "\n".join(out)
    (folder / "auswertung.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("vorlage", "auswerten"):
        sys.exit(__doc__)
    (vorlage if sys.argv[1] == "vorlage" else auswerten)(Path(sys.argv[2]))
