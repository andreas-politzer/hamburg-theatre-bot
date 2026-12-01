import html
import json
from datetime import datetime

from scripts.parsers.common import RAW, event_record, production_record, strip_html

HOUSE = "Lichthof Theater (Hamburg)"


def parse(snapshot):
    data = json.loads((RAW / "lichthof" / "events_01.json").read_text(encoding="utf-8"))
    productions, events = [], []
    for item in data["events"]:
        title = html.unescape(item["title"]).strip()
        venue = (item.get("venue") or {}).get("venue") if isinstance(item.get("venue"), dict) else None
        categories = ", ".join(c["name"] for c in item.get("categories") or [])
        start = datetime.strptime(item["start_date"], "%Y-%m-%d %H:%M:%S")
        end = item.get("end_date")
        note = f"Ende {end[11:16]} Uhr" if end else None
        pid = item["slug"]
        productions.append(production_record(
            HOUSE, pid, title, snapshot,
            facts=[("Reihe/Kategorie", categories), ("Spielort", venue), ("Eintritt", strip_html(item.get("cost")))],
            description=strip_html(item.get("description")), url=item["url"]))
        events.append(event_record(
            HOUSE, item["id"], pid, title, start, snapshot, venue=venue, url=item["url"],
            note=note, price_text=strip_html(item.get("cost")) or None))
    print(f"Lichthof: {len(productions)} Produktionen, {len(events)} Termine")
    return productions, events
