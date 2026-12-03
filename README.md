# Hamburg Theatre Bot

A schedule assistant for 12 Hamburg theatres, built as a bootcamp study project (WBS Coding School, AI Engineering).
It answers questions about performances, houses, dates, times, casts and ticket links, and it is used to compare
Claude Haiku (cloud) with local European models (Apertus 8B, EuroLLM 9B) on the same pipeline.

**Idea:** plain Python does the deterministic work (house, date, time, lists, empty and out-of-scope answers);
the model only writes what is left. Hand scoring (0/1/2, flag E for invented content) is the main evaluation.

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # add your own ANTHROPIC_API_KEY
THEATERBOT_MOCK=0 python -m uvicorn api.app:app --host 127.0.0.1 --port 8000
```

Local models run through `llama.cpp` (`llama-server`), started from the UI.

## Known limitations

- **Questions should be asked in German.** The UI is available in German and English, but the data, the rules layer
  and the prompts are German. English questions may be answered in German or match poorly; English query support
  is not implemented yet.
- Voice input uses the browser's Web Speech API; depending on the browser, audio may be processed by the browser vendor.

## Not in this repository

The schedule data and the vector index stay on my machine (`data/`, `local_storage/`).
You need to build them yourself with the scripts in `scripts/`. The app is meant for localhost only.

## Structure

`src/` RAG pipeline · `api/` FastAPI backend (`docs/api_contract.md`) · `frontend/` web UI · `tests/` fixed test questions · `scripts/` data and test tools
