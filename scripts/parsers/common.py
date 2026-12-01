"""Gemeinsame Bausteine für alle Haus-Parser (gleiches Schema wie bei Thalia)."""
import html
import re
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
RAW = ROOT / "data" / "raw"
WEEKDAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def handle_starttag(self, tag, attrs):
        if tag in ("p", "br", "li", "h1", "h2", "h3", "h4", "div", "tr"):
            self.parts.append("\n")


def strip_html(value):
    if not value:
        return ""
    value = re.sub(r"<(script|style).*?</\1>", "", value, flags=re.S | re.I)
    parser = _Text()
    parser.feed(value)
    text = html.unescape("".join(parser.parts)).replace("\xa0", " ")
    text = re.sub(r"[ \t\r]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n", text).strip()


def money(value):
    return f"{float(value):.2f}".replace(".", ",") + " €"


def event_record(house, event_id, production_id, production_name, start, snapshot, venue=None,
                 kind="Vorstellung", status="keine Angabe", price_from=None, price_text=None,
                 url=None, is_on_tour=False, note=None, time_known=True):
    """start: datetime. Gibt {"text", "metadata"} im Thalia-Schema zurück."""
    weekday = WEEKDAYS[start.weekday()]
    when = f"Beginn {start:%H:%M} Uhr" if time_known else "Uhrzeit nicht angegeben"
    lines = [f"Termin im {house}: {production_name}", f"Datum: {weekday}, {start:%d.%m.%Y}, {when}"]
    if note:
        lines.append(f"Hinweis: {note}")
    if kind:
        lines.append(f"Art: {kind}")
    if venue:
        lines.append(f"Spielort: {venue}")
    if is_on_tour:
        lines.append("Gastspiel: findet nicht im Haus statt")
    lines.append(f"Kartenstatus: {status}")
    if price_from:
        lines.append(f"Preis ab: {price_from}")
    if price_text:
        lines.append(f"Preise: {price_text}")
    if url:
        lines.append(f"Quelle: {url}")
    lines.append(f"Datenstand: {snapshot}")
    metadata = {
        "type": "termin", "house": house, "event_id": str(event_id),
        "production_id": str(production_id), "production_name": production_name,
        "date": f"{start:%Y-%m-%d}", "time": f"{start:%H:%M}" if time_known else "00:00",
        "weekday": weekday, "venue": venue, "kind": kind, "status": status,
        "is_on_tour": bool(is_on_tour), "snapshot_date": snapshot,
    }
    return {"text": "\n".join(lines), "metadata": metadata}


def production_record(house, production_id, name, snapshot, facts=None, description=None, url=None):
    """facts: Liste von (Bezeichnung, Wert)."""
    lines = [f"Produktion: {name} ({house})"]
    for label, value in facts or []:
        if value:
            lines.append(f"{label}: {value}")
    if url:
        lines.append(f"Quelle: {url}")
    if description:
        lines.append("Beschreibung:\n" + description)
    lines.append(f"Datenstand: {snapshot}")
    metadata = {"type": "produktion", "house": house, "production_id": str(production_id),
                "production_name": name, "snapshot_date": snapshot}
    return {"text": "\n".join(lines), "metadata": metadata}


def snapshot_label():
    """Abrufdatum der Rohdaten, aus der Probe-Logdatei (Änderungszeit)."""
    log = RAW / "_probe_log.json"
    return datetime.fromtimestamp(log.stat().st_mtime).strftime("%d.%m.%Y")
