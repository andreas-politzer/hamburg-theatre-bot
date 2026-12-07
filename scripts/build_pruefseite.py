"""Baut eine lesbare Pruefseite (eine HTML-Datei, lokal) fuer die Handbewertung.
  python -m scripts.build_pruefseite results/matrix_nacht_final4 13 [weitere_ordner...] -> results/pruefseite_satz13.html
Pro Frage: Erwartung, dann jede VERSCHIEDENE Antwort einmal, mit den Modellen/Varianten/Laeufen, die sie lieferten,
dem vorlaeufigen Haiku-Urteil und Knoepfen 0/1/2 + E + Notiz. Stand wird im Browser (localStorage) gespeichert,
Export als CSV zum Einfuegen in den Chat."""
import csv, hashlib, html, json, sys
from collections import OrderedDict
from pathlib import Path

def load(folders, satz):
    judge = {}
    for f in folders:
        p = Path(f) / "judge_vorlaeufig.csv"
        if p.exists():
            for r in csv.DictReader(open(p, encoding="utf-8")):
                judge[(f, r["model"], r["variant"], r["satz"], r["lauf"], r["id"])] = r
    qs = OrderedDict()
    for f in folders:
        folder = Path(f)
        for job in json.load(open(folder / "manifest.json", encoding="utf-8")):
            if str(job["set"]) != satz or job.get("status") != "ok" or not job.get("result_file"):
                continue
            path = Path(job["result_file"])
            if not path.exists():
                path = folder.parent / path.name
            if not path.exists():
                continue
            for r in json.load(open(path, encoding="utf-8"))["results"]:
                qid = str(r["id"])
                q = qs.setdefault(qid, {"id": qid, "question": r["question"], "type": r.get("type", ""), "expected": r["expected"], "answers": OrderedDict()})
                fl = r.get("filter") if isinstance(r.get("filter"), dict) else {}
                writer = "Python" if fl.get("rendered") else "Modell"
                ans = r.get("answer") or ""
                err = bool(r.get("error"))
                key = hashlib.sha1((ans + str(err)).encode()).hexdigest()[:10]
                a = q["answers"].setdefault(key, {"key": key, "text": ans, "error": r.get("error"), "writer": writer, "who": [], "judge": None})
                a["who"].append(f'{job["model"]} {job["variant"].upper()} L{job["repeat"]}')
                j = judge.get((f, job["model"], job["variant"], str(job["set"]), str(job["repeat"]), qid))
                if j and j.get("judge_punkte") != "" and a["judge"] is None:
                    a["judge"] = {"p": j["judge_punkte"], "e": bool(j["judge_flag_e"]), "grund": j["grund"]}
    out = []
    for q in qs.values():
        q["answers"] = list(q["answers"].values())
        out.append(q)
    return out

PAGE = r"""<!doctype html><html lang="de"><head><meta charset="utf-8"><title>Prüfseite Satz __SATZ__</title>
<style>
body{font:15px/1.5 system-ui,sans-serif;max-width:1000px;margin:0 auto;padding:16px;background:#f6f5f2;color:#1b1b1b}
h1{font-size:20px} .q{background:#fff;border-radius:10px;padding:14px 16px;margin:18px 0;box-shadow:0 1px 3px #0002}
.q h2{font-size:17px;margin:0 0 4px} .typ{color:#777;font-size:13px} .exp{background:#eef5ea;border-left:4px solid #6a9f4f;padding:8px 10px;margin:10px 0;font-size:14px}
.a{border:1px solid #ddd;border-radius:8px;padding:10px 12px;margin:10px 0;background:#fcfcfc}
.a.done{border-color:#6a9f4f;background:#f4faf1} .who{font-size:12px;color:#555;margin-bottom:6px}
.chip{display:inline-block;background:#e8e8ee;border-radius:10px;padding:1px 8px;margin:1px 3px 1px 0}
.chip.py{background:#dbe7ff}.chip.mo{background:#ffe9c7}.chip.er{background:#ffd0d0}
.txt{white-space:pre-wrap;font-size:14px;border-left:3px solid #ccc;padding-left:10px;margin:6px 0}
.judge{font-size:13px;color:#5a4a00;background:#fff7d6;padding:4px 8px;border-radius:6px;margin:6px 0}
.btns button{font-size:15px;padding:5px 14px;margin-right:6px;border:1px solid #999;border-radius:6px;background:#fff;cursor:pointer}
.btns button.on{background:#222;color:#fff;border-color:#222}.btns button.e.on{background:#b00020;border-color:#b00020}
textarea{width:100%;box-sizing:border-box;margin-top:6px;font:13px system-ui;min-height:28px}
#bar{position:sticky;top:0;background:#222;color:#fff;padding:8px 12px;border-radius:8px;display:flex;gap:12px;align-items:center;z-index:5}
#bar button{padding:5px 12px;border-radius:6px;border:0;cursor:pointer}
</style></head><body>
<div id="bar"><span id="prog"></span><button onclick="exportCsv()">Ergebnis als Text kopieren</button><span id="msg"></span></div>
<h1>Prüfseite Satz __SATZ__ — deine Handbewertung</h1>
<p>Pro Frage steht oben, was richtig wäre (grün, inkl. Bewertungsschema). Darunter jede <b>verschiedene</b> Antwort einmal; die Chips zeigen, welche Modelle/Läufe sie geliefert haben (blau = Python hat geschrieben, orange = Modell, rot = technischer Fehler). Das gelbe Feld ist das <i>vorläufige</i> Urteil des KI-Richters, nicht maßgeblich. Klick 0, 1 oder 2; „E“ = etwas Erfundenes. Dein Stand wird automatisch im Browser gespeichert.</p>
<div id="root"></div>
<script>
const DATA = __DATA__;
const KEY = "pruefseite_satz__SATZ__";
let S = {}; try { S = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (e) {}
const esc = s => String(s).replace(/[&<>]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]));
function save(){ try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) {} prog(); }
function prog(){ let n=0,d=0; DATA.forEach(q=>q.answers.forEach(a=>{n++; if(S[q.id+"|"+a.key] && S[q.id+"|"+a.key].p!==undefined) d++;})); document.getElementById("prog").textContent = d+" von "+n+" Antworten bewertet"; }
function setP(id,key,p){ const k=id+"|"+key; S[k]=S[k]||{}; S[k].p=p; save(); render(); }
function setE(id,key){ const k=id+"|"+key; S[k]=S[k]||{}; S[k].e=!S[k].e; save(); render(); }
function setN(id,key,v){ const k=id+"|"+key; S[k]=S[k]||{}; S[k].n=v; save(); }
function render(){
  const root=document.getElementById("root"); let h="";
  DATA.forEach(q=>{
    h+=`<div class="q"><h2>${q.id}: ${esc(q.question)}</h2><div class="typ">${esc(q.type)}</div><div class="exp"><b>Richtig wäre:</b> ${esc(q.expected)}</div>`;
    q.answers.forEach(a=>{
      const k=q.id+"|"+a.key, st=S[k]||{};
      const who=a.who.map(w=>`<span class="chip">${esc(w)}</span>`).join("");
      h+=`<div class="a ${st.p!==undefined?"done":""}"><div class="who"><span class="chip ${a.error?"er":a.writer=="Python"?"py":"mo"}">${a.error?"technischer Fehler":a.writer+" schrieb"}</span> ${a.who.length}× geliefert von: ${who}</div>`;
      h+=`<div class="txt">${esc(a.text||"(leer)")}${a.error?"\n["+esc(a.error)+"]":""}</div>`;
      if(a.judge) h+=`<div class="judge">KI-Richter (vorläufig): ${a.judge.p} Punkte${a.judge.e?", E":""} — ${esc(a.judge.grund)}</div>`;
      h+=`<div class="btns">`+[0,1,2].map(p=>`<button class="${st.p===p?"on":""}" onclick="setP('${q.id}','${a.key}',${p})">${p}</button>`).join("")+`<button class="e ${st.e?"on":""}" onclick="setE('${q.id}','${a.key}')">E erfunden</button></div>`;
      h+=`<textarea placeholder="Notiz (optional)" oninput="setN('${q.id}','${a.key}',this.value)">${esc(st.n||"")}</textarea></div>`;
    });
    h+=`</div>`;
  });
  root.innerHTML=h; prog();
}
function exportCsv(){
  const rows=["frage_id;antwort_key;gelieferte_von;punkte;E;notiz"];
  DATA.forEach(q=>q.answers.forEach(a=>{ const st=S[q.id+"|"+a.key]||{}; if(st.p===undefined) return;
    rows.push([q.id,a.key,a.who.join(" / "),st.p,st.e?"E":"",(st.n||"").replace(/[;\n]/g," ")].join(";")); }));
  const t=rows.join("\n");
  (navigator.clipboard?navigator.clipboard.writeText(t):Promise.reject()).then(()=>{document.getElementById("msg").textContent="kopiert, jetzt im Chat einfügen";},()=>{prompt("Bitte kopieren:",t);});
}
render();
</script></body></html>"""

def main():
    args = sys.argv[1:]
    satz, folders = args[1], [args[0]] + args[2:]
    data = load(folders, satz)
    page = PAGE.replace("__SATZ__", satz).replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    out = Path(f"results/pruefseite_satz{satz}.html")
    out.write_text(page, encoding="utf-8")
    n = sum(len(q["answers"]) for q in data)
    print(f"{len(data)} Fragen, {n} verschiedene Antworten -> {out}")

main()
