import glob
import html
import json
import re
from datetime import datetime

from scripts.parsers.common import RAW, event_record, production_record, strip_html

HOUSE = "Ohnsorg-Theater (Hamburg)"
DATE_IN_TITLE = re.compile(r"\s*(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})\s*$")
STAGE_NAMES = {"stages-grosses-haus": "Großes Haus"}


def stage_of(item):
    names = []
    for cls in item.get("class_list", []):
        if cls.startswith("stages-"):
            names.append(STAGE_NAMES.get(cls, cls[len("stages-"):].replace("-", " ").title()))
    return ", ".join(names) or None


def parse(snapshot):
    events_raw = json.loads((RAW / "ohnsorg" / "events_01.json").read_text(encoding="utf-8"))
    productions, by_slug = [], {}
    for item in events_raw:
        name = html.unescape(item["title"]["rendered"]).strip()
        stage = stage_of(item)
        by_slug[item["slug"]] = (item["id"], name, stage)
        productions.append(production_record(
            HOUSE, item["id"], name, snapshot,
            facts=[("Spielort im Haus", stage)],
            description=strip_html(item["content"]["rendered"]), url=item["link"]))
    slugs_longest_first = sorted(by_slug, key=len, reverse=True)

    events, skipped_undated, skipped_past = [], 0, 0
    for f in sorted(glob.glob(str(RAW / "ohnsorg" / "dates_*.json"))):
        for item in json.loads(open(f, encoding="utf-8").read()):
            title = html.unescape(item["title"]["rendered"]).strip()
            match = DATE_IN_TITLE.search(title)
            if not match:
                skipped_undated += 1  # Gastspiele in anderen Städten ohne Datum im Eintrag
                continue
            start = datetime.strptime(f"{match[1]} {match[2]}", "%Y-%m-%d %H:%M")
            if start.date() < datetime.strptime(snapshot, "%d.%m.%Y").date():
                skipped_past += 1
                continue
            label = DATE_IN_TITLE.sub("", title).strip()
            prefix = next((s for s in slugs_longest_first if item["slug"].startswith(s)), None)
            if prefix:
                pid, pname, stage = by_slug[prefix]
                note = label if label != pname else None
            else:
                pid, pname, stage, note = item["slug"].rsplit("-20", 1)[0], label, None, None
            events.append(event_record(
                HOUSE, item["id"], pid, pname, start, snapshot, venue=stage, url=item["link"], note=note))
    print(f"Ohnsorg: {len(productions)} Stücke, {len(events)} Termine "
          f"(übersprungen: {skipped_undated} ohne Datum, {skipped_past} vergangen)")
    return productions, events
