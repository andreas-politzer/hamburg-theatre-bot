import glob
import html
import re
from datetime import datetime

from scripts.parsers.common import RAW, event_record, production_record

HOUSE = "Ernst Deutsch Theater (Hamburg)"
ENTRY = re.compile(r"(\d{2})/(\d{2})\s*\n\s*(Montag|Dienstag|Mittwoch|Donnerstag|Freitag|Samstag|Sonntag)\s*\n(.*?)(?=\n\s*\d{2}/\d{2}\s*\n\s*(?:Montag|Dienstag|Mittwoch|Donnerstag|Freitag|Samstag|Sonntag)\s*\n|\Z)", re.S)


def page_text(page):
    page = re.sub(r"<(script|style|svg|noscript).*?</\1>", "", page, flags=re.S | re.I)
    page = re.sub(r"<(br|/p|/div|/li|/tr|/h\d|/a|/span|/td)[^>]*>", "\n", page, flags=re.I)
    text = html.unescape(re.sub(r"<[^>]+>", " ", page)).replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n", text)


def parse(snapshot):
    today = datetime.strptime(snapshot, "%d.%m.%Y").date()
    events, titles = [], {}
    for f in sorted(glob.glob(str(RAW / "ernstdeutsch" / "monat_*.html"))):
        year = int(f.split("monat_")[1][:4])
        text = page_text(open(f, encoding="utf-8", errors="replace").read())
        for m in ENTRY.finditer(text):
            lines = [l.strip() for l in m[4].split("\n") if l.strip()]
            time_idx = next((i for i, l in enumerate(lines) if re.fullmatch(r"\d{1,2}\.\d{2} Uhr", l)), None)
            if time_idx is None or time_idx < 2:
                continue
            tt = re.match(r"(\d{1,2})\.(\d{2})", lines[time_idx])
            begin = datetime(year, int(m[2]), int(m[1]), int(tt[1]), int(tt[2]))
            if begin.date() < today:
                continue
            title, venue = lines[0], lines[time_idx - 1]
            extra = "; ".join(lines[1:time_idx - 1])
            tail = " ".join(lines[time_idx + 1:]).lower()
            status = "ausverkauft" if "ausverkauft" in tail else ("Karten verfügbar" if "buchen" in tail else "keine Angabe")
            pid = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
            titles.setdefault(pid, (title, extra))
            events.append(event_record(
                HOUSE, f"{pid}-{begin:%Y%m%d%H%M}", pid, title, begin, snapshot, venue=venue,
                status=status, note=extra or None, url="https://www.ernst-deutsch-theater.de/spielplan"))
    productions = [production_record(HOUSE, pid, t, snapshot, facts=[("Zusatz", e)]) for pid, (t, e) in sorted(titles.items())]
    print(f"Ernst Deutsch Theater: {len(productions)} Produktionen, {len(events)} Termine")
    return productions, events
