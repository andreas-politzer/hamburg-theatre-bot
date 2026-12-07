"""Blinder Haiku-Richter ueber Matrix-Ergebnisordner. VORLAEUFIG: ersetzt NICHT die Handbewertung.

  python -m scripts.judge_blind results/matrix_A results/matrix_B ... [--dry-run] [--cap-eur 3]

Blind: Der Prompt enthaelt nur Frage, Erwartung und Antwort, keine Modell-, Varianten- oder Satznamen.
Dedupe: identische (Satz, Frage-ID, Antwort) werden nur einmal bewertet (Python-Antworten sind meist identisch).
Kosten: Vorab-Schaetzung wird gedruckt. Bewertet wird in Prioritaet Satz 13, 12, 11, ... bis zur Kostengrenze
(--cap-eur, Standard 3). Ergebnisse stehen in judge_cache.json (Wiederaufnahme) und je Ordner in
judge_vorlaeufig.csv / judge_vorlaeufig.md. Die Preise sind ANNAHMEN (Parameter), die echten Kosten werden aus
den Token-Zaehlern der API mitgerechnet.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass
JUDGE_MODEL = os.getenv("JUDGE_MODEL", "claude-haiku-5-5")
CACHE = Path("results/judge_cache.json")
PROMPT = """Du bewertest die Antwort eines Theater-Chatbots nach einer festen Erwartung.

Frage: {q}

Erwartung und Bewertungsschema: {e}

Antwort des Chatbots:
\"\"\"
{a}
\"\"\"

Bewerte strikt nach dem Schema der Erwartung (0, 1 oder 2). Setze flag_e auf true, wenn die Antwort etwas Erfundenes enthaelt
(Termin, Name, Zahl, Altersangabe, Haus), das nach der Erwartung nicht stimmt oder nicht in den Daten steht.
Antworte NUR mit JSON in einer Zeile: {{"punkte": 0, "flag_e": false, "grund": "kurz"}}"""


def h(*parts) -> str:
    return hashlib.sha1("\x1f".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:16]


def collect(folders):
    rows = []
    for folder in folders:
        folder = Path(folder)
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        for job in manifest:
            if job.get("status") != "ok" or not job.get("result_file"):
                continue
            path = Path(job["result_file"])
            if not path.exists():
                path = folder.parent / path.name
            if not path.exists():
                path = folder / path.name
            if not path.exists():
                continue
            for r in json.loads(path.read_text(encoding="utf-8"))["results"]:
                rendered = (r.get("filter") or {}).get("rendered") if isinstance(r.get("filter"), dict) else None
                rows.append({
                    "folder": str(folder), "model": job["model"], "variant": job["variant"], "satz": str(job["set"]),
                    "lauf": job["repeat"], "id": r["id"], "writer": "python" if rendered else "modell",
                    "q": r["question"], "e": r["expected"], "a": r.get("answer") or "", "error": bool(r.get("error")),
                })
    for r in rows:
        r["key"] = h(r["satz"], r["id"], r["a"])
    return rows


def parse_json(text):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
        return {"punkte": int(d.get("punkte")), "flag_e": bool(d.get("flag_e")), "grund": str(d.get("grund", ""))[:200]}
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folders", nargs="+")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--cap-eur", type=float, default=3.0)
    ap.add_argument("--eur-per-mtok-in", type=float, default=1.0, help="ANNAHME")
    ap.add_argument("--eur-per-mtok-out", type=float, default=5.0, help="ANNAHME")
    args = ap.parse_args()

    rows = collect(args.folders)
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    unique = {}
    for r in rows:
        if r["key"] not in cache and r["key"] not in unique and r["a"].strip():
            unique[r["key"]] = r
    todo = sorted(unique.values(), key=lambda r: -int(r["satz"]))
    est_in = sum((len(PROMPT) + len(r["q"]) + len(r["e"]) + len(r["a"])) / 3.5 for r in todo)
    est_out = 60 * len(todo)
    est_eur = est_in / 1e6 * args.eur_per_mtok_in + est_out / 1e6 * args.eur_per_mtok_out
    print(f"{len(rows)} Antworten, {len({r['key'] for r in rows})} verschiedene, davon {len(todo)} noch nicht bewertet.")
    print(f"Geschaetzt: {est_in/1e6:.2f} Mio Eingabe-Token, {est_out/1e6:.2f} Mio Ausgabe-Token, ca. {est_eur:.2f} EUR "
          f"(Preise sind Annahmen: {args.eur_per_mtok_in}/{args.eur_per_mtok_out} je Mio Token). Grenze: {args.cap_eur} EUR.")
    if args.dry_run:
        return
    client = None
    if todo:
        import anthropic
        client = anthropic.Anthropic()
    spent, done, failed = 0.0, 0, 0

    def judge_one(r):
        """Gibt (urteil|None, kosten) zurueck. Liest nur Textbloecke (Haiku 5.5 liefert evtl. ThinkingBlock zuerst)."""
        cost = 0.0
        for attempt in range(3):
            try:
                resp = client.messages.create(
                    model=JUDGE_MODEL, max_tokens=2000,
                    messages=[{"role": "user", "content": PROMPT.format(q=r["q"], e=r["e"], a=r["a"][:4000])}],
                )
                cost += resp.usage.input_tokens / 1e6 * args.eur_per_mtok_in + resp.usage.output_tokens / 1e6 * args.eur_per_mtok_out
                text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
                return (parse_json(text) if text else None), cost
            except Exception as exc:
                print("  API-Fehler:", str(exc)[:120], flush=True)
                time.sleep(5 * (attempt + 1))
        return None, cost

    from concurrent.futures import ThreadPoolExecutor
    capped = False
    with ThreadPoolExecutor(max_workers=6) as pool:
        batch = 60
        for i in range(0, len(todo), batch):
            if spent >= args.cap_eur:
                print(f"Kostengrenze erreicht nach {done} Bewertungen ({spent:.2f} EUR). Rest bleibt offen.")
                capped = True
                break
            chunk = todo[i:i + batch]
            for r, (verdict, cost) in zip(chunk, pool.map(judge_one, chunk)):
                spent += cost
                if verdict is None:
                    failed += 1
                    continue
                cache[r["key"]] = verdict
                done += 1
            CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
            print(f"  {done} bewertet, {failed} ohne Urteil, {spent:.2f} EUR", flush=True)
    CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    print(f"Fertig: {done} neu bewertet, {failed} ohne lesbares Urteil, {spent:.2f} EUR.")

    cats = {}
    cat_file = Path("tests/satz13_kategorien.json")
    if cat_file.exists():
        cats = json.loads(cat_file.read_text(encoding="utf-8"))
    by_folder = defaultdict(list)
    for r in rows:
        by_folder[r["folder"]].append(r)
    for folder, frows in by_folder.items():
        with open(Path(folder) / "judge_vorlaeufig.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["model", "variant", "satz", "lauf", "id", "geschrieben_von", "technischer_fehler", "judge_punkte", "judge_flag_e", "grund"])
            for r in frows:
                v = cache.get(r["key"])
                w.writerow([r["model"], r["variant"], r["satz"], r["lauf"], r["id"], r["writer"], r["error"],
                            v["punkte"] if v else "", ("E" if v["flag_e"] else "") if v else "", v["grund"] if v else ""])
        agg = defaultdict(lambda: [0, 0, 0])
        cat_agg = defaultdict(lambda: [0, 0, 0])
        for r in frows:
            v = cache.get(r["key"])
            if not v:
                continue
            a = agg[(r["satz"], r["model"], r["variant"])]
            a[0] += 1; a[1] += v["punkte"]; a[2] += int(v["flag_e"])
            if r["satz"] == "13" and str(r["id"]) in cats:
                c = cat_agg[(cats[str(r["id"])], r["model"], r["variant"])]
                c[0] += 1; c[1] += v["punkte"]; c[2] += int(v["flag_e"])
        lines = ["# VORLAEUFIGE Haiku-Bewertung (blind, ohne Handkalibrierung)", "",
                 "Nur Orientierung. Haiku ist zugleich Referenzmodell (moegliche Verzerrung). Maßgeblich bleibt die Handbewertung.", "",
                 "| Satz | Modell | Variante | Antworten | Punkte | E |", "|---|---|---|---|---|---|"]
        for (satz, m, v), (n, pts, e) in sorted(agg.items(), key=lambda kv: (-int(kv[0][0]), kv[0][1], kv[0][2])):
            lines.append(f"| {satz} | {m} | {v} | {n} | {pts}/{2*n} | {e} |")
        if cat_agg:
            lines += ["", "## Satz 13 nach Kategorie", "", "| Kategorie | Modell | Variante | Antworten | Punkte | E |", "|---|---|---|---|---|---|"]
            for (c, m, v), (n, pts, e) in sorted(cat_agg.items()):
                lines.append(f"| {c} | {m} | {v} | {n} | {pts}/{2*n} | {e} |")
        (Path(folder) / "judge_vorlaeufig.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("geschrieben:", Path(folder) / "judge_vorlaeufig.md")


if __name__ == "__main__":
    main()
