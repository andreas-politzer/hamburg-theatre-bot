"""Wandelt die Thalia-Rohdaten in Dokumente für das RAG um (nur lokal, ohne Netz).

Aufruf (aus dem Projektordner):
    uv run python scripts/build_thalia_documents.py

Ergebnis:
    data/thalia/produktionen.jsonl  (eine Zeile pro Produktion)
    data/thalia/termine.jsonl       (eine Zeile pro Termin)
Jede Zeile: {"text": ..., "metadata": {...}}. Das Stand-Datum steht in Text und Metadaten.
"""
import glob
import html
import json
import re
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "data"
RAW = ROOT / "raw" / "thalia"
OUT = ROOT / "thalia"
HOUSE = "Thalia Theater (Hamburg)"
WEEKDAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
STATUS = {"soldout": "ausverkauft", "rest": "nur noch Restkarten"}


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def handle_starttag(self, tag, attrs):
        if tag in ("p", "br", "li", "h1", "h2", "h3"):
            self.parts.append("\n")


def strip_html(value):
    if not value:
        return ""
    parser = _Text()
    parser.feed(value)
    text = html.unescape("".join(parser.parts)).replace("\xa0", " ")
    text = re.sub(r"[ \t\r]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n", text).strip()


def money(value):
    return f"{float(value):.2f}".replace(".", ",") + " €"


def build_production(p, snapshot):
    lines = [f"Produktion: {p['name']} ({HOUSE})"]
    if p.get("subtitle"):
        lines.append(f"Untertitel: {p['subtitle']}")
    if p.get("composer"):
        lines.append(f"Von: {strip_html(p['composer'])}")
    if p.get("director"):
        lines.append(f"Regie: {p['director']}")
    if p.get("stage_name"):
        lines.append(f"Spielort im Haus: {p['stage_name']}")
    if p.get("duration"):
        lines.append(f"Dauer: {p['duration']} (Stunden:Minuten)")
    if p.get("age_recommendation"):
        lines.append(f"Altersempfehlung: {p['age_recommendation']}")
    if p.get("co_production"):
        lines.append(f"Koproduktion: {strip_html(p['co_production'])}")
    if p.get("premiere_info_headline") and p.get("premiere_info_text"):
        lines.append(f"{p['premiere_info_headline']}: {strip_html(p['premiere_info_text'])}")
    if p.get("free_text_headline") and p.get("free_text_text"):
        lines.append(f"{p['free_text_headline']}: {strip_html(p['free_text_text'])}")
    if p.get("trigger_warning"):
        lines.append(f"Hinweis zu Inhalten: {strip_html(p['trigger_warning'])}")
    cast_names = []
    for role in p.get("roles") or []:
        names = []
        for cast in role.get("casts") or []:
            person = cast.get("person") or {}
            name = " ".join(x for x in (person.get("first_name"), person.get("last_name")) if x)
            name = name or cast.get("ensemble_name") or person.get("name")
            if name:
                names.append(name)
        if names and role.get("name"):
            lines.append(f"{role['name']}: {', '.join(names)}")
        elif names:
            cast_names.extend(names)
    if cast_names:
        lines.append("Mit (Darstellende): " + ", ".join(dict.fromkeys(cast_names)))
    if p.get("custom_cast"):
        lines.append(f"Weitere Mitwirkende: {strip_html(p['custom_cast'])}")
    description = strip_html(p.get("description_long"))
    if description:
        lines.append("Beschreibung:\n" + description)
    lines.append(f"Datenstand: {snapshot}")
    metadata = {
        "type": "produktion",
        "house": HOUSE,
        "production_id": str(p["id"]),
        "production_name": p["name"],
        "snapshot_date": snapshot,
    }
    return {"text": "\n".join(lines), "metadata": metadata}


def build_event(e, snapshot):
    start = datetime.fromisoformat(e["date_start"])
    weekday = WEEKDAYS[start.weekday()]
    lines = [
        f"Termin im {HOUSE}: {e['production_name']}",
        f"Datum: {weekday}, {start:%d.%m.%Y}, Beginn {start:%H:%M} Uhr",
    ]
    if e.get("unspecific_time"):
        lines.append("Hinweis: Die Uhrzeit ist nicht genau festgelegt.")
    kind = (e.get("activity") or {}).get("name")
    if kind:
        lines.append(f"Art: {kind}")
    place = e.get("stage_name")
    if place:
        lines.append(f"Spielort: {place}")
    if e.get("is_on_tour"):
        lines.append("Gastspiel: findet nicht im Haus statt")
    lines.append(f"Kartenstatus: {STATUS.get(e.get('status'), 'keine Angabe')}")
    if e.get("min_price"):
        lines.append(f"Preis ab: {money(e['min_price'])}")
    groups = [f"{pr.get('seat_group') or '-'}: {money(pr['price'])}" for pr in e.get("prices") or [] if pr.get("price")]
    if groups:
        lines.append("Preise nach Platzgruppe: " + ", ".join(groups))
    if e.get("ticket_url_external"):
        lines.append(f"Tickets: {e['ticket_url_external']}")
    lines.append(f"Datenstand: {snapshot}")
    metadata = {
        "type": "termin",
        "house": HOUSE,
        "event_id": str(e["id"]),
        "production_id": str(e["production_id"]),
        "production_name": e["production_name"],
        "date": f"{start:%Y-%m-%d}",
        "time": f"{start:%H:%M}",
        "weekday": weekday,
        "venue": place,
        "kind": kind,
        "status": STATUS.get(e.get("status"), "keine Angabe"),
        "is_on_tour": bool(e.get("is_on_tour")),
        "snapshot_date": snapshot,
    }
    return {"text": "\n".join(lines), "metadata": metadata}


def main():
    snapshot_raw = json.loads((RAW / "_snapshot.json").read_text(encoding="utf-8"))["snapshot_date"]
    snapshot = datetime.fromisoformat(snapshot_raw).strftime("%d.%m.%Y")
    OUT.mkdir(parents=True, exist_ok=True)
    productions = [
        build_production(json.loads(Path(f).read_text(encoding="utf-8")), snapshot)
        for f in sorted(glob.glob(str(RAW / "productions" / "*.json")), key=lambda x: int(Path(x).stem))
    ]
    events = []
    for f in sorted(glob.glob(str(RAW / "events_page_*.json"))):
        for e in json.loads(Path(f).read_text(encoding="utf-8"))["results"]:
            events.append(build_event(e, snapshot))
    for name, rows in (("produktionen", productions), ("termine", events)):
        with open(OUT / f"{name}.jsonl", "w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"{len(productions)} Produktionen, {len(events)} Termine, Datenstand {snapshot}")


if __name__ == "__main__":
    main()
