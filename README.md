# Hamburg Theatre Bot

A schedule assistant for 12 Hamburg theatres, built as a bootcamp study project (WBS Coding School, AI Engineering).
It answers questions about performances, houses, districts, dates, times, casts and ticket links. It is also a test bed
for comparing a cloud model (Claude Haiku 5.5) with three open local European models (Apertus 8B, EuroLLM 9B,
Ministral 3 8B) on the same pipeline.

**Idea:** plain Python does the deterministic work (house, district, date, time, target group, lists, counts, empty,
past-date and out-of-scope answers, follow-up offers); the model only writes what is left (content questions, free
wording). The bot never takes a user's claim as a fact; for anything without data it says so.

## Results in short (eval run of 7 Dec 2026)

- 158 test questions, 4 models, 2 repeats each (1,264 scored answers per run), 0 technical failures after the
  EuroLLM context fix.
- **84 % of the answers are written by Python**, 16 % by the model. That is why the four models score almost the same
  on schedule questions (preliminary blind score 79-81 % for all four; the blind judge cannot see the data, so it
  over-flags correct details as invented. Hand scoring remains the main evaluation).
- Real differences show up where data is missing. Example: "What is the plot of Peterchens Mondfahrt?" (no plot in the
  data). Haiku says it has no plot data, Ministral says so and sometimes adds world knowledge, Apertus invents a plot,
  EuroLLM mixes up details. This is the case the Python layer exists for.
- EuroLLM-9B was trained with a 4,096-token context; `llama.cpp` caps it there even with `-c 8192`. Adding YaRN scaling
  (`--rope-scaling yarn --rope-scale 2 --yarn-orig-ctx 4096`) took context errors from 18-19 per run to 0.

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # add your own ANTHROPIC_API_KEY
THEATERBOT_MOCK=0 python -m uvicorn api.app:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`. Local models run through `llama.cpp` (`llama-server`) and are started from the UI; only
one local model fits in 16 GB at a time, switching takes 30-60 seconds (EuroLLM a bit longer). Do not start your own
`llama-server` on port 8080 while using the UI. After restarting the backend, reload the page.

Tests without a model (seconds, no cost): `PYTHONPATH=. python tests/test_offers.py`.
Full runs: `python -m scripts.run_matrix --preset v5` (all four models), `scripts/judge_blind.py` for the blind judge.

## Known limitations

- **Questions should be asked in German.** The UI is available in German and English, but the data, the rules layer
  and the prompts are German. English query support is not implemented yet.
- **Static snapshot.** The data was read on 30 Nov 2026. Dates, times and houses change slowly; ticket status and
  prices do not, so the bot never promises availability.
- **Same title, different productions.** Two houses can play different adaptations of the same story (Peterchens
  Mondfahrt at Ernst Deutsch Theater and monsun.theater). Productions are not yet keyed by house and version, so
  descriptions can mix. Planned: separate versions and say so.
- **Free questions about authors and people** (e.g. "What do you have by Brecht?") are weak: without a match in the
  data the bot says so, but a model can still add unrelated items.
- **Missing data:** the interval/break is stated for only 13 of 405 productions; plots are missing for many.
- **Long lists** (over 40 events) show the first 40 and the total; very long lists with extra wishes still go to the model.
- **Follow-up dialogs** work for the bot's own offers ("yes", offer buttons); other follow-up questions depend on the model.
- Voice input uses the browser's Web Speech API; depending on the browser, audio may be processed by the browser vendor.

## Not in this repository

The schedule data and the vector index stay on my machine (`data/`, `local_storage/`), as do raw results and logs
(`results/`, `logs/`). You need to build the data yourself with the scripts in `scripts/`. The app is meant for
localhost only.

## Structure

`src/` pipeline (`rules.py`, `retriever.py`, `engine.py`, `render.py`, `offers.py`, `zielgruppe.py`, `houses.py`) ·
`api/` FastAPI backend (`docs/api_contract.md`, version 0.4) · `frontend/` web UI (chat, 4-model comparison, direct
event list) · `tests/` fixed test questions and offline tests · `scripts/` data, run and judge tools
