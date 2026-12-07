#!/bin/bash
# Rauchtest v5: nur Haiku, Saetze 16, 15, 14 (wenige Minuten, kein lokales Modell noetig).
cd "$(dirname "$0")" || exit 1
[ -f .venv/bin/activate ] && source .venv/bin/activate
python -u -m scripts.run_matrix --preset v5kurz --resume results/matrix_v5kurz_$(date +%H%M) 2>&1 | tee -a logs/kurz_v5.log
