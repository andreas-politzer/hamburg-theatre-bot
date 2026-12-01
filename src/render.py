"""Variante C3: Python schreibt die Termin-Fakten, das Modell nur den Einleitungssatz.

Reine Funktionen ohne Modell. Test:  python -m scripts.check_render
"""
import re


def event_fields(node) -> dict:
    lines = node.text.split("\n")
    fields = {"Titel": lines[0].split(": ", 1)[-1].strip() if lines else ""}
    for line in lines[1:]:
        key, _, value = line.partition(": ")
        fields.setdefault(key.strip(), value.strip())
    return fields


KIND_LABEL = {"sonst. Ver": "Sonstige Veranstaltung", "VSt Gasp": "Gastspiel-Vorstellung"}


def short_house(name: str) -> str:
    """'Thalia Theater (Hamburg)' -> 'Thalia Theater' (verhindert verschachtelte Klammern)."""
    return re.sub(r"\s*\(Hamburg\)$", "", name)


def _row(node, full: bool, show_house: bool, show_date: bool = True, show_status: bool = True) -> str:
    f = event_fields(node)
    meta = node.metadata
    raw = f.get("Datum", meta.get("date", ""))
    when = raw.split(", Beginn ", 1)[1] if (not show_date and ", Beginn " in raw) else raw.replace(", Beginn ", ", ")
    head = f"**{when}**"
    parts = [f["Titel"]]
    if show_house:
        parts.append(short_house(meta["house"]))
    if f.get("Spielort"):
        parts.append("Spielort: " + f["Spielort"])
    if f.get("Art") and f["Art"] not in ("Vorstellung", "VSt Gasp"):
        parts.append(KIND_LABEL.get(f["Art"], f["Art"]))
    if f.get("Gastspiel"):
        if "nicht im haus" in f["Gastspiel"].lower():
            parts.append("Gastspiel: findet nicht im Haus statt" + ("" if f.get("Spielort") else ", Ort nicht angegeben"))
        else:
            parts.append("Gastspiel: " + f["Gastspiel"])
    status = f.get("Kartenstatus", "keine Angabe")
    if show_status:
        parts.append("Kartenstatus: " + ("unbekannt" if status == "keine Angabe" else status))
    hint = f.get("Hinweis")
    if hint and len(hint) <= 120:
        parts.append(hint)
    if full:
        if f.get("Preis ab") and not f["Preis ab"].startswith("0,00"):  # 0,00 € ist ein Platzhalter der Quelle
            parts.append("ab " + f["Preis ab"])
        if f.get("Preise nach Platzgruppe"):
            parts.append("Preise nach Platzgruppe: " + f["Preise nach Platzgruppe"])
        elif f.get("Preise"):
            parts.append("Preise: " + f["Preise"])
    link = f.get("Tickets") or f.get("Quelle")
    text = f"- {head}: " + " · ".join(parts)
    if link and (full or len(link) < 90):
        text += f" ([Tickets]({link}))"
    return text


def render_events(nodes, total: int, complete: bool, day_in_intro: bool = False) -> str:
    """Markdown-Liste, die Fakten stammen 1:1 aus den Termindokumenten.
    Steht der Tag schon in der Einleitung, entfaellt er in den Zeilen. Ist der Kartenstatus bei allen
    unbekannt, steht das einmal am Ende statt in jeder Zeile."""
    full = len(nodes) <= 5
    houses = {n.metadata["house"] for n in nodes}
    show_house = len(houses) > 1
    show_date = not (len(nodes) >= 2 and day_in_intro and len({n.metadata["date"] for n in nodes}) == 1)
    all_unknown = len(nodes) >= 2 and all(event_fields(n).get("Kartenstatus", "keine Angabe") == "keine Angabe" for n in nodes)
    body = "\n".join(_row(n, full, show_house, show_date, not all_unknown) for n in nodes)
    if not show_house and houses:
        body = f"**{short_house(next(iter(houses)))}**\n\n" + body
    if all_unknown:
        body += "\n\nZum Kartenstatus gibt es bei diesen Terminen keine Angabe in den Daten."
    if not complete:
        body += f"\n\nGezeigt {'wird der nächste Termin' if len(nodes) == 1 else f'werden die ersten {len(nodes)}'}, insgesamt gibt es {total} Termine in dieser Auswahl."
    return body


_BANNED = re.compile(
    r"\d|\b(ein|eine|einen|einige|viele|zahlreiche|zwei|drei|vier|fünf|sechs|sieben|acht|neun|zehn|elf|zwölf)\b"
    r"|heute|morgen|gestern|abend|nacht|woche|monat|jahr|uhr|euro|€|preis|kost|gratis|kostenlos|ausverkauft|premiere|tanz|lach|spannend|verpass",
    re.IGNORECASE,
)
_POSITIVE = re.compile(r"\b(hier|folgend|gefunden|findest|finde|liste|übersicht)", re.IGNORECASE)


def intro_ok(intro: str, count: int) -> bool:
    """Einleitung ist nur Begruessung und Ueberleitung: keine Zahlen, Zeit-, Preis- oder Inhaltsaussagen."""
    if not intro or "\n" in intro.strip() or len(intro.split()) > 25:
        return False
    return bool(_POSITIVE.search(intro)) and not _BANNED.search(intro)


def fallback_intro(count: int, complete: bool) -> str:
    if count == 1:
        return "Hier ist der passende Termin:"
    return f"Hier sind die {count} passenden Termine:" if complete else "Hier sind die passenden Termine:"


# --- Steckbrief fuer Fragen zu Regie, Dauer, Alter, Besetzung ------------------------------------
_CREDIT_KEYS = {
    "untertitel", "von", "spielort im haus", "dauer", "altersempfehlung", "koproduktion", "hamburg-premiere",
    "premiere", "sprache", "hinweis zu inhalten", "regie", "bühne", "kostüme", "kostüm", "musik", "video",
    "live kamera", "dramaturgie", "licht", "licht-design", "lichtdesign", "ausstattung", "bühne & kostüm",
    "bühne und kostüme", "choreografie", "weitere mitwirkende", "zusatz", "reihe/festival", "reihe/kategorie",
    "bereich", "eintritt", "sparte", "uraufführung", "deutschsprachige erstaufführung", "musik/komposition",
    "live-musik", "quelle", "datenstand", "spielort", "hinweis", "mit (darstellende)", "produktion", "sound",
    "ton", "maske", "requisite", "licht & video", "bühnenbild", "kostümbild", "komposition", "künstlerische leitung",
}


def production_facts(node) -> dict:
    head = node.text.split("Beschreibung:")[0]
    facts: dict = {"Titel": node.metadata.get("production_name", ""), "Haus": node.metadata.get("house", "")}
    cast = []
    for line in head.split("\n")[1:]:
        key, sep, value = line.partition(": ")
        low = key.strip().lower()
        if not sep or not value.strip():
            continue
        if low == "regie":
            facts.setdefault("Regie", value.strip())
        elif low == "dauer":
            facts.setdefault("Dauer", value.strip())
        elif low == "altersempfehlung":
            facts.setdefault("Altersempfehlung", value.strip())
        elif low == "mit (darstellende)":
            facts["Besetzung"] = value.strip()
        elif low not in _CREDIT_KEYS and len(key) <= 70:
            cast.append(f"{value.strip()} ({key.strip()})")
    if "Besetzung" not in facts and cast:
        facts["Besetzung"] = "; ".join(cast)
    return facts


_ASKED = [
    ("Regie", re.compile(r"regie|regisseur")),
    ("Dauer", re.compile(r"dauer|wie lange")),
    ("Altersempfehlung", re.compile(r"alter|ab wie viel")),
    ("Besetzung", re.compile(r"besetzung|wer spielt|wer tritt|mitwirk|mitspiel|darsteller|schauspiel")),
]


def asked_attributes(question: str) -> list:
    low = question.lower()
    return [name for name, pattern in _ASKED if pattern.search(low)]


def render_production(docs, asked) -> str | None:
    """Steckbrief als Markdown. None, wenn eine gefragte Angabe in den Daten fehlt (dann antwortet das Modell)."""
    blocks = []
    for doc in docs:
        facts = production_facts(doc)
        if any(a not in facts for a in asked):
            continue
        lines = [f"**{facts['Titel']}** ({short_house(facts['Haus'])})"]
        for a in asked:
            value = facts[a]
            if a == "Altersempfehlung" and value.isdigit():
                value = f"ab {value} Jahren"
            if a == "Dauer":
                value = value.replace(" (Stunden:Minuten)", " Stunden:Minuten")
            lines.append(f"- {a}: {value}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) if blocks else None


# --- Antworten ohne Treffer, nicht erfasste Haeuser, Vergangenes ---------------------------------
def _de(iso: str) -> str:
    y, m, d = iso.split("-")
    return f"{d}.{m}.{y}"


def _house_short(name: str) -> str:
    return name.replace(" (Hamburg)", "")


def render_not_covered(label: str, houses) -> str:
    return (
        f"Zu **{label}** habe ich keine Daten. Ich kenne nur die Spielpläne dieser {len(houses)} Hamburger Häuser: "
        + ", ".join(_house_short(h) for h in houses)
        + ". Frag mich gern zu einem davon."
    )


def render_past(date_from: str, earliest: str) -> str:
    return (
        f"Zu früheren Terminen (gefragt: {_de(date_from)}) habe ich keine Daten, mein Spielplan beginnt am "
        f"{_de(earliest)}. Frag mich gern nach heute oder kommenden Terminen."
    )


def render_empty(rules: dict, production, later, other_events, n_houses: int) -> str:
    if rules.get("houses"):
        scope = ", ".join(_house_short(h) for h in rules["houses"])
    elif rules.get("venue"):
        scope = "Spielort " + rules["venue"]
    else:
        scope = f"allen {n_houses} erfassten Häusern"
    when = ""
    if rules.get("date_explicit"):
        a, b = rules.get("date_from"), rules.get("date_to")
        when = f"am {_de(a)}" if a == b or not b else f"vom {_de(a)} bis {_de(b)}"
    tl = time_label(rules.get("time_from"), rules.get("time_to"))
    if tl:
        when = (when + ", " if when else "") + tl
    extras = [x for x in (f"Produktion {production}" if production else "", rules.get("status") and f"Kartenstatus {rules['status']}",
                          rules.get("kind") and f"Art {rules['kind']}", rules.get("on_tour") and "nur Gastspiele") if x]
    details = ", ".join(x for x in [scope, when, *extras] if x)
    text = f"Dafür ist im Datenstand kein Termin eingetragen ({details}). Die Suche hat alle erfassten Termine durchsucht."
    if other_events:
        text += f"\n\n**{production}** läuft in diesen Häusern:\n" + "\n".join(_row(n, False, True) for n in other_events)
    elif later:
        text += "\n\nDie nächsten eingetragenen Termine dieser Auswahl danach:\n" + "\n".join(_row(n, False, True) for n in later)
    return text


def render_out_of_scope(houses) -> str:
    return (
        f"Dazu habe ich keine Daten. Ich beantworte nur Fragen zu den Spielplänen von {len(houses)} Hamburger Häusern: "
        "Termine, Stücke, Besetzung, Regie, Dauer und Kartenstatus. Frag mich gern dazu."
    )


AVAILABILITY = re.compile(r"wie viele karten|freie karten|noch frei|noch karten|karten.*(frei|verfügbar)|verfügbar")


def availability_intro(question: str, nodes) -> str | None:
    """Fragt jemand nach freien Karten und alle Termine haben 'keine Angabe', sagt Python das klar."""
    if AVAILABILITY.search(question.lower()) and nodes and all(n.metadata.get("status") == "keine Angabe" for n in nodes):
        return "Zu freien Karten gibt es in meinen Daten keine Angabe, der Kartenstatus ist bei diesen Terminen unbekannt (keine Anzahl). Hier die Termine:"
    return None


# --- Informative Einleitung (Python, ohne Modell) -------------------------------------------------
from datetime import date as _date

_WEEKDAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
_NOUNS = {  # (Einzahl mit Artikel, Mehrzahl)
    "ausverkauft": ("Ein ausverkaufter Termin", "ausverkaufte Termine"),
    "nur noch Restkarten": ("Ein Termin mit Restkarten", "Termine mit Restkarten"),
    "Premiere": ("Eine Premiere", "Premieren"),
    "Führung": ("Eine Führung", "Führungen"),
    "Voraufführung": ("Eine Voraufführung", "Voraufführungen"),
    "on_tour": ("Ein Gastspiel", "Gastspiele"),
}


def time_label(lo, hi) -> str:
    if lo and hi:
        return f"um {lo} Uhr" if lo == hi else f"zwischen {lo} und {hi} Uhr"
    if lo:
        return f"ab {lo} Uhr"
    if hi:
        return f"bis {hi} Uhr"
    return ""


def _de_iso(iso: str) -> str:
    return f"{iso[8:10]}.{iso[5:7]}.{iso[:4]}"


def day_label(iso: str, today: _date) -> str:
    d = _date.fromisoformat(iso)
    full = f"{_WEEKDAYS[d.weekday()]}, {d:%d.%m.%Y}"
    delta = (d - today).days
    if delta in (0, 1, -1):
        return {0: "heute", 1: "morgen", -1: "gestern"}[delta] + f" ({full})"
    return f"am {full}"


def list_intro(rules: dict, production, total: int, shown: int, complete: bool, today: _date, n_houses: int = 12) -> str:
    """Ein Satz, der die gestellte Frage aufgreift: was, wo, wann, wie viele."""
    status, kind = rules.get("status"), rules.get("kind")
    key = status if status in _NOUNS else kind if kind in _NOUNS else "on_tour" if rules.get("on_tour") else None
    houses = [short_house(h) for h in rules.get("houses") or []]
    joined = (", ".join(houses[:-1]) + " und " + houses[-1]) if len(houses) > 1 else (houses[0] if houses else "")
    if production:
        scope = f"für **{production}**" + (f" im {joined}" if 0 < len(houses) <= 3 else "")
    elif houses:
        scope = f"im {joined}" if len(houses) <= 3 else f"in {len(houses)} Häusern"
    elif rules.get("venue"):
        scope = f"am Spielort {rules['venue']}"
    else:
        scope = "in Hamburg"
    a, b = rules.get("date_from"), rules.get("date_to")
    when = ""
    if rules.get("date_explicit") and a:
        if not b:
            when = "ab " + _de_iso(a)
        elif a == b:
            when = day_label(a, today)
        else:
            when = f"vom {_de_iso(a)} bis {_de_iso(b)}"
    tail = ", ".join(x for x in (when, time_label(rules.get("time_from"), rules.get("time_to"))) if x)
    tail = f", {tail}" if tail else ""
    if not complete and shown == 1:
        head = "Nächster Termin"
    elif not complete:
        head = f"Die nächsten {shown} von {total} Terminen"
    elif total == 1:
        head = _NOUNS[key][0] if key else "Ein Termin"
    else:
        head = f"{total} {_NOUNS[key][1] if key else 'Termine'}"
    return f"{head} {scope}{tail}:"
