"""Zeigt den hoechsten Aehnlichkeitswert je Testfrage (nur Embedding, kein Sprachmodell).

    python -m scripts.calibrate_threshold tests/theaterbot_questions*.json
Zweck: Schwellwert fuer THEATERBOT_REFUSE_BELOW waehlen (Fragen ohne Theaterbezug liegen niedriger).
"""
import json
import sys
from pathlib import Path

from src.config import SIMILARITY_TOP_K
from src.engine import get_vector_store


def main():
    index = get_vector_store()
    retriever = index.as_retriever(similarity_top_k=SIMILARITY_TOP_K)
    rows = []
    for file in sys.argv[1:]:
        for q in json.loads(Path(file).read_text(encoding="utf-8")):
            nodes = retriever.retrieve(q["question"])
            rows.append((max((n.score or 0 for n in nodes), default=0), q["id"], q["question"]))
    for score, qid, text in sorted(rows):
        print(f"{score:.3f}  [{qid}] {text}")


if __name__ == "__main__":
    main()
