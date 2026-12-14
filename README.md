# Hamburg Theatre Bot

A schedule assistant for 12 Hamburg theatres, built as a bootcamp study project (WBS Coding School, AI Engineering).
It answers questions about performances, houses, districts, dates, times, casts and ticket links. It is also a test bed
for comparing a cloud model (Claude Haiku 5.5) with three open local European models (Apertus 8B, EuroLLM 9B,
Ministral 3 8B) on the same pipeline.

**Idea:** plain Python does the deterministic work (house, district, date, time, target group, lists, counts, empty,
past-date and out-of-scope answers, follow-up offers); the model only writes what is left (content questions, free
wording). The bot never takes a user's claim as a fact; for anything without data it says so.

## Case study

The full write-up of the model comparison (English: [docs/case_study.md](docs/case_study.md), Deutsch:
[docs/case_study.de.md](docs/case_study.de.md)) covers the setup, the 100-question final test, the counter-checks, the
failure patterns and the conclusions. The underlying result files are in [docs/evidence/](docs/evidence/).

## Results in short (final test: 100 questions, data snapshot 30 Nov 2026)

- **Overall score** (0-2 points per answer, judged blind by Claude Sonnet with the sources visible; the judge comes from
  the same family as Haiku, so the case study adds three counter-checks): Claude Haiku 5.5 80.5 %, Ministral 3 8B
  64.5 %, Apertus 8B 41 %, EuroLLM 9B 40 %.
- On the 10 easy questions with a clear answer in the data, all four score 85-100 %; on the 90 harder ones the field
  separates. The dividing line runs between Haiku/Ministral and Apertus/EuroLLM, not between cloud and local.
- The Python layer writes 33-38 of the 100 answers itself, in 1-3 seconds. It lifts the weakest model clearly, is
  neutral for Ministral and gives Haiku no advantage.
- Where a local model writes the answer, it takes typically 40-60 seconds on a MacBook Air (M4, 16 GB), against about
  6 seconds for Haiku in the cloud. The app does not stream, and a 150-second limit cuts off very long answers.
- A confidently wrong rule answer is worse than an honest "I don't know".
- EuroLLM-9B was trained with a 4,096-token context; `llama.cpp` caps it there even with `-c 8192`. Adding YaRN scaling
  (`--rope-scaling yarn --rope-scale 2 --yarn-orig-ctx 4096`) took context errors from 18-19 per run to 0.

**Conclusion:** for free-form questions, such a bot on local 8-9B models is not yet practical on a current laptop; for
tightly guided tasks with a rule layer it works. Choose the model to fit the task.

## Run locally

```bash
uv sync                # builds .venv from uv.lock (Python 3.12 from .python-version)
cp .env.example .env   # add your own ANTHROPIC_API_KEY
uv run python -m uvicorn api.app:app --host 127.0.0.1 --port 8000                      # real pipeline (data is included, see below)
THEATERBOT_MOCK=1 uv run python -m uvicorn api.app:app --host 127.0.0.1 --port 8000    # demo mode: canned answers, no data, no model
```

Open `http://127.0.0.1:8000`. Local models run through `llama.cpp` (`llama-server`) and are started from the UI; only
one local model fits in 16 GB at a time, switching takes 30-60 seconds (EuroLLM a bit longer). Do not start your own
`llama-server` on port 8080 while using the UI. After restarting the backend, reload the page.

### Data

The schedule data of the 12 houses (snapshot of 30 Nov 2026, read from their public schedule pages for this study
project) is part of the repository: `data/<house>/produktionen.jsonl` and `termine.jsonl`. You do not have to fetch
anything. On the first start the app builds the vector index (`local_storage/`, not in the repository) with the
embedding model `BAAI/bge-m3`; that downloads the model and takes a few minutes.

To refresh the data yourself, the scripts fetch the public sources and rebuild the documents (project folder). A fresh fetch differs from the snapshot and gives different results:

The first group below covers Thalia (its own JSON API), the second group the 11 other houses. Run `probe_houses.py` before `probe_houses_2.py`.

```bash
# Thalia (schedule and production details from its JSON API)
uv run python scripts/fetch_thalia.py
uv run python scripts/fetch_thalia_productions.py
uv run python scripts/build_thalia_documents.py

# The 11 other houses (raw pages, then one parser per house)
uv run python scripts/probe_houses.py
uv run python scripts/probe_houses_2.py   # extra month and detail pages: Schauspielhaus, Ernst Deutsch, Kammerspiele, Komoedie, Kampnagel
uv run python -m scripts.build_houses
```

Tests without a model (seconds, no cost): `uv run python -m tests.test_offers`.
Final test: `uv run python -m scripts.run_matrix --preset duell` (all four models, 100 questions), judge `scripts/judge_duell.py`,
check without a judge `scripts/pruefe_termine.py`, timing re-check `scripts/zeitcheck.py`.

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
- **Missing data:** the interval/break is stated for only a few productions; plots are missing for many.
- **Long lists** (over 40 events) show the first 40 and the total; very long lists with extra wishes still go to the model.
- **Follow-up dialogs** work for the bot's own offers ("yes", offer buttons); other follow-up questions depend on the model.
- Voice input uses the browser's Web Speech API; depending on the browser, audio may be processed by the browser vendor.

## Not in this repository

The raw fetches (`data/raw/`), the vector index (`local_storage/`), logs and the full run history (`results/`,
`logs/`) stay on my machine. The result files behind the case study are in `docs/evidence/`. The app is meant for
localhost only.

## Structure

`src/` pipeline (`rules.py`, `retriever.py`, `engine.py`, `render.py`, `offers.py`, `zielgruppe.py`, `houses.py`) ·
`api/` FastAPI backend (`docs/api_contract.md`, version 0.4) · `frontend/` web UI (chat, 4-model comparison, direct
event list) · `tests/` fixed test questions and offline tests · `scripts/` data, run and judge tools · `docs/` case study and evidence
