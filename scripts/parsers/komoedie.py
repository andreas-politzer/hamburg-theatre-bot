import glob
import html
import json
import re
from datetime import datetime

from scripts.parsers.common import RAW, event_record, production_record, strip_html

HOUSE = "Komödie Winterhuder Fährhaus (Hamburg)"
BASE = "https://komoedie-hamburg.de"
AVAILABILITY = {"SoldOut": "ausverkauft", "LimitedAvailability": "nur noch Restkarten", "InStock": "keine Angabe"}  # InStock sagt wenig, daher kein Kartenstatus


def parse(snapshot):
    today = datetime.strptime(snapshot, "%d.%m.%Y").date()
    events, productions, seen = [], [], set()
    for f in sorted(glob.glob(str(RAW / "komoedie" / "stueck_*.html"))):
        page = open(f, encoding="utf-8", errors="replace").read()
        pid = f.split("stueck_")[1][:-5]
        url = BASE + "/" + pid.replace("_", "/", 1)
        meta = re.search(r'<meta name="description" content="([^"]*)"', page)
        heading = re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S)
        graph_events = []
        for block in re.findall(r'application/ld\+json[^>]*>(.*?)</script>', page, flags=re.S):
            data = json.loads(block)
            graph_events += [x for x in data.get("@graph", []) if x.get("@type") == "TheaterEvent"] if isinstance(data, dict) else []
        title = strip_html(heading[1]) if heading else (graph_events[0]["name"] if graph_events else pid)
        description = strip_html(meta[1]) if meta else ""
        if graph_events and graph_events[0].get("workPerformed", {}).get("description"):
            description = (graph_events[0]["workPerformed"]["description"] + "\n" + description).strip()
        productions.append(production_record(HOUSE, pid, title, snapshot, facts=[("Spielort", "Komödie Winterhuder Fährhaus")],
                                             description=description, url=url))
        for ev in graph_events:
            begin = datetime.fromisoformat(ev["startDate"]).replace(tzinfo=None)
            key = (pid, begin)
            if begin.date() < today or key in seen:
                continue
            seen.add(key)
            offer = ev.get("offers") or {}
            availability = AVAILABILITY.get(str(offer.get("availability", "")).rsplit("/", 1)[-1], "keine Angabe")
            events.append(event_record(
                HOUSE, f"{pid}-{begin:%Y%m%d%H%M}", pid, strip_html(ev.get("name") or title), begin, snapshot,
                venue="Komödie Winterhuder Fährhaus", status=availability, url=offer.get("url") or url))
    print(f"Komödie: {len(productions)} Stückseiten, {len(events)} Termine")
    return productions, events
