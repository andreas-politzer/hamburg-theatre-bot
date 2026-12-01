import html
import re
from datetime import datetime

from scripts.parsers.common import RAW, event_record, production_record, strip_html

HOUSE = "Altonaer Theater (Hamburg)"
ITEM = re.compile(
    r'<li class="ticket\s*">\s*<a[^>]*href="(?P<url>[^"]+)"[^>]*>\s*<h4 class="title">(?P<title>.*?)</h4>\s*'
    r'<div class="date">\s*<p>(?P<date>[^<]+)</p>\s*<p>(?P<time>[^<]+)</p>',
    re.S,
)


def parse(snapshot):
    page = (RAW / "altonaer" / "spielplan.html").read_text(encoding="utf-8", errors="replace")
    events, titles = [], {}
    for m in ITEM.finditer(page):
        title = strip_html(m["title"])
        date_text = m["date"].split(",")[-1].strip()
        time_text = re.search(r"\d{1,2}:\d{2}", m["time"])
        start = datetime.strptime(f"{date_text} {time_text[0]}", "%d.%m.%y %H:%M")
        pid = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
        titles[pid] = title
        event_id = m["url"].rstrip("/").split("/")[-1]
        events.append(event_record(
            HOUSE, f"{pid}-{event_id}", pid, title, start, snapshot, venue="Altonaer Theater",
            url=html.unescape(m["url"])))
    productions = [
        production_record(HOUSE, pid, name, snapshot, facts=[("Spielort", "Altonaer Theater")])
        for pid, name in sorted(titles.items())
    ]
    print(f"Altonaer Theater: {len(productions)} Produktionen, {len(events)} Termine")
    return productions, events
