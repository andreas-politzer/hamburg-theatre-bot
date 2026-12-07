"""Haus-Steckbriefe: feste Fakten (Adresse, Stadtteil, Bezirk) als Daten statt Modellwissen.

Stand der Recherche: 2026-12-04. Stadtteil steht nur, wenn mindestens zwei Quellen uebereinstimmen.
Sonst bleibt er None und es wird nur der Bezirk genannt (mit Hinweis).
"""
from __future__ import annotations

import re

HOUSE_FACTS = {
    "ernst deutsch": {
        "name": "Ernst Deutsch Theater", "adresse": "Friedrich-Schütter-Platz 1, 22087 Hamburg",
        "stadtteil": "Uhlenhorst", "bezirk": "Hamburg-Nord", "alias": ["Mundsburg"],
        "quellen": ["https://en.wikipedia.org/wiki/Ernst_Deutsch_Theater", "https://rausgegangen.de/en/locations/ernst-deutsch-theater"],
    },
    "altonaer": {
        "name": "Altonaer Theater", "adresse": "Museumstraße 17, 22765 Hamburg",
        "stadtteil": None, "bezirk": "Altona", "alias": [],
        "hinweis": "Das Haus liegt in Altona, an der Grenze zu Ottensen.",
        "quellen": ["https://www.hamburg-magazin.de/artikel/hamburgs-theater-im-westen-viel-neues", "https://onlinestreet.de/strassen/Museumstra%C3%9Fe.Hamburg.158776.html"],
    },
    "schauspielhaus": {
        "name": "Deutsches Schauspielhaus", "adresse": "Kirchenallee 39, 20099 Hamburg",
        "stadtteil": "St. Georg", "bezirk": "Hamburg-Mitte", "alias": ["Hauptbahnhof"],
        "quellen": ["https://marketing.hamburg.de/theatre-in-hamburg.html", "https://www.hamburg.com/visitors/explore/schauspielhaus-1039954"],
    },
    "ohnsorg": {
        "name": "Ohnsorg-Theater", "adresse": "Heidi-Kabel-Platz 1, 20099 Hamburg",
        "stadtteil": "St. Georg", "bezirk": "Hamburg-Mitte", "alias": ["Hauptbahnhof"],
        "quellen": ["https://www.hamburg-tourism.de/sehen-erleben/kultur-musik/spielstaetten/ohnsorg-theater", "https://www.kindaling.de/anbieter/ohnsorg-theater-gmbh"],
    },
    "staatsoper": {
        "name": "Hamburgische Staatsoper", "adresse": "Große Theaterstraße 25, 20354 Hamburg",
        "stadtteil": "Neustadt", "bezirk": "Hamburg-Mitte", "alias": [],
        "quellen": ["https://www.hamburg-magazin.de/artikel/hamburgische-staatsoper", "https://commons.wikimedia.org/wiki/Category:Hamburgische_Staatsoper"],
    },
    "thalia": {
        "name": "Thalia Theater", "adresse": "Alstertor 1, 20095 Hamburg (zweite Spielstätte: Gaußstraße in Altona)",
        "stadtteil": "Altstadt", "bezirk": "Hamburg-Mitte", "alias": [],
        "quellen": ["https://marketing.hamburg.de/theatre-in-hamburg.html", "https://www.hamburg-tourism.de/sehen-erleben/kultur-musik/spielstaetten/thalia-theater/"],
    },
    "monsun": {
        "name": "monsun.theater", "adresse": "Billrothstraße 79, 22767 Hamburg (seit 2025, vorher Gaußstraße in Ottensen)",
        "stadtteil": None, "bezirk": "Altona", "alias": [],
        "hinweis": "Beim Stadtteil sind die Quellen uneins; das Haus ist 2025 umgezogen.",
        "quellen": ["https://www.hamburg.de/kultur/theater/monsun-theater-363974", "https://www.regioactive.de/location/hamburg/monsun-theater-k3hBLW17WN"],
    },
    "lichthof": {
        "name": "Lichthof Theater", "adresse": "Mendelssohnstraße 15B, 22761 Hamburg",
        "stadtteil": "Bahrenfeld", "bezirk": "Altona", "alias": [],
        "quellen": ["https://www.hamburg-tourism.de/sehen-erleben/veranstaltungen/veranstaltungsorte/probebuehne-des-lichthof-theater/", "https://www.hamburg-magazin.de/artikel/hamburgs-theater-im-westen-viel-neues"],
    },
    "allee": {
        "name": "Allee Theater (Hamburger Kammeroper)", "adresse": "Max-Brauer-Allee 76, 22765 Hamburg",
        "stadtteil": "Altona-Altstadt", "bezirk": "Altona", "alias": [],
        "quellen": ["https://freizeitmonster.de/aktivitaeten/orte/hamburger-kammeroper-470456", "https://www.hamburg-magazin.de/artikel/hamburgs-theater-im-westen-viel-neues"],
    },
    "kammerspiele": {
        "name": "Hamburger Kammerspiele", "adresse": "Hartungstraße 9-11, 20146 Hamburg",
        "stadtteil": "Rotherbaum", "bezirk": "Eimsbüttel", "alias": ["Grindel", "Grindelviertel", "Rothenbaum", "Roter Baum"],
        "quellen": ["https://en.wikipedia.org/wiki/Hamburg_Kammerspiele", "https://www.hamburg-magazin.de/artikel/hamburger-kammerspiele"],
    },
    "kampnagel": {
        "name": "Kampnagel", "adresse": "Jarrestraße 20, 22303 Hamburg",
        "stadtteil": "Winterhude", "bezirk": "Hamburg-Nord", "alias": ["Jarrestadt"],
        "quellen": ["https://www.hamburg.de/branchenbuch/hamburg/eintrag/1062627/", "https://www.hamburg-magazin.de/artikel/hamburgs-theater-b%C3%BChnen-in-hamburgs-norden"],
    },
    "komödie": {
        "name": "Komödie Winterhuder Fährhaus", "adresse": "Hudtwalckerstraße 13, 22299 Hamburg",
        "stadtteil": "Winterhude", "bezirk": "Hamburg-Nord", "alias": ["Fährhaus"],
        "quellen": ["https://www.hamburg-magazin.de/artikel/hamburgs-theater-b%C3%BChnen-in-hamburgs-norden", "https://www.speisekarte.de/hamburg/restaurant/winterhuder_faehrhaus"],
    },
}

_WHERE = re.compile(r"\bwo\s+(?:liegt|ist|befindet sich|finde ich|steht)\b|\badresse\b|\bin welchem (?:stadtteil|bezirk)\b|\bwelcher (?:stadtteil|bezirk)\b|\bstadtteil\b.*\b(?:liegt|ist)\b|\bwo\s+genau\b", re.I)
_WHICH = re.compile(r"\bwelche\s+(?:theater|häuser|haeuser|bühnen|buehnen|spielstätten|spielstaetten)\b.*\b(?:gibt|liegen|sind)\b|\bgibt es .*theater\b", re.I)
_SCHEDULE = re.compile(r"\b(?:heute|morgen|spielt|läuft|laeuft|termin|vorstellung|spielplan|programm|wann|stück|stuecke|karten)\b", re.I)


def _find(houses: list[str]):
    out = []
    for token in houses:
        for key, f in HOUSE_FACTS.items():
            if key in token.lower() and f not in out:
                out.append(f)
    return out


def is_house_info_question(low: str) -> str | None:
    """'where' wenn nach Lage/Adresse eines Hauses gefragt wird, 'which' bei 'Welche Theater gibt es in X'."""
    if _SCHEDULE.search(low):
        return None
    if _WHERE.search(low):
        return "where"
    if _WHICH.search(low):
        return "which"
    return None


def render_house_where(houses: list[str]) -> str | None:
    facts = _find(houses)
    if not facts:
        return None
    lines = []
    for f in facts:
        if f["stadtteil"]:
            lage = f"im Stadtteil {f['stadtteil']} (Bezirk {f['bezirk']})"
        else:
            lage = f"im Bezirk {f['bezirk']}"
        line = f"**{f['name']}**: {f['adresse']}, {lage}."
        if f.get("hinweis"):
            line += f" {f['hinweis']}"
        lines.append(line)
    return "\n\n".join(lines)


def render_district_houses(label: str, houses: list[str]) -> str | None:
    facts = _find(houses)
    if not facts:
        return None
    parts = []
    for f in facts:
        wo = f["stadtteil"] or f"Bezirk {f['bezirk']}"
        parts.append(f"{f['name']} ({f['adresse'].split(',')[0]}, {wo})")
    if len(facts) == 1:
        return f"Erfasst ist in {label} nur: {parts[0]}."
    return f"In {label} sind {len(facts)} Häuser erfasst: " + "; ".join(parts) + "."
