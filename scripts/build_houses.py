"""Baut aus den Rohdaten die Dokumente aller (fertigen) Häuser.

Aufruf (aus dem Projektordner):
    uv run python -m scripts.build_houses [haus ...]

Schreibt data/<haus>/produktionen.jsonl und data/<haus>/termine.jsonl.
"""
import importlib
import json
import sys

from scripts.parsers.common import ROOT, snapshot_label

HOUSES = ["ohnsorg", "lichthof", "altonaer", "monsun", "staatsoper", "kampnagel", "komoedie", "kammerspiele", "ernstdeutsch", "schauspielhaus", "allee"]


def main():
    snapshot = snapshot_label()
    wanted = sys.argv[1:] or HOUSES
    for house in wanted:
        module = importlib.import_module(f"scripts.parsers.{house}")
        productions, events = module.parse(snapshot)
        out = ROOT / "data" / house
        out.mkdir(parents=True, exist_ok=True)
        for name, rows in (("produktionen", productions), ("termine", events)):
            with open(out / f"{name}.jsonl", "w", encoding="utf-8") as handle:
                for row in rows:
                    handle.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
