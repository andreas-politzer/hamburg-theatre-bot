import html
import re
from datetime import datetime

from scripts.parsers.common import RAW, event_record, production_record, strip_html

HOUSE = "monsun.theater (Hamburg)"
MONTHS = {m: i for i, m in enumerate(
    ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September",
     "Oktober", "November", "Dezember"], 1)}
DATE = re.compile(r"(\d{1,2})\.\s+(" + "|".join(MONTHS) + r")\s+(\d{4})")


def parse(snapshot):
    page = (RAW / "monsun" / "spielplan.html").read_text(encoding="utf-8", errors="replace")
    page = re.sub(r"<!--.*?-->", "", page, flags=re.S)
    parts = page.split("items-baseline grid-cols-12")[1:]
    events, productions = [], {}
    for part in parts:
        text = strip_html(part)
        d = DATE.search(text)
        t = re.search(r"(\d{1,2}:\d{2})\s*Uhr", text)
        link = re.search(r'<a href="(/veranstaltungen/(?!kategorien)[^"]+)">(.*?)</a>', part, re.S)
        if not (d and t and link):
            continue
        start = datetime(int(d[3]), MONTHS[d[2]], int(d[1]), *map(int, t[1].split(":")))
        title = strip_html(link[2])
        subtitle = None
        links = re.findall(r'<a href="' + re.escape(link[1]) + r'">(.*?)</a>', part, re.S)
        if len(links) > 1:
            subtitle = strip_html(links[1])
        pid = link[1].rstrip("/").split("/")[-1]
        ticket = re.search(r'href="(https://[^"]*reservix[^"]*)"', part)
        label_lines = [l.strip() for l in text.split("\n") if l.strip()]
        category = label_lines[0] if label_lines and label_lines[0] in ("Kinder", "Jugend", "Erwachsene") else None
        age = next((l for l in label_lines if re.fullmatch(r"\d+\+", l)), None)
        premiere = any(l == "Premiere" for l in label_lines)
        if "Ausverkauft" in text:
            status = "ausverkauft"
        elif re.search(r"Wenige", text):
            status = "nur noch Restkarten"
        else:
            status = "Karten verfügbar" if ticket else "keine Angabe"
        note = ", ".join(x for x in (category and f"Sparte {category}", age and f"ab {age[:-1]} Jahren") if x) or None
        events.append(event_record(
            HOUSE, f"{pid}-{start:%Y%m%d%H%M}", pid, title, start, snapshot, venue="monsun.theater",
            kind="Premiere" if premiere else "Vorstellung", status=status,
            url="https://monsun.theater" + link[1], note=note))
        productions.setdefault(pid, production_record(
            HOUSE, pid, title, snapshot,
            facts=[("Untertitel", subtitle), ("Sparte", category), ("Altersempfehlung", age)],
            url="https://monsun.theater" + link[1]))
    print(f"monsun.theater: {len(productions)} Produktionen, {len(events)} Termine")
    return list(productions.values()), events
