"""Stellt die festen Testfragen (je Frage frische Unterhaltung) und speichert alles.

Aufruf (aus dem Projektordner, .venv aktiv):
    python -m scripts.run_tests

Ergebnis: results/run_<Zeitstempel>_<LLM>.json mit Antwort, Dauer und den
gefundenen Textstuecken pro Frage. Bewertet wird danach nach den festen Regeln.
"""
import json
import os
import sys
import time
from pathlib import Path
from datetime import datetime

from src.config import (
    EMBEDDING_MODEL_NAME,
    FILTER_LENIENT_PARSE,
    FILTER_VARIANT,
    QUESTIONS_PATH,
    RESULTS_PATH,
    SIMILARITY_TOP_K,
    USE_DATE_FILTER,
)
from src.engine import get_chat_engine, get_vector_store
from src.model_loader import active_llm_name, initialise_llm


def main() -> None:
    questions_file = Path(sys.argv[1]) if len(sys.argv) > 1 else QUESTIONS_PATH
    questions = json.loads(questions_file.read_text(encoding="utf-8"))
    index = get_vector_store()
    llm = initialise_llm()
    llm_name = active_llm_name()
    results = []
    for item in questions:
        engine = get_chat_engine(index, llm)
        start = time.time()
        try:
            response = engine.chat(item["question"])
            error = None
            # Dialoge: weitere Zuege in derselben Unterhaltung (Folgeangebote); die Antworten werden angehaengt
            followups = item.get("followups") or []
            if followups:
                parts = ["Zug 1: " + str(response)]
                for number, follow in enumerate(followups, start=2):
                    reply = engine.chat(follow)
                    parts.append(f"Zug {number} (Eingabe: {follow!r}): " + str(reply))
                    response = reply

                class _Joined:
                    source_nodes = response.source_nodes
                    text = "\n\n".join(parts)

                    def __str__(self):
                        return self.text

                response = _Joined()
        except Exception as exc:  # zum Beispiel Kontext zu lang: Frage als Fehler festhalten, Lauf geht weiter
            error = f"{type(exc).__name__}: {str(exc)[:300]}"

            class _Failed:
                source_nodes: list = []
                text = "FEHLER: " + error

                def __str__(self):
                    return self.text

            response = _Failed()
        seconds = round(time.time() - start, 1)
        sources = [
            {
                "score": round(node.score or 0, 3),
                "type": node.node.metadata.get("type"),
                "production": node.node.metadata.get("production_name"),
                "date": node.node.metadata.get("date"),
                "text": node.node.get_content()[:300],
                "text_full": node.node.get_content(),
            }
            for node in response.source_nodes
        ]
        filter_used = getattr(getattr(engine, "_retriever", None), "last_filter", None)
        results.append(
            {**item, "answer": str(response), "seconds": seconds, "filter": filter_used, "sources": sources, "error": error}
        )
        print(f"[{item['id']:>2}] {seconds:>5} s  {item['question']}\n     -> {str(response)[:200]!r}")
    RESULTS_PATH.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    tag = "filter" if USE_DATE_FILTER else "basis"
    if FILTER_LENIENT_PARSE:
        tag += "_lenient"
    if FILTER_VARIANT in ("c", "c2", "c3"):
        tag += "_" + FILTER_VARIANT.upper()
    run_tag = os.getenv("THEATERBOT_RUN_TAG", "")
    out = RESULTS_PATH / f"run_{stamp}_{llm_name}_{tag}_{questions_file.stem}{('_' + run_tag) if run_tag else ''}.json"
    meta = {
        "llm": llm_name,
        "embedding": EMBEDDING_MODEL_NAME,
        "top_k": SIMILARITY_TOP_K,
        "date_filter": USE_DATE_FILTER,
        "lenient_filter": FILTER_LENIENT_PARSE,
        "variant": FILTER_VARIANT,
        "questions": questions_file.name,
    }
    out.write_text(json.dumps({"meta": meta, "results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("Gespeichert:", out)


if __name__ == "__main__":
    main()
