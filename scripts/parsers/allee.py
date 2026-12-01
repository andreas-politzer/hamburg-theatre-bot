import html
import json
import re
from datetime import datetime

from scripts.parsers.common import RAW, event_record, production_record, strip_html

HOUSE = "Allee Theater / Hamburger Kammeroper (Hamburg)"
MONTHS = {"Jan": 1, "Feb": 2, "Mär": 3, "Apr": 4, "Mai": 5, "Jun": 6, "Jul": 7, "Aug": 8, "Sep": 9, "Okt": 10, "Nov": 11, "Dez": 12}
HEADING = re.compile(r'<h2 class="elementor-heading-title[^"]*"><a href="(https://alleetheater\.de/events/[^"]+)">(.*?)</a></h2>', re.S)
DATE = re.compile(r'<a target="_blank" href="([^"]+)"[^>]*>(?:Mo|Di|Mi|Do|Fr|Sa|So) (\d{1,2})\.(\w{3}) - (\d{1,2}):(\d{2})h</a>')


def parse(snapshot):
    today = datetime.strptime(snapshot, "%d.%m.%Y").date()
    api = {}
    for item in json.loads((RAW / "allee" / "events_01.json").read_text(encoding="utf-8")):
        api[item["slug"]] = strip_html(item["content"]["rendered"])
    events, productions, seen = [], {}, set()
    for name, area in (("spielplan_kammeroper.html", "Kammeroper"), ("spielplan_kinder.html", "Theater für Kinder")):
        page = (RAW / "allee" / name).read_text(encoding="utf-8", errors="replace")
        heads = list(HEADING.finditer(page))
        for n, head in enumerate(heads):
            end = heads[n + 1].start() if n + 1 < len(heads) else len(page)
            segment = page[head.end():end]
            url, title = head[1], strip_html(head[2])
            pid = url.rstrip("/").split("/")[-1]
            text = strip_html(segment.split("jet-dropbar")[0])
            lines = [l for l in text.split("\n") if l.strip() and l.strip() not in ("Zum Stück",)]
            guest = any("GASTSPIEL" in l.upper() for l in lines)
            subtitle = "; ".join(l for l in lines if "GASTSPIEL" not in l.upper() and not re.match(r"^\d{1,2}\. \w+ \d{4}", l)
                                  and "und" not in l[:0])[:300]
            productions.setdefault(pid, production_record(
                HOUSE, pid, title, snapshot, facts=[("Bereich", area), ("Untertitel", subtitle),
                                                    ("Hinweis", "Gastspiel im Haus" if guest else None)],
                description=api.get(pid), url=url))
            for m in DATE.finditer(segment):
                month = MONTHS.get(m[3])
                if not month:
                    continue
                year = 2026 if month >= 8 else 2027  # Spielzeit 2026/2027
                begin = datetime(year, month, int(m[2]), int(m[4]), int(m[5]))
                key = (pid, begin)
                if begin.date() < today or key in seen:
                    continue
                seen.add(key)
                events.append(event_record(
                    HOUSE, f"{pid}-{begin:%Y%m%d%H%M}", pid, title, begin, snapshot, venue=f"Allee Theater ({area})",
                    note="Gastspiel im Haus" if guest else None, url=html.unescape(m[1])))
    print(f"Allee Theater: {len(productions)} Produktionen, {len(events)} Termine")
    return list(productions.values()), events
