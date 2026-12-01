"""Testet die Ausgabe von src/render.py an echten Terminen (ohne Modell)."""
import json
from src.config import DATA_PATH
from src.render import intro_ok, render_events


class Node:
    def __init__(self, text, metadata):
        self.text, self.metadata = text, metadata


events = [Node(json.loads(l)["text"], json.loads(l)["metadata"]) for f in sorted(DATA_PATH.glob("thalia/termine.jsonl")) for l in open(f, encoding="utf-8")]
tim = [e for e in events if e.metadata["production_name"] == "Timm Thaler"]
print(render_events(tim[:1], len(tim), False)); print()
print(render_events([e for e in events if e.metadata["date"] == "2026-12-12"], 3, True)); print()
print(intro_ok("Moin, hier sind die 3 Termine für dich!", 3), intro_ok("Am 12.12. läuft Der Krug", 3), intro_ok("Hier ist der Termin.", 1))

# Steckbrief
from src.render import asked_attributes, render_production
prods = [Node(json.loads(l)["text"], json.loads(l)["metadata"]) for l in open(DATA_PATH / "thalia" / "produktionen.jsonl", encoding="utf-8")]
for name, q in (("Die kleine Meerjungfrau", "Wer spielt in Die kleine Meerjungfrau mit?"), ("Timm Thaler", "Ab welchem Alter ist Timm Thaler empfohlen?"), ("Timm Thaler", "Wie lange dauert Timm Thaler und wer führt Regie?"), ("Asche", "Wer führt bei Asche Regie und wie lange dauert der Abend?")):
    docs = [p for p in prods if p.metadata["production_name"] == name][:2]
    print("\n", q, asked_attributes(q)); print(render_production(docs, asked_attributes(q)))
for t in ("Hier ist die Übersicht für dich.", "Heute gibt's drei spannende Vorstellungen!", "An Silvester wird viel getanzt.", "Heute kostet eine Karte nur 1 Euro."):
    print(intro_ok(t, 3), t)

from src.render import render_empty, render_not_covered, render_past
print("\n", render_not_covered("Burgtheater", ["Thalia Theater (Hamburg)", "Kampnagel (Hamburg)"]))
print("\n", render_past("2026-11-29", "2026-11-30"))
print("\n", render_empty({"houses": ["Altonaer Theater (Hamburg)"], "date_explicit": True, "date_from": "2026-12-24", "date_to": "2026-12-24"}, None, tim[:1], [], 12))
