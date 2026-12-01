import glob
import re
from datetime import datetime

from scripts.parsers.common import RAW, event_record, production_record, strip_html

HOUSE = "Deutsches Schauspielhaus (Hamburg)"
BASE = "https://schauspielhaus.de"


def parse(snapshot):
    today = datetime.strptime(snapshot, "%d.%m.%Y").date()
    events, titles = [], {}
    for f in sorted(glob.glob(str(RAW / "schauspielhaus" / "monat_*.html"))):
        year = int(f.split("monat_")[1][:4])
        page = open(f, encoding="utf-8", errors="replace").read()
        for row in page.split('<li class="views-row">')[1:]:
            date = re.search(r'data-taiko-date="(\d{2})/(\d{2})"', row)
            link = re.search(r'<a class="list-row-item__main-link" href="([^"]+)">\s*(.*?)\s*</a>', row, re.S)
            info = re.search(r'<div class="list-row-item__main-info">(.*?)</div>', row, re.S)
            if not (date and link and info):
                continue
            parts = [p.strip() for p in strip_html(info[1]).replace("\n", " ").split(" / ") if p.strip()]
            if not parts:
                parts = [strip_html(info[1])]
            time_idx = next((i for i, p in enumerate(parts) if re.search(r"\d{1,2}\.\d{2} Uhr", p)), None)
            if time_idx is None:
                continue
            tm = re.search(r"(\d{1,2})\.(\d{2}) Uhr", parts[time_idx])
            begin = datetime(year, int(date[2]), int(date[1]), int(tm[1]), int(tm[2]))
            if begin.date() < today:
                continue
            title = strip_html(link[2])
            occasion = "; ".join(parts[:time_idx])
            venue = parts[time_idx + 1] if len(parts) > time_idx + 1 else None
            text = strip_html(row)
            if "Ausverkauft" in text:
                status = "ausverkauft"
            elif "Restkarten" in text:
                status = "nur noch Restkarten"
            else:
                status = "keine Angabe"
            kind = "Premiere" if "Premiere" in occasion else ("Schulvorstellung" if "Schulvorstellung" in occasion else "Vorstellung")
            pid = link[1].rstrip("/").split("/")[-1]
            titles.setdefault(pid, title)
            events.append(event_record(
                HOUSE, f"{pid}-{begin:%Y%m%d%H%M}", pid, title, begin, snapshot, venue=venue, kind=kind,
                status=status, note=occasion or None, url=BASE + link[1]))
    productions = [production_record(HOUSE, pid, t, snapshot, url=f"{BASE}/stuecke/{pid}") for pid, t in sorted(titles.items())]
    print(f"Schauspielhaus: {len(productions)} Produktionen, {len(events)} Termine")
    return productions, events
