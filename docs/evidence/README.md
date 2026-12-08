# Evidence for the case study

Result files behind [docs/case_study.md](../case_study.md) (Deutsch: [case_study.de.md](../case_study.de.md)).
Final test: 100 questions (`tests/theaterbot_questions_17.json`), data snapshot 30 Nov 2026.

| File | What it is |
|---|---|
| `c3_<model>_answers.json` | All 100 answers per model, variant C3 (Python writes when the rule layer recognises the question, otherwise the model). Includes the sources, the time in seconds and the routing flag. Models: haiku, apertus, eurollm_yarn, ministral. |
| `c2_<model>_answers.json` | Variant C2 (the model writes everything; only house and date filters remain). EuroLLM is missing: its C2 run was aborted after 120 minutes. |
| `c3_judge_duell.csv` / `.md` | AI judge (Claude Sonnet, version v2): points 0-2, error type and a short reason per answer, plus the summary tables. |
| `c2_judge_duell.csv` / `.md` | Judge ratings for the C2 answers on the questions that Python wrote in C3. |
| `c3_pruefe_termine.md` / `c2_pruefe_termine.md` | Check without a judge: times and titles against the data (an approximation). |
| `c3_uebersicht.md` / `c2_uebersicht.md`, `c3_manifest.json` / `c2_manifest.json` | Run overview and manifest (status, duration per run). |
| `paarpruefung_schluessel.json` | Key for the 25 blind answer pairs of the hand rating (which answer was Python, which was the model). |

The scripts that produced these files: `scripts/run_matrix.py`, `scripts/judge_duell.py`, `scripts/pruefe_termine.py`,
`scripts/build_paarpruefung.py`, `scripts/zeitcheck.py`. The schedule data itself is not part of the repository.
