#!/bin/bash
# Abschlusslauf v5 auf dem Mac: C3, alle vier Modelle (EuroLLM mit YaRN), Saetze 16 bis 4, 2 Wiederholungen.
# Fertige Jobs werden uebersprungen (bei Abbruch einfach nochmal starten).
cd "$(dirname "$0")" || exit 1
[ -f .venv/bin/activate ] && source .venv/bin/activate
mkdir -p logs
if pgrep -f llama-server > /dev/null; then echo "FEHLER: Es laeuft noch ein llama-server. Bitte beenden (pkill -f llama-server) und neu starten."; exit 1; fi
OUT=results/matrix_v5
{
echo "$(date '+%d.%m. %H:%M') starte v5 -> $OUT"
python -u -m scripts.run_matrix --preset v5 --resume "$OUT"
echo "$(date '+%d.%m. %H:%M') beendet"
} 2>&1 | tee -a logs/nacht_v5.log
