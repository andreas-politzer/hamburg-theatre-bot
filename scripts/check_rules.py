"""Prueft die Regeln aus src/rules.py ohne Sprachmodell (dauert Sekunden).

    python -m scripts.check_rules tests/theaterbot_questions_3.json
Zeigt je Frage den abgeleiteten Filter und wie viele Termine er auswaehlt.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

from src.config import DATA_PATH, REFERENCE_DATE
from src.rules import RuleFilter


def load_events():
    events = []
    for file in sorted(DATA_PATH.glob("*/termine.jsonl")):
        for line in open(file, encoding="utf-8"):
            row = json.loads(line)
            events.append({"text": row["text"], **row["metadata"]})
    return events


def main():
    events = load_events()
    houses = sorted({e["house"] for e in events})
    names = sorted({e["production_name"] for e in events})
    today = datetime.strptime(REFERENCE_DATE, "%Y-%m-%d").date()
    dates = sorted(e["date"] for e in events)
    rf = RuleFilter(houses, names, [e["text"] for e in events], today, dates[0], dates[-1])
    for file in sys.argv[1:]:
        for q in json.loads(Path(file).read_text(encoding="utf-8")):
            r = rf.parse(q["question"])
            n = sum(
                1 for e in events
                if (not r["date_from"] or e["date"] >= r["date_from"])
                and (not r["date_to"] or e["date"] <= r["date_to"])
                and (not r["houses"] or e["house"] in r["houses"])
                and (not r["production"] or e["production_name"] == r["production"])
                and (not r["venue"] or ("Spielort: " + r["venue"]).lower() in e["text"].lower())
                and (not r["status"] or e["status"] == r["status"])
                and (not r.get("time_from") or (e.get("time") and e["time"] >= r["time_from"]))
                and (not r.get("time_to") or (e.get("time") and e["time"] <= r["time_to"]))
                and (not r["kind"] or e["kind"] == r["kind"])
                and (not r["on_tour"] or e["is_on_tour"])
            )
            short = {k: v for k, v in r.items() if v not in (None, [], False)}
            print(f"[{q['id']}] {q['question']}\n     {short}  -> {n} Termine")


if __name__ == "__main__":
    main()
