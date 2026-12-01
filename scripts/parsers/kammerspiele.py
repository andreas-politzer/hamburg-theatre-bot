import glob
import html
import re
from datetime import datetime

from scripts.parsers.common import RAW, event_record, production_record, strip_html

HOUSE = "Hamburger Kammerspiele (Hamburg)"
DATE_LINE = re.compile(r"^(?:mo|di|mi|do|fr|sa|so)\s*\n\s*(\d{2}\.\d{2}\.\d{4})\s*\n\s*(\d{2}:\d{2})\s*\n([^\n]*)\n([^\n]*)", re.I | re.M)


def page_text(page):
    page = re.sub(r"<(script|style|svg|noscript).*?</\1>", "", page, flags=re.S | re.I)
    page = re.sub(r"<(br|/p|/div|/li|/tr|/h\d|/a|/span|/td)[^>]*>", "\n", page, flags=re.I)
    text = html.unescape(re.sub(r"<[^>]+>", " ", page)).replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = "\n".join(line.strip() for line in text.split("\n"))
    return re.sub(r"\n\s*\n+", "\n", text)


def parse(snapshot):
    today = datetime.strptime(snapshot, "%d.%m.%Y").date()
    events, productions = [], []
    for f in sorted(glob.glob(str(RAW / "kammerspiele" / "stueck_*.html"))):
        page = open(f, encoding="utf-8", errors="replace").read()
        pid = f.split("stueck_")[1][:-5]
        url = f"https://hamburger-kammerspiele.de/programm/{pid}/"
        title_tag = re.search(r"<title>(.*?)</title>", page, re.S)
        title = re.sub(r"\s*-\s*Hamburger Kammerspiele\s*-\s*Theater\s*$", "", strip_html(title_tag[1]).split("|")[0].strip()) if title_tag else pid
        text = page_text(page)
        start = text.find("online – jederzeit")
        end = text.find("\nTermine")
        description = text[start + len("online – jederzeit"):end].strip() if start >= 0 and end > start else ""
        price_block = text[text.find("\nPreise"):text.find("Weiterempfehlen")] if "\nPreise" in text else ""
        prices = " ".join(re.findall(r"PG\d.*?\n.*?\n.*?\n(\d+ € / \d+ €)", price_block, flags=re.S)[:0]) or None
        productions.append(production_record(HOUSE, pid, title, snapshot,
                                             facts=[("Spielort", "Hamburger Kammerspiele")],
                                             description=description, url=url))
        block = text[end:text.find("\nPreise")] if end > 0 else ""
        for m in DATE_LINE.finditer(block + "\n"):
            begin = datetime.strptime(f"{m[1]} {m[2]}", "%d.%m.%Y %H:%M")
            if begin.date() < today:
                continue
            # Die Seite enthält pro Termin beide Hinweise (ausverkauft / in Kürze buchbar), welcher
            # gilt, entscheidet nur das Stylesheet. Deshalb kein Kartenstatus.
            status = "keine Angabe"
            events.append(event_record(
                HOUSE, f"{pid}-{begin:%Y%m%d%H%M}", pid, title, begin, snapshot,
                venue="Hamburger Kammerspiele", status=status, url=url))
    print(f"Kammerspiele: {len(productions)} Stücke, {len(events)} Termine")
    return productions, events
