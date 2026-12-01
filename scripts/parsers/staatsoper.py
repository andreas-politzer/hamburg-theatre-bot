import html
import re
from collections import Counter
from datetime import datetime

from scripts.parsers.common import RAW, event_record, production_record, strip_html

HOUSE = "Staatsoper Hamburg"
BASE = "https://www.die-hamburgische-staatsoper.de"
ENTRY = re.compile(r'<li class="event-entry">(.*?)(?=<li class="event-entry">|</ul>)', re.S)


def field(pattern, block, flags=re.S):
    m = re.search(pattern, block, flags)
    return strip_html(m[1]) if m else None


def parse(snapshot):
    page = (RAW / "staatsoper" / "kalender.html").read_text(encoding="utf-8", errors="replace")
    events, productions, statuses = [], {}, Counter()
    for m in ENTRY.finditer(page):
        block = m[1]
        date_text = field(r'<span class="event__date">(.*?)</span>', block)
        time_text = field(r'<span class="event__datetime">(\d{1,2}:\d{2})</span>', block)
        title = field(r'<div class="event__title">.*?<a[^>]*>(.*?)</a>', block)
        if not (date_text and time_text and title):
            continue
        d = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{2})", date_text)
        start = datetime(2000 + int(d[3]), int(d[2]), int(d[1]), *map(int, time_text.split(":")))
        href = re.search(r'class="event__main[^"]*"\s+data-href="([^"]+)"', block)
        detail = BASE + href[1] if href else None
        pid = href[1].rstrip("/").split("/")[-1] if href else re.sub(r"\W+", "-", title.lower())
        eid = re.search(r"/(\d+)\.ics", block)
        subtitle = field(r'<div class="event__subtitle">(.*?)</div>', block)
        venue = field(r'<div class="event__location">(.*?)</div>', block)
        category = field(r'<div class="event__category">(.*?)</div>', block)
        hint = field(r'<div class="ticket-hint">(.*?)</div>', block)
        raw_status = re.search(r'data-ticket-status="([^"]*)"', block)
        statuses[raw_status[1] if raw_status else None] += 1
        text = strip_html(block)
        if "Ausverkauft" in text:
            status = "ausverkauft"
        elif re.search(r"Restkarten|Wenige Karten", text) and "ggf. Restkarten" not in text:
            status = "nur noch Restkarten"
        else:
            status = "keine Angabe"
        prices = re.findall(r"\d+(?:[.,]\d+)?\s?€", text)
        kind = "Führung" if "Führung" in title else "Vorstellung"
        notes = "; ".join(x for x in (category and f"Sparte {category}", subtitle, hint) if x)
        events.append(event_record(
            HOUSE, eid[1] if eid else f"{pid}-{start:%Y%m%d%H%M}", pid, title, start, snapshot,
            venue=venue, kind=kind, status=status,
            price_text=" ".join(dict.fromkeys(prices)) or None, url=detail, note=notes or None))
        productions.setdefault(pid, production_record(
            HOUSE, pid, title, snapshot,
            facts=[("Untertitel", subtitle), ("Sparte", category), ("Spielort", venue)], url=detail))
    print(f"Staatsoper: {len(productions)} Produktionen, {len(events)} Termine, data-ticket-status: {dict(statuses)}")
    return list(productions.values()), events
