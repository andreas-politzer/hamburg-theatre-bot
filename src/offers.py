"""Folgeangebote bei leerer Suche: feste Regeln in Python, kein Modell.

Pro leerer Antwort gibt es hoechstens EIN Angebot. Gelockert wird nur Uhrzeit oder Ort (Haus/Stadtteil), nie die
Produktion, die Art oder der Kartenstatus. Der Zeitraum steckt schon in der leeren Antwort ("naechste Termine danach").
Das Angebot wird nur gemacht, wenn die Daten mindestens einen Termin dazu haben. Bis zu DIRECT_MAX Treffer zeigt
Python sie gleich, ab dann kommt eine Rueckfrage, die nur fuer den naechsten Zug gilt.
"""
from __future__ import annotations

import re
import uuid

DIRECT_MAX = 3

YES = {
    "ja", "jap", "jo", "jawohl", "gerne", "gern", "ja gerne", "ja gern", "ja bitte", "bitte", "klar", "ja klar",
    "ok", "okay", "unbedingt", "sehr gerne", "gerne doch", "mach das", "zeig", "zeig sie", "zeig mal", "bitte zeigen",
}
NO = {
    "nein", "nee", "nö", "noe", "lieber nicht", "nein danke", "danke nein", "bloß nicht", "bloss nicht",
    "nicht nötig", "nicht noetig", "passt schon", "egal", "nein lieber nicht", "ne", "nö danke", "nee danke",
}


def classify_reply(text: str) -> str | None:
    """'yes' oder 'no' nur bei kurzer Eingabe, die GANZ in der engen Liste steht. Sonst None (neue Frage).
    'ja, aber morgen', 'ja im Thalia' oder alles mit Fragezeichen zaehlt nie als Annahme."""
    clean = re.sub(r"[^\wäöüß ]+", " ", text.lower())
    clean = re.sub(r"\s+", " ", clean).strip()
    if "?" in text or not clean or len(clean.split()) > 4:
        return None
    if clean in YES:
        return "yes"
    if clean in NO:
        return "no"
    return None


def _plural(n: int) -> str:
    return "1 Termin" if n == 1 else f"{n} Termine"


def find_alternative(select, rules: dict, production) -> dict | None:
    """select(flt) -> Liste von Terminknoten. Gibt None zurueck oder:
    {"mode": "direct"|"offer", "relax": "time"|"house", "rules": neue Regeln, "nodes": [...], "count": n,
     "id", "label", "question", "lead"}"""
    candidates = []
    if rules.get("status") and production:
        candidates.append(("status", {**rules, "status": None}))
    if rules.get("time_from") or rules.get("time_to"):
        candidates.append(("time", {**rules, "time_from": None, "time_to": None}))
    if rules.get("houses") and not production:
        candidates.append(("house", {**rules, "houses": [], "district": None, "house": None}))
    for relax, new_rules in candidates:
        nodes = select({**new_rules, "production": production})
        if not nodes:
            continue
        n = len(nodes)
        if relax == "status":
            st = rules.get("status")
            lead = f"Ohne den Filter „{st}“ gibt es dazu:"
            question = f"Soll ich die Termine dieses Stücks ohne den Filter „{st}“ zeigen? ({_plural(n)})"
            label = f"Termine ohne Filter „{st}“ zeigen ({_plural(n)})"
        elif relax == "time":
            lead = "Zu anderen Uhrzeiten gibt es dazu:"
            question = f"Soll ich auch Termine zu anderen Uhrzeiten zeigen? ({_plural(n)})"
            label = f"Andere Uhrzeiten zeigen ({_plural(n)})"
        else:
            where = rules.get("district") or "dem gefragten Haus"
            lead = f"Außerhalb von {where} gibt es dazu:" if rules.get("district") else "In anderen Häusern gibt es dazu:"
            question = f"Soll ich in allen erfassten Häusern suchen? ({_plural(n)})"
            label = f"In ganz Hamburg suchen ({_plural(n)})"
        return {
            "mode": "direct" if n <= DIRECT_MAX else "offer", "relax": relax, "rules": new_rules,
            "production": production, "nodes": nodes, "count": n,
            "id": "offer_" + uuid.uuid4().hex[:4], "label": label, "question": question, "lead": lead,
        }
    return None
