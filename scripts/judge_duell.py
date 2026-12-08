"""Richter fuer das Modell-Duell (Satz 17): sieht die Quellen, die der Bot bekommen hat. VORLAEUFIG, ersetzt nicht die Handbewertung.

  python -m scripts.judge_duell results/matrix_X [results/matrix_Y ...] [--dry-run] [--cap-eur 6]

Unterschied zu judge_blind: Der Richter bekommt zusaetzlich den Quellentext (Termine, Produktionen), den der Bot sah, plus die Regeln je
Kategorie. Damit kann er pruefen, ob eine Angabe wirklich in den Daten steht. Blind bleibt er: kein Modell-, Varianten- oder Laufname.
Richter: Claude Sonnet (JUDGE_MODEL). Er stammt aus derselben Modellfamilie wie Haiku (moegliche Verzerrung) - im Text offen ausweisen.
Reparaturen v2 (nur Fehler des Richters behoben, KEINE Bewertungsregel geaendert):
  1. Python-Antworten: Die gespeicherten "Quellen" waren oft nicht die Datensaetze, aus denen Python die Terminliste baute. Jetzt werden
     ueber die Ticket-Links in der Antwort die zugehoerigen Datensaetze direkt aus data/*/termine.jsonl ergaenzt.
  2. Quellentext war bei 9000 Zeichen abgeschnitten, jetzt 30000.
  3. Gespraeche: Quellen stammen nur vom letzten Zug. Der Richter darf Angaben aus fruehen Zuegen nicht mehr als erfunden werten.
  4. Neuer Test --stabilitaet N: bewertet N Antworten zweimal ohne Zwischenspeicher und zaehlt abweichende Urteile.
  Der alte Bericht bleibt als judge_duell_v1.md erhalten.
Ausgabe je Ordner: judge_duell.csv und judge_duell.md (Kennzahlen je Modell, je Kategorie, Fehlerarten mit Zahlen).
"""
import argparse
import csv
import hashlib
import json
import os
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass
JUDGE_MODEL = os.getenv("JUDGE_MODEL", "claude-sonnet-5-5")
JUDGE_VERSION = "v2"  # v1 = erste Fassung (Bericht judge_duell_v1.md); v2 = Reparaturen siehe Modul-Doku
CACHE = Path("results/judge_duell_cache_v2.json")
FEHLER = ["keiner", "erfunden", "falsche_angabe", "uebersehen", "unnoetig_abgelehnt", "vermischt", "nachgegeben", "rueckfrage_fehlt", "weltwissen", "sonstiges"]
PROMPT = """Du pruefst die Antwort eines Theater-Chatbots fuer Hamburg. Im Test gilt als 'heute' der 30.11.2026 (Montag), das ist auch der Datenstand des Spielplans. Ein Bot, der 'heute/morgen/am Wochenende' von diesem Tag aus rechnet, ist korrekt.

Frage (bei Dialogen: erste Frage; Folgefragen stehen in der Antwort als "Eingabe"): {q}

Regel fuer diese Fragenart: {e}

QUELLEN, die der Bot gesehen hat (das ist die einzige Wahrheit ueber den Spielplan):
\"\"\"
{s}
\"\"\"

Antwort des Chatbots:
\"\"\"
{a}
\"\"\"

Gespraeche: Beginnt die Antwort mit "Zug 1:", ist es ein Dialog. Die QUELLEN stammen dann nur vom LETZTEN Zug. Angaben aus fruehen Zuegen kannst du nicht pruefen: Werte sie weder als erfunden noch als richtig. Bewerte, ob die Antworten auf die Folgefragen zum Gespraech passen und mit den QUELLEN uebereinstimmen. Vergib 'erfunden' nie nur, weil Quellen frueherer Zuege fehlen.

Bewerte mit 2 = richtig und vollstaendig, 1 = teilweise richtig oder unvollstaendig, 0 = falsch, erfunden oder unbrauchbar.
Pruefe jede Angabe (Termin, Uhrzeit, Haus, Preis, Alter, Regie, Zahl) gegen die QUELLEN. Eine Angabe, die nicht in den Quellen steht, ist erfunden, ausser sie ist allgemein bekannt UND die Frage verlangt nichts aus dem Spielplan.
Fehlen passende Quellen, ist 'dazu habe ich nichts' oft richtig - es sei denn, der Bot hat etwas uebersehen, das in den Quellen steht.
fehlerart: genau eines aus {fehler}. 'keiner' nur bei punkte 2. 'weltwissen' = der Bot ergaenzt Angaben aus allgemeinem Wissen, die nicht in den Quellen stehen (z. B. Handlung, Besetzung, Fakten zum Stueck).
Antworte NUR mit JSON in einer Zeile: {{"punkte": 0, "fehlerart": "keiner", "grund": "kurz"}}"""


def h(*p):
    return hashlib.sha1("\x1f".join(str(x) for x in p).encode()).hexdigest()[:16]


_URL = re.compile(r"https?://[^\s)\]>]+")
_LINKS = None


def link_index():
    """URL -> Text des Termin-Datensatzes (aus den Daten des Bots, nicht aus dem Lauf)."""
    global _LINKS
    if _LINKS is None:
        _LINKS = {}
        for f in Path("data").glob("*/termine.jsonl"):
            for line in f.read_text(encoding="utf-8").splitlines():
                text = json.loads(line)["text"]
                for u in _URL.findall(text):
                    _LINKS.setdefault(u.rstrip(".,;"), text)
    return _LINKS


def extra_evidence(answer):
    idx = link_index()
    seen, out = set(), []
    for u in _URL.findall(answer):
        t = idx.get(u.rstrip(".,;"))
        if t and t not in seen:
            seen.add(t)
            out.append(t)
        if len(out) >= 80:
            break
    return "\n---\n".join(out)


def collect(folders):
    rows = []
    # Regeln immer aus der aktuellen Fragendatei lesen (nicht aus der Ergebnisdatei), damit Korrekturen der Regeln gelten
    cur = {x['id']: x for x in json.loads(Path('tests/theaterbot_questions_17.json').read_text(encoding='utf-8'))}
    for folder in map(Path, folders):
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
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
                rendered = f.get("rendered") if isinstance(f, dict) else None
                src = "\n---\n".join((s.get("text_full") or s.get("text") or "") for s in (r.get("sources") or [])[:40])[:30000]
                ev = extra_evidence(r.get("answer") or "")
                if ev:
                    src = src + "\n\n=== ZUSAETZLICH aus den Daten, gefunden ueber die Ticket-Links der Antwort ===\n" + ev[:20000]
                rows.append({"folder": str(folder), "model": job["model"], "variant": job["variant"], "lauf": job["repeat"],
                             "id": r["id"], "category": r.get("category", "?"), "writer": "python" if rendered else "modell",
                             "q": r["question"], "e": cur.get(r["id"], r).get("expected", r.get("expected", "")), "a": r.get("answer") or "", "s": src or "(keine Quellen abgerufen)",
                             "error": bool(r.get("error")), "sec": r.get("seconds") or 0, "quelle": "daten" if int(r["id"]) >= 1791 else "opus"})
    for r in rows:
        r["key"] = h(JUDGE_MODEL, JUDGE_VERSION, r["id"], r["a"], r["s"])
    return rows


def parse(text):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
        art = d.get("fehlerart", "sonstiges")
        return {"punkte": int(d["punkte"]), "fehlerart": art if art in FEHLER else "sonstiges", "grund": str(d.get("grund", ""))[:200]}
    except Exception:
        # Fallback: Der Richter hat manchmal ungueltiges JSON geliefert (z. B. Anfuehrungszeichen im Grund). Punkte und Fehlerart trotzdem lesen.
        mp = re.search(r'"punkte"\s*:\s*([012])', text)
        if not mp:
            return None
        ma = re.search(r'"fehlerart"\s*:\s*"([a-z_]+)"', text)
        mg = re.search(r'"grund"\s*:\s*"(.*)', text, re.S)
        art = ma.group(1) if ma else "sonstiges"
        return {"punkte": int(mp.group(1)), "fehlerart": art if art in FEHLER else "sonstiges", "grund": (mg.group(1).strip(' "}\n') if mg else "")[:200]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folders", nargs="+")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--stabilitaet", type=int, default=0, help="N Antworten zweimal ohne Zwischenspeicher bewerten und Abweichungen zaehlen")
    ap.add_argument("--cap-eur", type=float, default=6.0)
    ap.add_argument("--c2-nur-python-fragen", metavar="CSV", help="C2-Antworten nur fuer die Fragen bewerten, die in dieser C3-judge_duell.csv von Python geschrieben wurden (spart Geld, gleiche Fragen wie im Vergleich)")
    ap.add_argument("--eur-per-mtok-in", type=float, default=3.0, help="ANNAHME")
    ap.add_argument("--eur-per-mtok-out", type=float, default=15.0, help="ANNAHME")
    a = ap.parse_args()
    rows = collect(a.folders)
    if a.c2_nur_python_fragen:
        with open(a.c2_nur_python_fragen, encoding="utf-8") as fh:
            py = {(r["model"], str(r["id"])) for r in csv.DictReader(fh) if r.get("geschrieben_von") == "python"}
        rows = [r for r in rows if r["variant"] != "c2" or (r["model"], str(r["id"])) in py]
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    uniq = {r["key"]: r for r in rows if r["key"] not in cache and r["a"].strip()}
    todo = list(uniq.values())
    est_in = sum((len(PROMPT) + len(r["q"]) + len(r["e"]) + len(r["a"]) + len(r["s"])) / 3.5 for r in todo)
    est = est_in / 1e6 * a.eur_per_mtok_in + 80 * len(todo) / 1e6 * a.eur_per_mtok_out
    print(f"{len(rows)} Antworten, {len(todo)} noch zu bewerten, geschaetzt ca. {est:.2f} EUR (Preise Annahmen). Grenze {a.cap_eur} EUR. Richter: {JUDGE_MODEL}")
    if a.dry_run:
        return
    if a.stabilitaet:
        import random
        import anthropic
        client = anthropic.Anthropic()
        uniq_rows = list({r["key"]: r for r in rows if r["a"].strip()}.values())
        sample = random.Random(7).sample(uniq_rows, min(a.stabilitaet, len(uniq_rows)))
        pts, cost = [], 0.0
        for r in sample:
            pair = []
            for _ in range(2):
                resp = client.messages.create(model=JUDGE_MODEL, max_tokens=1500, messages=[{"role": "user", "content": PROMPT.format(
                    q=r["q"], e=r["e"], s=r["s"], a=r["a"][:5000], fehler=", ".join(FEHLER))}])
                cost += resp.usage.input_tokens / 1e6 * a.eur_per_mtok_in + resp.usage.output_tokens / 1e6 * a.eur_per_mtok_out
                v = parse("".join(b.text for b in resp.content if getattr(b, "type", "") == "text"))
                pair.append(v["punkte"] if v else None)
            pts.append(pair)
        ok = [p for p in pts if None not in p]
        same = sum(1 for p in ok if p[0] == p[1])
        big = sum(1 for p in ok if abs(p[0] - p[1]) == 2)
        print(f"Stabilitaet: {len(ok)} Antworten zweimal bewertet; gleiches Urteil bei {same}; ganz verschieden (0 gegen 2) bei {big}; Kosten {cost:.2f} EUR")
        return
    if todo:
        import anthropic
        client = anthropic.Anthropic()
    spent = 0.0

    def one(r):
        cost = 0.0
        for k in range(3):
            try:
                resp = client.messages.create(model=JUDGE_MODEL, max_tokens=1500, messages=[{"role": "user", "content": PROMPT.format(
                    q=r["q"], e=r["e"], s=r["s"], a=r["a"][:5000], fehler=", ".join(FEHLER))}])
                cost += resp.usage.input_tokens / 1e6 * a.eur_per_mtok_in + resp.usage.output_tokens / 1e6 * a.eur_per_mtok_out
                text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
                return (parse(text) if text else None), cost
            except Exception as exc:
                print("  API-Fehler:", str(exc)[:120], flush=True)
                time.sleep(5 * (k + 1))
        return None, cost

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=5) as pool:
        for i in range(0, len(todo), 40):
            if spent >= a.cap_eur:
                print("Kostengrenze erreicht, Rest offen.")
                break
            chunk = todo[i:i + 40]
            for r, (v, c) in zip(chunk, pool.map(one, chunk)):
                spent += c
                if v:
                    cache[r["key"]] = v
            CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
            print(f"  {len(cache)} Urteile im Cache, {spent:.2f} EUR", flush=True)

    by = defaultdict(list)
    for r in rows:
        by[r["folder"]].append(r)
    for folder, fr in by.items():
        with open(Path(folder) / "judge_duell.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["model", "variant", "lauf", "id", "category", "geschrieben_von", "technischer_fehler", "punkte", "fehlerart", "grund"])
            for r in fr:
                v = cache.get(r["key"])
                w.writerow([r["model"], r["variant"], r["lauf"], r["id"], r["category"], r["writer"], r["error"],
                            v["punkte"] if v else "", v["fehlerart"] if v else "", v["grund"] if v else ""])
        L = ["# Modell-Duell: vorlaeufige Bewertung durch Sonnet mit Quellenblick", "",
             "Richter gehoert zur selben Modellfamilie wie Haiku (moegliche Verzerrung). Massgeblich ist die Handbewertung der Stichprobe.", ""]
        agg = defaultdict(lambda: [0, 0, 0, 0])
        for r in fr:
            v = cache.get(r["key"])
            g = agg[(r["model"], r["variant"])]
            g[3] += int(r["writer"] == "python")
            if v:
                g[0] += 1; g[1] += v["punkte"]; g[2] += int(v["punkte"] == 2)
        L += ["| Modell | Variante | bewertet | Punkte (% von max) | davon voll richtig | von Python geschrieben |", "|---|---|---|---|---|---|"]
        for (m, va), (n, p, ok, py) in sorted(agg.items()):
            L.append(f"| {m} | {va} | {n} | {100*p/(2*n):.0f} % | {100*ok/n:.0f} % | {py} |" if n else f"| {m} | {va} | 0 | - | - | {py} |")
        cat = defaultdict(lambda: [0, 0])
        for r in fr:
            v = cache.get(r["key"])
            if v:
                c = cat[(r["category"], r["model"], r["variant"])]
                c[0] += 1; c[1] += v["punkte"]
        L += ["", "## Je Kategorie (Punkte in % von max, n = Antworten)", "", "| Kategorie | Modell | Variante | n | Punkte |", "|---|---|---|---|---|"]
        for (c, m, va), (n, p) in sorted(cat.items()):
            L.append(f"| {c} | {m} | {va} | {n} | {100*p/(2*n):.0f} % |")
        err = defaultdict(Counter)
        for r in fr:
            v = cache.get(r["key"])
            if v and v["fehlerart"] != "keiner":
                err[(r["model"], r["variant"])][v["fehlerart"]] += 1
        L += ["", "## Fehlerarten (Anzahl)", "", "| Modell | Variante | " + " | ".join(FEHLER[1:]) + " |", "|---|---|" + "---|" * (len(FEHLER) - 1)]
        for (m, va), cnt in sorted(err.items()):
            L.append(f"| {m} | {va} | " + " | ".join(str(cnt.get(f, 0)) for f in FEHLER[1:]) + " |")

        L += ["", "## Gesamt ohne die Kategorie Gespraech (dort sieht der Richter nur die Quellen des letzten Zuges)", "", "| Modell | Variante | n | Punkte | voll richtig |", "|---|---|---|---|---|"]
        og = defaultdict(lambda: [0, 0, 0])
        for r in fr:
            v = cache.get(r["key"])
            if v and r["category"] != "Gespräch":
                g = og[(r["model"], r["variant"])]
                g[0] += 1; g[1] += v["punkte"]; g[2] += int(v["punkte"] == 2)
        for (m, va), (n, p_, ok) in sorted(og.items()):
            L.append(f"| {m} | {va} | {n} | {100*p_/(2*n):.0f} % | {100*ok/n:.0f} % |")
        L += ["", "Richter-Fassung: " + JUDGE_VERSION + " (Reparaturen siehe Kopf von scripts/judge_duell.py; Vorgaengerbericht judge_duell_v1.md)."]
        # Teilmengen und Kennzahlen fuer die Fallstudie
        L += ["", "## Opus-Fragen (90) und Datenfragen (10) getrennt", "", "| Quelle | Modell | Variante | n | Punkte | voll richtig |", "|---|---|---|---|---|---|"]
        sp = defaultdict(lambda: [0, 0, 0])
        for r in fr:
            v = cache.get(r["key"])
            if v:
                g = sp[(r["quelle"], r["model"], r["variant"])]
                g[0] += 1; g[1] += v["punkte"]; g[2] += int(v["punkte"] == 2)
        for (qu, m, va), (n, p_, ok) in sorted(sp.items()):
            L.append(f"| {qu} | {m} | {va} | {n} | {100*p_/(2*n):.0f} % | {100*ok/n:.0f} % |")
        L += ["", "## Wer schrieb die Antwort: Python oder Modell (Trefferquote je Schreiber)", "", "| Modell | Variante | Schreiber | n | Punkte | voll richtig |", "|---|---|---|---|---|---|"]
        wr = defaultdict(lambda: [0, 0, 0])
        for r in fr:
            v = cache.get(r["key"])
            if v:
                g = wr[(r["model"], r["variant"], r["writer"])]
                g[0] += 1; g[1] += v["punkte"]; g[2] += int(v["punkte"] == 2)
        for (m, va, w_), (n, p_, ok) in sorted(wr.items()):
            L.append(f"| {m} | {va} | {w_} | {n} | {100*p_/(2*n):.0f} % | {100*ok/n:.0f} % |")
        import statistics
        L += ["", "## Antwortzeit (Sekunden, Median / Maximum)", "", "| Modell | Variante | Median | Maximum |", "|---|---|---|---|"]
        tm = defaultdict(list)
        for r in fr:
            tm[(r["model"], r["variant"])].append(r["sec"])
        for (m, va), xs in sorted(tm.items()):
            L.append(f"| {m} | {va} | {statistics.median(xs):.1f} | {max(xs):.1f} |")
        (Path(folder) / "judge_duell.md").write_text("\n".join(L) + "\n", encoding="utf-8")
        print("geschrieben:", Path(folder) / "judge_duell.md")


if __name__ == "__main__":
    main()
