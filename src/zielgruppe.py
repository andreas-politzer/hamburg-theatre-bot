"""Zielgruppen 'Kinder' und 'Jugend' aus den Produktionstexten (feste Regeln, keine Modellentscheidung).

Quellen: das Feld 'Altersempfehlung' bzw. 'ab N Jahren' im Text und eindeutige Stichwoerter.
Nicht gezaehlt: 'Familie' allein (steht auch bei Erwachsenenstuecken), 'Maerchen' allein, 'fuer Kinder' allein
(steht auch in Biografien). Alter ab 10: zaehlt als Kinder UND Jugend (Grenzbereich).
KIDS_EXTRA / YOUTH_EXTRA: von Hand nachgetragen, KIDS_EXCLUDE / YOUTH_EXCLUDE: von Hand ausgeschlossen."""
import re

KIDS_RE = re.compile(
    r"kinderstück|kindertheater|theater für kinder|musiktheater für kinder|\bkids\b|weihnachtsmärchen|kinderoper|kinderkonzert"
    r"|familienvorstellung|für kinder ab|kinder ab \d",
    re.IGNORECASE,
)
YOUTH_RE = re.compile(r"jugendstück|jugendtheater|für jugendliche|jugendprogramm", re.IGNORECASE)
AGE_RE = re.compile(r"altersempfehlung:\s*(?:ab\s*)?(\d{1,2})|\bab (\d{1,2}) jahren", re.IGNORECASE)

KIDS_EXTRA = {
    "PETERCHENS MONDFAHRT",  # Ernst Deutsch: Text ohne Hinweis
    "Das doppelte Lottchen – Dubbelt höllt beter",  # Kaestner-Klassiker, Ohnsorg Studio
    "De Fischer un sien Fro",  # Maerchen, Ohnsorg
    "Führung für Familien",
    "Führungen für Kita­gruppen und Grund­schulen",
    "Schulklassen­besuche zu den Generalproben",
}
YOUTH_EXTRA = {"Schulklassen­besuche zu den Generalproben"}
KIDS_EXCLUDE = {"Wir müssen reden", "Baracke"}
YOUTH_EXCLUDE = {"Wir müssen reden", "Baracke"}


def _age_min(text: str):
    found = [int(a or b) for a, b in AGE_RE.findall(text)]
    return min(found) if found else None


def zielgruppen(prod_text: dict) -> dict:
    """production_name -> Text. Rueckgabe {'kinder': {Namen}, 'jugend': {Namen}}."""
    kids, youth = set(), set()
    for name, text in prod_text.items():
        age = _age_min(text)
        if KIDS_RE.search(text) or KIDS_RE.search(name) or (age is not None and age <= 10):
            kids.add(name)
        if YOUTH_RE.search(text) or (age is not None and 10 <= age <= 17):
            youth.add(name)
    return {"kinder": (kids | KIDS_EXTRA) - KIDS_EXCLUDE, "jugend": (youth | YOUTH_EXTRA) - YOUTH_EXCLUDE}


def kids_names(prod_text: dict) -> set:  # Kompatibilitaet
    return zielgruppen(prod_text)["kinder"]
