"""Baut die Paarpruefung fuer die Handstichprobe (eine HTML-Datei, lokal) plus eine Schluesseldatei.

  python -m scripts.build_paarpruefung results/matrix_20261207_154211 results/matrix_20261207_210019

Pro Paar: dieselbe Frage, zwei Antworten (A und B) in gemischter Reihenfolge, ohne Angabe, wer sie schrieb (Python oder Modell) und
ohne Urteil des Richters. Andy waehlt: A besser / B besser / gleich gut / beide falsch. Wer A und B war, steht NUR in der Schluesseldatei
(results/paarpruefung_schluessel.json), nicht in der HTML-Datei.

Auswahl (feste Zufallszahl, nachvollziehbar):
  Haiku:   alle Fragen, bei denen der Richter 'Modell (C2) besser' sagte, plus 5 zufaellige 'gleich' mit verschiedenem Text.
  Apertus: alle Fragen mit 'Modell besser' plus gleich viele zufaellige 'Python besser'.
Die Kategorie Gespraech ist ausgenommen (der Richter sieht dort nur die Quellen des letzten Zuges).
Grenze: Die Auswahl ist absichtlich auf Faelle gelegt, in denen der Richter einen Unterschied sah. Sie sagt, ob Andy dem Richter dort zustimmt,
nicht wie haeufig der Unterschied insgesamt ist. Die Schreibweise (Liste gegen Fliesstext) kann die Herkunft trotzdem verraten.
"""
import csv
import json
import random
import sys
from pathlib import Path

from scripts.judge_duell import collect

SEED = 8
MAX_QUELLE = 2500


def read_csv(path):
    return {(r["model"], str(r["id"])): r for r in csv.DictReader(open(path, encoding="utf-8"))}


def main(c3_folder, c2_folder):
    rows = collect([c3_folder, c2_folder])
    by = {(r["folder"], r["model"], r["variant"], str(r["id"])): r for r in rows}
    c3 = read_csv(Path(c3_folder) / "judge_duell.csv")
    c2 = read_csv(Path(c2_folder) / "judge_duell.csv")
    rng = random.Random(SEED)

    def pts(d, k):
        v = d.get(k, {}).get("punkte", "")
        return int(v) if v != "" else None

    pairs = []
    for model, n_gleich in (("haiku", 5), ("apertus", 0)):
        py = [k for k, r in c3.items() if k[0] == model and r["geschrieben_von"] == "python" and r["category"] != "Gespräch"]
        model_besser, python_besser, gleich = [], [], []
        for k in sorted(py, key=lambda x: int(x[1])):
            a, b = pts(c3, k), pts(c2, k)
            if a is None or b is None:
                continue
            ra = by[(c3_folder, model, "c3", k[1])]
            rb = by.get((c2_folder, model, "c2", k[1]))
            if not rb or not ra["a"].strip() or not rb["a"].strip():
                continue
            if b > a:
                model_besser.append(k)
            elif a > b:
                python_besser.append(k)
            elif ra["a"].strip() != rb["a"].strip():
                gleich.append(k)
        pick = list(model_besser)
        if model == "apertus":
            pick += rng.sample(python_besser, min(len(model_besser), len(python_besser)))
        else:
            pick += rng.sample(gleich, min(n_gleich, len(gleich)))
        for k in pick:
            pairs.append((model, k[1], k in model_besser))

    rng.shuffle(pairs)
    items, key = [], []
    for i, (model, qid, mb) in enumerate(pairs, 1):
        rp = by[(c3_folder, model, "c3", qid)]
        rm = by[(c2_folder, model, "c2", qid)]
        flip = rng.random() < 0.5
        a, b = (rm, rp) if flip else (rp, rm)
        items.append({"nr": i, "id": qid, "frage": rp["q"], "erwartung": rp["e"],
                      "A": a["a"], "B": b["a"], "QA": a["s"][:MAX_QUELLE], "QB": b["s"][:MAX_QUELLE]})
        key.append({"nr": i, "id": qid, "modell": model, "A": "modell_c2" if flip else "python_c3", "B": "python_c3" if flip else "modell_c2",
                    "richter": "modell_besser" if mb else "python_besser_oder_gleich"})
    Path("results/paarpruefung_schluessel.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
    Path("results/paarpruefung.html").write_text(PAGE.replace("__DATA__", json.dumps(items, ensure_ascii=False).replace("</", "<\\/")), encoding="utf-8")
    print(f"{len(items)} Paare -> results/paarpruefung.html (Schluessel: results/paarpruefung_schluessel.json)")


PAGE = r"""<!doctype html><html lang="de"><head><meta charset="utf-8"><title>Paarpruefung Theaterbot</title>
<style>
body{font:15px/1.5 system-ui,sans-serif;max-width:1100px;margin:0 auto;padding:16px;background:#f6f5f2;color:#1b1b1b}
h1{font-size:20px}.hint{background:#fff7d6;border-radius:8px;padding:8px 12px;font-size:14px}
.q{background:#fff;border-radius:10px;padding:14px 16px;margin:18px 0;box-shadow:0 1px 3px #0002}
.q.done{border-left:5px solid #6a9f4f}
.q h2{font-size:17px;margin:0 0 4px}.exp{background:#eef5ea;border-left:4px solid #6a9f4f;padding:8px 10px;margin:10px 0;font-size:14px}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:12px}@media(max-width:800px){.cols{grid-template-columns:1fr}}
.a{border:1px solid #ddd;border-radius:8px;padding:10px 12px;background:#fcfcfc}.a b{font-size:13px;color:#555}
.txt{white-space:pre-wrap;font-size:14px;margin-top:6px}
details{margin-top:8px;font-size:12px;color:#444}details pre{white-space:pre-wrap;max-height:260px;overflow:auto;background:#f1f1f1;padding:6px;border-radius:6px}
.btns{margin-top:10px}.btns button{font-size:15px;padding:6px 14px;margin:0 6px 6px 0;border:1px solid #999;border-radius:6px;background:#fff;cursor:pointer}
.btns button.on{background:#222;color:#fff;border-color:#222}
textarea{width:100%;box-sizing:border-box;margin-top:6px;font:13px system-ui;min-height:28px}
#bar{position:sticky;top:0;background:#f6f5f2;padding:8px 0;z-index:5}
#out{width:100%;min-height:120px;font:12px monospace}
</style></head><body>
<div id="bar"><h1>Paarpruefung: welche Antwort ist inhaltlich besser?</h1>
<span id="count"></span> <button onclick="exportCsv()">Ergebnis als Text anzeigen und kopieren</button></div>
<p class="hint">Vergleiche pro Paar nur den <b>Inhalt</b>: Stimmen Termine, Uhrzeiten, Haeuser, Zahlen mit den Daten (ausklappbar unter jeder Antwort)? Ist die Frage beantwortet, oder wird ehrlich gesagt, was fehlt? Schreibstil, Laenge und Formatierung zaehlen nicht. Wenn du es ohne Recherche nicht entscheiden kannst, waehle "gleich gut" und schreib kurz "unklar" in die Notiz. Dein Stand wird im Browser gespeichert.</p>
<div id="list"></div>
<h2>Ergebnis</h2><textarea id="out" readonly></textarea>
<script>
const D=__DATA__;let S={};try{S=JSON.parse(localStorage.getItem("paar")||"{}")}catch(e){}
function save(){try{localStorage.setItem("paar",JSON.stringify(S))}catch(e){}}
function esc(t){return (t||"").replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]))}
function render(){const L=document.getElementById("list");L.innerHTML="";let done=0;
D.forEach(p=>{const s=S[p.nr]||{};if(s.w)done++;
const d=document.createElement("div");d.className="q"+(s.w?" done":"");
d.innerHTML=`<h2>Paar ${p.nr} von ${D.length} (Frage ${p.id}): ${esc(p.frage)}</h2>
<div class="exp"><b>Regel fuer diese Fragenart:</b> ${esc(p.erwartung)}</div>
<div class="cols"><div class="a"><b>Antwort A</b><div class="txt">${esc(p.A)}</div><details><summary>Daten zu A</summary><pre>${esc(p.QA)}</pre></details></div>
<div class="a"><b>Antwort B</b><div class="txt">${esc(p.B)}</div><details><summary>Daten zu B</summary><pre>${esc(p.QB)}</pre></details></div></div>
<div class="btns">${[["A","A besser"],["B","B besser"],["G","gleich gut"],["F","beide falsch"]].map(([k,t])=>`<button class="${s.w===k?"on":""}" onclick="pick(${p.nr},'${k}')">${t}</button>`).join("")}</div>
<textarea placeholder="Notiz (optional, z. B. unklar)" oninput="note(${p.nr},this.value)">${esc(s.n||"")}</textarea>`;L.appendChild(d)});
document.getElementById("count").textContent=done+" von "+D.length+" bewertet"}
function pick(n,w){S[n]=S[n]||{};S[n].w=w;save();const y=window.scrollY;render();window.scrollTo(0,y)}
function note(n,t){S[n]=S[n]||{};S[n].n=t;save()}
function exportCsv(){let t="nr;frage_id;wahl;notiz\n";D.forEach(p=>{const s=S[p.nr]||{};t+=[p.nr,p.id,s.w||"",(s.n||"").replace(/[;\n]/g," ")].join(";")+"\n"});
const o=document.getElementById("out");o.value=t;o.select();try{document.execCommand("copy")}catch(e){}}
render();
</script></body></html>"""

if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
