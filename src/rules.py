"""Regeln fuer Variante C: Haus, Datum, Spielort, Produktion, Status usw. ohne Sprachmodell.

Alles hier ist reines Python und laesst sich ohne Modell testen:
    python -m scripts.check_rules tests/theaterbot_questions_3.json
"""
import re
from datetime import date, timedelta

MONTHS = {
    "januar": 1, "februar": 2, "märz": 3, "maerz": 3, "april": 4, "mai": 5, "juni": 6,
    "juli": 7, "august": 8, "september": 9, "oktober": 10, "november": 11, "dezember": 12,
}
_MONTH_RE = "|".join(sorted(MONTHS, key=len, reverse=True))
WEEKDAYS = {
    "montag": 0, "dienstag": 1, "mittwoch": 2, "donnerstag": 3, "freitag": 4,
    "samstag": 5, "sonnabend": 5, "sonntag": 6,
}

# Suchwort (Kleinbuchstaben) -> eindeutiger Teil des Hausnamens in den Daten
HOUSE_ALIASES = {
    r"thalia": "thalia",
    r"altonaer": "altonaer",
    r"schauspielhaus|schauspiel haus": "schauspielhaus",
    r"ernst[- ]deutsch": "ernst deutsch",
    r"kammerspiele": "kammerspiele",
    r"kampnagel": "kampnagel",
    r"komödie|komoedie|winterhuder|fährhaus|faehrhaus": "komödie",
    r"lichthof": "lichthof",
    r"ohnsorg": "ohnsorg",
    r"staatsoper": "staatsoper",
    r"allee[- ]theater|kammeroper": "allee",
    r"monsun": "monsun",
}

# Haeuser, die nicht in den Daten sind (andere Staedte oder Hamburger Haeuser ohne Erfassung).
NOT_COVERED = [
    (r"burgtheater", "Burgtheater"),
    (r"volkstheater", "Volkstheater"),
    (r"berliner ensemble", "Berliner Ensemble"),
    (r"schaubühne|schaubuehne", "Schaubühne"),
    (r"volksbühne|volksbuehne", "Volksbühne"),
    (r"residenztheater", "Residenztheater"),
    (r"semperoper", "Semperoper"),
    (r"metropolitan opera|\bscala\b", "dieses Opernhaus"),
    (r"st\.? pauli theater", "St. Pauli Theater"),
    (r"schmidt theater|schmidt-theater", "Schmidt Theater"),
    (r"hansa[- ]theater", "Hansa-Theater"),
    (r"neue flora", "Neue Flora"),
    (r"mehr!? theater", "Mehr! Theater"),
    (r"fliegende bauten", "Fliegende Bauten"),
    (r"opernloft", "Opernloft"),
    (r"imperial theater", "Imperial Theater"),
    (r"sprechwerk", "Sprechwerk"),
]

_STOP_PRODUCTIONS = {"führung", "führungen", "premiere", "vorstellung", "theater", "konzert", "gastspiel"}


def _norm(text: str) -> str:
    return " " + re.sub(r"[^0-9a-zäöüß]+", " ", text.lower()).strip() + " "


class RuleFilter:
    def __init__(self, houses, production_names, event_texts, today: date, earliest: str, latest: str):
        self.today = today
        self.earliest = earliest
        self.latest = latest
        self.houses = houses
        self._house_patterns = []
        for pattern, token in HOUSE_ALIASES.items():
            matches = [h for h in houses if token in h.lower()]
            if len(matches) == 1:
                self._house_patterns.append((re.compile(pattern), matches[0]))
        names = []
        for name in production_names:
            norm = _norm(name)
            if len(norm.strip()) >= 5 and norm.strip() not in _STOP_PRODUCTIONS:
                names.append((norm, name))
        names.sort(key=lambda pair: -len(pair[0]))
        self._names = names
        venues = set()
        for text in event_texts:
            found = re.search(r"Spielort: ([^\n]+)", text)
            if found:
                core = re.split(r"[,(]", found.group(1))[0].strip()
                if len(core) >= 8 and ":" not in core:
                    venues.add(core)
        self._venues = sorted(venues, key=lambda v: -len(v))

    # --- Teilregeln -------------------------------------------------------------
    def _production(self, text: str):
        """Gibt (Produktion, Fragetext ohne den Produktionsnamen) zurueck. Der Fragetext behaelt Satzzeichen."""
        padded = _norm(text)
        low = text.lower()
        for norm, name in self._names:
            if norm in padded:
                pattern = r"(?<![0-9a-zäöüß])" + r"[^0-9a-zäöüß]+".join(map(re.escape, norm.split())) + r"(?![0-9a-zäöüß])"
                return name, re.sub(pattern, " ", low)
        return None, low

    def _resolve(self, day, month, year):
        try:
            if year:
                return date(year, month, day)
            candidate = date(self.today.year, month, day)
            return candidate if candidate >= self.today else date(self.today.year + 1, month, day)
        except ValueError:
            return None

    def _dates(self, low: str):
        """Gibt (date_from, date_to, explizit) zurueck, sonst (heute, None, False)."""
        today = self.today
        spans = []
        explicit = []
        work = low
        for found in re.finditer(
            rf"\b(\d{{1,2}})\.\s*(?:und|bis|-|–)\s*(\d{{1,2}})\.\s*({_MONTH_RE})\b(?:\s+(\d{{4}}))?", low
        ):
            year = int(found.group(4)) if found.group(4) else None
            for number in (found.group(1), found.group(2)):
                day = self._resolve(int(number), MONTHS[found.group(3)], year)
                if day:
                    explicit.append((day, found.start()))
            spans.append(found.span())
        for found in re.finditer(rf"\b(\d{{1,2}})\.\s*({_MONTH_RE})\b(?:\s+(\d{{4}}))?", low):
            if any(s <= found.start() < e for s, e in spans):
                continue
            day = self._resolve(int(found.group(1)), MONTHS[found.group(2)], int(found.group(3)) if found.group(3) else None)
            if day:
                explicit.append((day, found.start()))
                spans.append(found.span())
        for found in re.finditer(r"\b(\d{1,2})\.(\d{1,2})\.(?:(\d{4}))?", low):
            if any(s <= found.start() < e for s, e in spans):
                continue
            day = self._resolve(int(found.group(1)), int(found.group(2)), int(found.group(3)) if found.group(3) else None)
            if day:
                explicit.append((day, found.start()))
                spans.append(found.span())
        for start, end in sorted(spans, reverse=True):
            work = work[:start] + " " * (end - start) + work[end:]
        if explicit:
            explicit.sort(key=lambda pair: pair[0])
            days = [d for d, _ in explicit]
            first, last = days[0], days[-1]
            before = low[: explicit[0][1]].rstrip()
            if len(days) == 1 and re.search(r"\bab(?: dem)?$", before):
                return first.isoformat(), None, True
            if len(days) == 1 and re.search(r"\bbis(?: zum| zu)?$", before):
                return today.isoformat(), first.isoformat(), True
            return first.isoformat(), last.isoformat(), True
        if "übermorgen" in work:
            d = today + timedelta(days=2)
            return d.isoformat(), d.isoformat(), True
        if "vorgestern" in work:
            d = today - timedelta(days=2)
            return d.isoformat(), d.isoformat(), True
        if "gestern" in work:
            d = today - timedelta(days=1)
            return d.isoformat(), d.isoformat(), True
        if "heute" in work:
            return today.isoformat(), today.isoformat(), True
        if re.search(r"(?<!guten )(?<!gute )\bmorgen\b", work):
            d = today + timedelta(days=1)
            return d.isoformat(), d.isoformat(), True
        if "wochenende" in work:
            if today.weekday() == 6:
                return today.isoformat(), today.isoformat(), True
            sat = today + timedelta(days=(5 - today.weekday()) % 7)
            return sat.isoformat(), (sat + timedelta(days=1)).isoformat(), True
        if re.search(r"(nächste|naechste|kommende) woche", work):
            monday = today + timedelta(days=7 - today.weekday())
            return monday.isoformat(), (monday + timedelta(days=6)).isoformat(), True
        if re.search(r"(diese|dieser) woche", work):
            return today.isoformat(), (today + timedelta(days=6 - today.weekday())).isoformat(), True
        if "silvester" in work:
            d = self._resolve(31, 12, None)
            return d.isoformat(), d.isoformat(), True
        if "heiligabend" in work:
            d = self._resolve(24, 12, None)
            return d.isoformat(), d.isoformat(), True
        if re.search(r"weihnacht", work):
            a = self._resolve(24, 12, None)
            return a.isoformat(), (a + timedelta(days=2)).isoformat(), True
        found = re.search(rf"\b({_MONTH_RE})\b(?:\s+(\d{{4}}))?", work)
        if found:
            month = MONTHS[found.group(1)]
            year = int(found.group(2)) if found.group(2) else (today.year if month >= today.month else today.year + 1)
            first = date(year, month, 1)
            last = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
            return first.isoformat(), last.isoformat(), True
        found = re.search(r"\b(montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonnabend|sonntag)\b", work)
        if found:
            d = today + timedelta(days=(WEEKDAYS[found.group(1)] - today.weekday()) % 7)
            return d.isoformat(), d.isoformat(), True
        return today.isoformat(), None, False

    # --- Hauptfunktion ----------------------------------------------------------
    def parse(self, question: str) -> dict:
        low = question.lower()
        result = {
            "not_covered": None, "past": False, "house": None, "houses": [], "venue": None,
            "production": None, "status": None, "kind": None, "on_tour": None, "limit": None,
            "date_from": None, "date_to": None, "date_explicit": False, "time_from": None, "time_to": None,
            "rule_needs_events": False,
        }
        for pattern, label in NOT_COVERED:
            if re.search(pattern, low) and not any(v.lower() in low for v in self._venues):
                result["not_covered"] = label
                return result
        production, low_wo_prod = self._production(question)
        result["production"] = production
        houses = []
        for pattern, name in self._house_patterns:
            if pattern.search(low) and name not in houses:
                houses.append(name)
        result["houses"] = houses
        if len(houses) == 1:
            result["house"] = houses[0]
        if not houses:
            for venue in self._venues:
                if venue.lower() in low:
                    result["venue"] = venue
                    break
        date_from, date_to, explicit = self._dates(low_wo_prod)
        result["date_from"], result["date_to"], result["date_explicit"] = date_from, date_to, explicit
        result["time_from"], result["time_to"] = parse_times(low_wo_prod)
        if date_to and date_to < self.earliest:
            result["past"] = True
        if re.search(r"ausverkauft", low):
            result["status"] = "ausverkauft"
        elif re.search(r"restkarte|fast ausverkauft|wenige karten", low):
            result["status"] = "nur noch Restkarten"
        if re.search(r"voraufführung|vorpremiere", low):
            result["kind"] = "Voraufführung"
        elif re.search(r"premiere", low):
            result["kind"] = "Premiere"
        elif re.search(r"\bführung|\bfuehrung", low):
            result["kind"] = "Führung"
        if re.search(r"gastspiel|auf tour|tournee", low):
            result["on_tour"] = True
        relative_span = re.search(r"nächste[nrs]?\s+(woche|monat|wochenende|jahr)", low)
        if re.search(r"\bnächst\w*|\bnaechst\w*", low) and not relative_span:
            result["limit"] = 3
        words = r"wann|termin|spielt|spielen|läuft|laeuft|laufen|vorstellung|karten|karte|preis|kostet|kosten|spielplan|programm|aufführung|gastspiel|premiere|restkarten|ausverkauft|veranstaltung|zu sehen|gibt es"
        # Ein Datum allein reicht nicht ("Wetter morgen"): es braucht Theaterbezug.
        result["rule_needs_events"] = bool(
            houses or result["venue"] or result["production"] and re.search(words, low)
            or result["status"] or result["kind"] or result["on_tour"] or re.search(words, low)
        )
        return result


def _hm(hour: str, minute: str | None) -> str:
    return f"{int(hour):02d}:{int(minute or 0):02d}"


def _minus_minute(hm: str) -> str:
    total = int(hm[:2]) * 60 + int(hm[3:]) - 1
    return f"{total // 60:02d}:{total % 60:02d}"


def parse_times(low: str) -> tuple[str | None, str | None]:
    """Uhrzeit-Grenzen aus der Frage: 'nach 18 Uhr', 'ab 19:30 Uhr', 'vor 20 Uhr', 'um 20 Uhr', 'abends' ...
    Rueckgabe (von, bis) als 'HH:MM', beide inklusive."""
    lo = hi = None
    found = re.search(r"\b(?:nach|ab)\s+(\d{1,2})(?::(\d{2}))?\s*uhr", low)
    if found:
        lo = _hm(found.group(1), found.group(2))
    found = re.search(r"\bbis\s+(\d{1,2})(?::(\d{2}))?\s*uhr", low)
    if found:
        hi = _hm(found.group(1), found.group(2))
    found = re.search(r"\bvor\s+(\d{1,2})(?::(\d{2}))?\s*uhr", low)
    if found:
        hi = _minus_minute(_hm(found.group(1), found.group(2)))
    found = re.search(r"\bum\s+(\d{1,2})(?::(\d{2}))?\s*uhr", low)
    if found:
        lo = hi = _hm(found.group(1), found.group(2))
    if lo is None and hi is None:
        if re.search(r"\babends?\b|tagabend\b", low):
            lo = "18:00"
        elif re.search(r"nachmittag", low):
            lo, hi = "12:00", "17:59"
        elif re.search(r"vormittag|\bmorgens\b", low):
            hi = "11:59"
        elif re.search(r"\bmittags?\b", low):
            lo, hi = "11:00", "14:00"
    return lo, hi
