import html
import json
import re
from collections import Counter
from datetime import datetime

from scripts.parsers.common import RAW, event_record, production_record, strip_html

HOUSE = "Kampnagel (Hamburg)"
STATUS = {"soldout": "ausverkauft", "sold_out": "ausverkauft", "soldOut": "ausverkauft",
          "fewtickets": "nur noch Restkarten", "few": "nur noch Restkarten"}


def parse(snapshot):
    page = (RAW / "kampnagel" / "kalender.html").read_text(encoding="utf-8", errors="replace")
    i = page.find("localizedEventStartDate")
    j = page.rfind('data-initial-state="', 0, i)
    start = j + len('data-initial-state="')
    state = json.loads(html.unescape(page[start:page.find('"', start)]))
    events, productions, raw_status = [], {}, Counter()
    today = datetime.strptime(snapshot, "%d.%m.%Y").date()
    for block in state["blocks"]:
        for item in block["items"]:
            begin = datetime.strptime(item["eventStart"]["date"][:16], "%Y-%m-%d %H:%M")
            if begin.date() < today:
                continue
            title = strip_html(item["title"])
            topline = strip_html(item.get("topline") or "")
            subline = strip_html(item.get("subline") or "")
            venue = (item.get("location") or {}).get("title")
            pid = str(item.get("productionId") or item["id"])
            raw_status[item.get("statusValue")] += 1
            status = STATUS.get(str(item.get("statusValue")), "keine Angabe")
            kind = "Führung" if "Führung" in topline else "Vorstellung"
            note = "; ".join(x for x in (topline, subline) if x) or None
            ticket = ((item.get("ticket") or {}).get("href")) or item.get("ticketUrl")
            events.append(event_record(
                HOUSE, item["id"], pid, title, begin, snapshot, venue=venue, kind=kind, status=status,
                url=item.get("href") or ticket, note=note,
                price_text="Eintritt frei" if item.get("statusValue") == "free" else None))
            productions.setdefault(pid, production_record(
                HOUSE, pid, title, snapshot,
                facts=[("Reihe/Festival", topline), ("Untertitel", subline), ("Spielort", venue)],
                url=item.get("href")))
    print(f"Kampnagel: {len(productions)} Produktionen, {len(events)} Termine, statusValue: {dict(raw_status)} "
          f"(Seite enthält nur die ersten Monate)")
    return list(productions.values()), events
