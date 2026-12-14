"""Matrix-Laeufer: viele Testlaeufe nacheinander, ohne dass jemand daneben sitzen muss.

Beispiele (aus dem Projektordner):
    uv run python -m scripts.run_matrix --dry-run                      # nur anzeigen, was laufen wuerde
    uv run python -m scripts.run_matrix                                # Standard: Satz 4, 3 Modelle, c3+c2, 3 Wiederholungen
    uv run python -m scripts.run_matrix --preset gross                 # alles ueber alles (Satz 6,5,4; haiku, apertus, eurollm 8k)
    uv run python -m scripts.run_matrix --sets 1,2,3,4 --repeats 2
    uv run python -m scripts.run_matrix --resume results/matrix_<Zeitstempel>   # abgebrochenen Lauf fortsetzen

Was es tut: startet fuer lokale Modelle den llama-server selbst (und beendet ihn danach), ruft pro Job
`scripts.run_tests` in einem frischen Prozess auf, schreibt nach jedem Job ein Manifest (Fortsetzen moeglich)
und am Ende eine Uebersicht (Python-Anteil, Fehler, Stabilitaet ueber die Wiederholungen).
Bewertet wird weiterhin von Hand nach den festen Regeln.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORT = os.getenv("LOCAL_LLM_PORT", "8080")
API = f"http://localhost:{PORT}/v1/models"

SETS = {
    "1": "tests/theaterbot_questions.json",
    "2": "tests/theaterbot_questions_2.json",
    "3": "tests/theaterbot_questions_3.json",
    "4": "tests/theaterbot_questions_4.json",
    "5": "tests/theaterbot_questions_5.json",
    "6": "tests/theaterbot_questions_6.json",
    "7": "tests/theaterbot_questions_7.json",
    "8": "tests/theaterbot_questions_8.json",
    "9": "tests/theaterbot_questions_9.json",
    "10": "tests/theaterbot_questions_10.json",
    "11": "tests/theaterbot_questions_11.json",
    "12": "tests/theaterbot_questions_12.json",
    "13": "tests/theaterbot_questions_13.json",
    "14": "tests/theaterbot_questions_14.json",
    "16": "tests/theaterbot_questions_16.json",  # Einwort-Fragen, Aliase, falsche Voraussetzungen
    "15": "tests/theaterbot_questions_15.json",  # Dialoge (Folgeangebote), mehrere Zuege je Frage
    "17": "tests/theaterbot_questions_17.json",  # Modell-Duell: 90 unabhaengige Fragen (Opus) + 10 Faktenfragen aus den Daten
}
PRESETS = {
    # "gross": alles ueber alles. Satz 4 und 5 sind Dev-Saetze (darauf wurde abgestimmt), Satz 6 ist der frische Held-out-Satz.
    # "gross2": Hybridsuche (BM25), Regeln fuer Tippfehler/WE/Verneinung/Orte. Satz 8 ist der frische Held-out-Satz;
    # Satz 7 und 6 sind nach dem Bau dieser Fixes Dev-Saetze, Satz 5 und 4 dienen als Regressionspruefung.
    # "fix3": nur C3 (Produktvariante) nach den Fixes 804/806/611/612. Satz 9 ist der frische Held-out-Satz,
    # Satz 8, 7, 6 sind Dev-Saetze. EuroLLM laeuft de facto mit 4096 Token (Trainingskontext).
    # "final": kompletter Lauf mit dem eingefrorenen Code. Satz 10 ist der frische Held-out-Satz; Satz 9 bis 6 sind
    # Dev-Saetze (darauf wurde abgestimmt), Satz 5 und 4 sind Regressionspruefung. EuroLLM laeuft mit 4096 Token.
    # "final2": Lauf mit dem echten src/ nach den Fixes aus Satz 10. Satz 11 ist der frische Held-out-Satz; 10 bis 6 sind jetzt Dev-Saetze.
    "final2": {"sets": "11,10,9,8,7,6,5,4", "models": "haiku,apertus,eurollm8k", "variants": "c3,c2", "repeats": 3},
    # "final3": Lauf nach den Fixes aus Satz 11 (Altona Theater, Staedteliste). Satz 12 ist der frische Held-out-Satz; 11 bis 6 sind Dev-Saetze.
    "final3": {"sets": "12,11,10,9,8,7,6,5,4", "models": "haiku,apertus,eurollm8k", "variants": "c3,c2", "repeats": 3},
    # "final4": Nachtlauf auf dem Mac mit dem neuen src (v3: Stadtteil-Tabelle, Altersregel). Satz 13 ist der frische Held-out-Satz,
    # Satz 12 ist jetzt Dev-Satz, 11 bis 4 Regressionspruefung.
    # "haus": nur Mac, nur C3, mit Haus-Tabelle (src/houses.py). Satz 13 ist nicht mehr unberuehrt. Vergleich gegen final4.
    "haus": {"sets": "13,12,11,10,9,8,7,6,5,4", "models": "haiku,apertus,eurollm8k,ministral", "variants": "c3", "repeats": 2},
    # "v4": Hauptlauf auf dem Mac (nur C3, alle vier Modelle) mit dem Code vom 04.12. (Folgeangebote, Zielgruppe, Wochenregeln, Verb-Fix).
    # Satz 14 ist der frische Satz fuer die Neuerungen; 13 bis 4 sind Regressionspruefung. Vergleich gegen "haus"/final4.
    "v4": {"sets": "15,14,13,12,11,10,9,8,7,6,5,4", "models": "haiku,apertus,eurollm8k,ministral", "variants": "c3", "repeats": 2},
    # "v4colab": Colab-Gegenstueck zu "v4": Ministral und EuroLLM mit YaRN, nur C3, 3 Wiederholungen.
    "v4colab": {"sets": "15,14,13,12,11,10,9,8,7,6,5,4", "models": "ministral,eurollm_yarn", "variants": "c3", "repeats": 3},
    # "duell": Modell-Duell, nur Satz 17 (frisch, nie zum Abstimmen benutzt), C3 zweimal, C2 einmal (zwei Aufrufe).
    "duell": {"sets": "17", "models": "haiku,apertus,eurollm_yarn,ministral", "variants": "c3", "repeats": 2},
    "duellc2": {"sets": "17", "models": "haiku,apertus,eurollm_yarn,ministral", "variants": "c2", "repeats": 1},
    # "v5kurz": Rauchtest nach den vier Verbesserungen vom 07.12. (nur Haiku, Saetze 16 bis 14, 1 Wiederholung, wenige Minuten).
    "v5kurz": {"sets": "16,15,14", "models": "haiku", "variants": "c3", "repeats": 1},
    # "v5": Abschlusslauf auf dem Mac (alle vier Modelle, EuroLLM mit YaRN), Satz 16 ist frisch, 15 bis 4 Regressionspruefung.
    "v5": {"sets": "16,15,14,13,12,11,10,9,8,7,6,5,4", "models": "haiku,apertus,eurollm_yarn,ministral", "variants": "c3", "repeats": 2},
    # "v5colab": Colab-Gegenstueck zu "v5".
    "v5colab": {"sets": "16,15,14,13,12,11,10,9,8,7,6,5,4", "models": "ministral,eurollm_yarn", "variants": "c3", "repeats": 3},
    "final4": {"sets": "13,12,11,10,9,8,7,6,5,4", "models": "haiku,apertus,eurollm8k", "variants": "c3,c2", "repeats": 3},
    # "yarn": nur Colab. EuroLLM mit YaRN (Kontext 8192 statt 4096) auf dem EINGEFRORENEN alten src, Vergleich gegen Colab-Lauf matrix_20261203_125125.
    "yarn": {"sets": "12,11,10,9,8,7,6,5,4", "models": "eurollm_yarn", "variants": "c3,c2", "repeats": 3},
    # "satz13": nur Colab. Basislinie fuer Satz 13 auf dem EINGEFRORENEN alten src (vor v3).
    "satz13": {"sets": "13", "models": "haiku,apertus,eurollm8k,ministral", "variants": "c3,c2", "repeats": 3},
    # "ministral": nur Colab, EINGEFRORENER alter src, gleiche Saetze wie der Colab-Lauf vom 03.12. (12 bis 4) -> 1:1 vergleichbar.
    "ministral": {"sets": "12,11,10,9,8,7,6,5,4", "models": "ministral", "variants": "c3,c2", "repeats": 3},
    # "v3colab": nur Colab. Ministral und EuroLLM mit YaRN auf dem v3-Code inkl. Fix der Haeuserzahl in der Einleitung (Stadtteil-Listen).
    # Satz 13 ist hier KEIN frischer Held-out-Satz mehr (der Fix wurde nach Satz 13 gebaut); Vergleich gegen die Mac-Laeufe final4 (v3 ohne Fix).
    "v3colab": {"sets": "13,12,11,10,9,8,7,6,5,4", "models": "ministral,eurollm_yarn", "variants": "c3,c2", "repeats": 3},
    "final": {"sets": "10,9,8,7,6,5,4", "models": "haiku,apertus,eurollm8k", "variants": "c3,c2", "repeats": 3},
    "fix3": {"sets": "9,8,7,6", "models": "haiku,apertus,eurollm8k", "variants": "c3", "repeats": 3},
    "gross2": {"sets": "8,7,6,5,4", "models": "haiku,apertus,eurollm8k", "variants": "c3,c2", "repeats": 3},
    "gross": {"sets": "6,5,4", "models": "haiku,apertus,eurollm8k", "variants": "c3,c2", "repeats": 3},
}
MODELS = {
    "haiku": {"backend": "haiku", "expect": None, "cmd": None},
    "apertus": {
        "backend": "local", "expect": "apertus",
        "cmd": ["-hf", "jondale/Apertus-8B-Instruct-2509-GGUF:Q4_K_M", "-c", "16384", "-np", "1", "--port", PORT],
    },
    "eurollm": {
        "backend": "local", "expect": "eurollm",
        "cmd": ["-hf", "lmstudio-community/EuroLLM-9B-Instruct-GGUF:Q4_K_M", "-c", "4096", "-np", "1", "--port", PORT],
    },
    # wie eurollm, aber mit 8192 Tokens Kontext (4096 reicht fuer die laengeren Prompts nicht)
    "eurollm8k": {
        "backend": "local", "expect": "eurollm",
        "cmd": ["-hf", "lmstudio-community/EuroLLM-9B-Instruct-GGUF:Q4_K_M", "-c", "8192", "-np", "1", "--port", PORT],
    },
    # Ministral 3 8B (Mistral AI, Apache 2.0). --jinja: eingebettetes Chat-Template; --no-mmproj: kein Vision-Teil laden
    "ministral": {
        "backend": "local", "expect": "ministral",
        "cmd": ["-hf", "mistralai/Ministral-3-8B-Instruct-2512-GGUF:Q4_K_M", "-c", "16384", "-np", "1", "--port", PORT,
                "--jinja", "--no-mmproj"],
    },
    # EuroLLM mit YaRN-Skalierung: Trainingskontext 4096, hochskaliert auf 8192
    "eurollm_yarn": {
        "backend": "local", "expect": "eurollm",
        "cmd": ["-hf", "lmstudio-community/EuroLLM-9B-Instruct-GGUF:Q4_K_M", "-c", "8192", "-np", "1", "--port", PORT,
                "--rope-scaling", "yarn", "--rope-scale", "2", "--yarn-orig-ctx", "4096"],
    },
}
# Grobe Schaetzung in Minuten pro Lauf (nur fuer die Anzeige)
MINUTES = {("haiku", "c3"): 2, ("haiku", "c2"): 2, ("apertus", "c3"): 9, ("apertus", "c2"): 14,
           ("eurollm", "c3"): 8, ("eurollm", "c2"): 12,
           ("eurollm8k", "c3"): 8, ("eurollm8k", "c2"): 14, ("ministral", "c3"): 9, ("ministral", "c2"): 14, ("eurollm_yarn", "c3"): 8, ("eurollm_yarn", "c2"): 14}
JOB_TIMEOUT = 5 * 60 * 60
SERVER_START_TIMEOUT = 20 * 60


def probe() -> str | None:
    """Welches Modell antwortet auf dem Port? None, wenn keiner."""
    try:
        with urllib.request.urlopen(API, timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return json.dumps(data).lower()
    except Exception:
        return None


class Server:
    def __init__(self, model_id: str):
        self.model_id = model_id
        self.proc: subprocess.Popen | None = None
        self.own = False

    def start(self) -> bool:
        expect = MODELS[self.model_id]["expect"]
        current = probe()
        if current is not None:
            if expect in current:
                # Ein fremder Server darf nur genutzt werden, wenn sein Kontext zum Modell dieses Laufs passt
                # (sonst laufen z. B. 4096 statt 8192 Token und lange Fragen scheitern).
                cmd = MODELS[self.model_id]["cmd"]
                want = cmd[cmd.index("-c") + 1] if "-c" in cmd else None
                try:
                    with urllib.request.urlopen(f"http://localhost:{PORT}/props", timeout=3) as resp:
                        have = str(json.loads(resp.read().decode("utf-8"))["default_generation_settings"]["n_ctx"])
                except Exception:
                    have = None
                if want and have and have != want:
                    print(f"  FEHLER: Auf Port {PORT} laeuft {self.model_id} mit Kontext {have}, dieser Lauf braucht {want}. Bitte den Server beenden.")
                    return False
                print(f"  Server mit {self.model_id} laeuft schon (Kontext {have}), wird mitbenutzt.")
                return True
            print(f"  FEHLER: Auf Port {PORT} laeuft schon ein anderer Server. Bitte beenden, dann erneut starten.")
            return False
        binary = os.getenv("LLAMA_SERVER") or shutil.which("llama-server")  # LLAMA_SERVER: Pfad, z. B. in Colab
        if not binary:
            print("  FEHLER: llama-server nicht gefunden (brew install llama.cpp).")
            return False
        (ROOT / "logs").mkdir(exist_ok=True)
        log = open(ROOT / "logs" / "llama_server_matrix.log", "ab")
        self.proc = subprocess.Popen([binary, *MODELS[self.model_id]["cmd"], *os.getenv("LLAMA_EXTRA_ARGS", "").split()], stdout=log,
                                     stderr=subprocess.STDOUT, start_new_session=True)
        self.own = True
        start = time.time()
        while time.time() - start < SERVER_START_TIMEOUT:
            if self.proc.poll() is not None:
                print("  FEHLER: llama-server hat sich beendet (siehe logs/llama_server_matrix.log).")
                return False
            state = probe()
            if state is not None and expect in state:
                print(f"  {self.model_id} bereit nach {int(time.time() - start)} s.")
                return True
            time.sleep(5)
        print("  FEHLER: Server wurde nicht rechtzeitig bereit.")
        self.stop()
        return False

    def alive(self) -> bool:
        state = probe()
        return state is not None and MODELS[self.model_id]["expect"] in state

    def stop(self) -> None:
        if self.own and self.proc and self.proc.poll() is None:
            try:
                os.killpg(os.getpgid(self.proc.pid), signal.SIGTERM)
                self.proc.wait(timeout=30)
            except Exception:
                try:
                    os.killpg(os.getpgid(self.proc.pid), signal.SIGKILL)
                except Exception:
                    pass
        self.proc = None
        self.own = False


def build_jobs(models, variants, sets, repeats):
    return [
        {"model": m, "variant": v, "set": s, "repeat": r}
        for m in models for v in variants for s in sets for r in range(1, repeats + 1)
    ]


def job_key(job) -> str:
    return f"{job['model']}|{job['variant']}|{job['set']}|{job['repeat']}"


def run_job(job, out_dir: Path) -> dict:
    model = MODELS[job["model"]]
    env = dict(os.environ)
    env.update({"THEATERBOT_LLM": model["backend"], "THEATERBOT_VARIANT": job["variant"],
                "THEATERBOT_RUN_TAG": f"r{job['repeat']}"})
    log_path = out_dir / f"{job['model']}_{job['variant']}_satz{job['set']}_r{job['repeat']}.log"
    start = time.time()
    status, result_file = "fehler", None
    try:
        with open(log_path, "w", encoding="utf-8") as log:
            proc = subprocess.run([sys.executable, "-m", "scripts.run_tests", SETS[job["set"]]], cwd=ROOT, env=env,
                                  stdout=log, stderr=subprocess.STDOUT, timeout=JOB_TIMEOUT)
        text = log_path.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            if line.startswith("Gespeichert:"):
                result_file = line.split("Gespeichert:", 1)[1].strip()
        status = "ok" if proc.returncode == 0 and result_file else "fehler"
    except subprocess.TimeoutExpired:
        status = "timeout"
    return {**job, "status": status, "result_file": result_file, "log": str(log_path),
            "minutes": round((time.time() - start) / 60, 1)}


def summarise(entries, out_dir: Path) -> None:
    lines = ["# Matrix-Uebersicht", "", f"Erstellt: {datetime.now():%d.%m.%Y %H:%M}", "",
             "| Modell | Variante | Satz | Lauf | Status | Minuten | Fragen | Python schrieb | Fehler (technisch) |",
             "|---|---|---|---|---|---|---|---|---|"]
    groups: dict[tuple, list] = {}
    for e in entries:
        py = err = n = "-"
        if e.get("result_file") and Path(e["result_file"]).exists():
            data = json.loads(Path(e["result_file"]).read_text(encoding="utf-8"))
            res = data["results"]
            n = len(res)
            py = sum(1 for r in res if (r.get("filter") or {}).get("rendered"))
            err = sum(1 for r in res if r.get("error"))
            groups.setdefault((e["model"], e["variant"], e["set"]), []).append(res)
        lines.append(f"| {e['model']} | {e['variant']} | {e['set']} | {e['repeat']} | {e['status']} | {e['minutes']} | {n} | {py} | {err} |")
    lines += ["", "## Stabilitaet ueber die Wiederholungen", "",
              "Pro Frage: identische Antwort in allen Wiederholungen? Nur abweichende Antworten muessen einzeln bewertet werden.", "",
              "| Modell | Variante | Satz | Wiederholungen | Fragen mit identischer Antwort | Fragen mit abweichenden Antworten |", "|---|---|---|---|---|---|"]
    for (m, v, s), runs in sorted(groups.items()):
        if len(runs) < 2:
            continue
        ids = [q["id"] for q in runs[0]]
        same, diff = 0, []
        for qid in ids:
            answers = {next((q["answer"] for q in run if q["id"] == qid), None) for run in runs}
            if len(answers) == 1:
                same += 1
            else:
                diff.append(qid)
        lines.append(f"| {m} | {v} | {s} | {len(runs)} | {same} von {len(ids)} | {', '.join(map(str, diff)) or '-'} |")
    (out_dir / "uebersicht.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sets", default="4", help="Fragensaetze, kommagetrennt (1-5). Standard: 4")
    ap.add_argument("--models", default="haiku,apertus,eurollm")
    ap.add_argument("--variants", default="c3,c2")
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--preset", choices=sorted(PRESETS), help="Fertige Auswahl, z. B. gross")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--resume", help="Ordner eines frueheren Matrix-Laufs fortsetzen")
    args = ap.parse_args()
    if args.preset:
        preset = PRESETS[args.preset]
        args.sets, args.models, args.variants, args.repeats = preset["sets"], preset["models"], preset["variants"], preset["repeats"]

    models = [m.strip() for m in args.models.split(",") if m.strip()]
    variants = [v.strip().lower() for v in args.variants.split(",") if v.strip()]
    sets = [s.strip() for s in args.sets.split(",") if s.strip()]
    for m in models:
        if m not in MODELS:
            sys.exit(f"Unbekanntes Modell: {m}")
    for s in sets:
        if s not in SETS or not (ROOT / SETS[s]).exists():
            sys.exit(f"Fragensatz {s} nicht gefunden: {SETS.get(s)}")

    jobs = build_jobs(models, variants, sets, args.repeats)
    total = sum(MINUTES.get((j["model"], j["variant"]), 10) for j in jobs)
    print(f"{len(jobs)} Laeufe geplant, grob geschaetzt {total // 60} h {total % 60} min.")
    for m in models:
        n = sum(1 for j in jobs if j["model"] == m)
        print(f"  {m}: {n} Laeufe ({', '.join(variants)}; Saetze {','.join(sets)}; {args.repeats}x)")
    if args.dry_run:
        return

    out_dir = Path(args.resume) if args.resume else ROOT / "results" / f"matrix_{datetime.now():%Y%m%d_%H%M%S}"
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "manifest.json"
    entries = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else []
    done = {job_key(e) for e in entries if e["status"] == "ok"}
    entries = [e for e in entries if e["status"] == "ok"]

    if sys.platform == "darwin" and shutil.which("caffeinate"):
        subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])  # Mac bleibt wach, solange dieses Skript laeuft
        print("Mac bleibt wach (caffeinate). Deckel offen lassen und am Strom bleiben.")

    server: Server | None = None
    try:
        for model in models:
            todo = [j for j in jobs if j["model"] == model and job_key(j) not in done]
            if not todo:
                continue
            print(f"\n=== {model}: {len(todo)} Laeufe ===")
            if MODELS[model]["backend"] == "local":
                server = Server(model)
                if not server.start():
                    for j in todo:
                        entries.append({**j, "status": "server_fehler", "result_file": None, "log": None, "minutes": 0})
                    manifest_path.write_text(json.dumps(entries, indent=1), encoding="utf-8")
                    server = None
                    continue
            for j in todo:
                if server and not server.alive():
                    print("  Server antwortet nicht, Neustart ...")
                    server.stop()
                    if not server.start():
                        entries.append({**j, "status": "server_fehler", "result_file": None, "log": None, "minutes": 0})
                        continue
                print(f"  [{datetime.now():%H:%M}] {model} {j['variant']} Satz {j['set']} Lauf {j['repeat']} ...", flush=True)
                entry = run_job(j, out_dir)
                entries.append(entry)
                manifest_path.write_text(json.dumps(entries, indent=1), encoding="utf-8")
                print(f"      -> {entry['status']} nach {entry['minutes']} min", flush=True)
            if server:
                server.stop()
                server = None
    finally:
        if server:
            server.stop()
        manifest_path.write_text(json.dumps(entries, indent=1), encoding="utf-8")
        summarise(entries, out_dir)
        print(f"\nFertig. Uebersicht: {out_dir / 'uebersicht.md'}")


if __name__ == "__main__":
    main()
