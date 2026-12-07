"""Regeln fuer Variante C: Haus, Datum, Spielort, Produktion, Status usw. ohne Sprachmodell.

Alles hier ist reines Python und laesst sich ohne Modell testen:
    python -m scripts.check_rules tests/theaterbot_questions_3.json
"""
import difflib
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
    r"altonaer|altona theater": "altonaer",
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
    (r"\b(?:in|aus|nach|von)\s+(berlin|münchen|muenchen|wien|köln|koeln|frankfurt|dresden|hannover|bremen|leipzig|stuttgart|zürich|zuerich|kiel|lübeck|luebeck|rostock|düsseldorf|duesseldorf|nürnberg|nuernberg|bonn|mainz|münster|muenster|hannover|schwerin|potsdam|oldenburg|flensburg)\b", "dieser Ort"),
]

# Stadtteile, Bezirke und Volksnamen -> erfasste Haeuser (Token = Teil des Hausnamens).
# Die Zuordnung stammt nicht aus den Daten (dort stehen keine Adressen), sondern aus Web-Recherche
# (Stand 2026-12-03). Unsichere Zuordnungen stehen nur auf Bezirksebene (siehe DISTRICT_NOTES).
DISTRICTS = [
    (r"bahrenfeld", "Bahrenfeld", ["lichthof"]),
    (r"st\.? georg", "St. Georg", ["schauspielhaus", "ohnsorg"]),
    (r"ottensen", "Ottensen", ["altonaer"]),
    (r"altona[- ]altstadt", "Altona-Altstadt", ["allee"]),
    (r"winterhude", "Winterhude", ["kampnagel", "komödie"]),
    (r"uhlenhorst|mundsburg", "Uhlenhorst", ["ernst deutsch"]),
    (r"rotherbaum|rothenbaum|rote[rn]? baum|grindel", "Rotherbaum", ["kammerspiele"]),
    (r"eimsb[üu]ttel", "Eimsbüttel", ["kammerspiele"]),
    (r"hamburg[- ]nord", "Hamburg-Nord", ["kampnagel", "komödie", "ernst deutsch"]),
    (r"hamburg[- ]mitte", "Hamburg-Mitte", ["thalia", "schauspielhaus", "ohnsorg", "staatsoper"]),
    (r"\baltona\b(?!er)", "Altona", ["allee", "altonaer", "lichthof", "monsun"]),
]
# Stadtteile ohne erfasstes Haus.
EMPTY_DISTRICTS = [
    (r"schanzenviertel|sternschanze|\bschanze\b", "dem Schanzenviertel"),
    (r"st\.? pauli|reeperbahn", "St. Pauli"),
    (r"harburg", "Harburg"), (r"bergedorf", "Bergedorf"), (r"wandsbek", "Wandsbek"),
    (r"eppendorf", "Eppendorf"), (r"barmbek", "Barmbek"), (r"blankenese", "Blankenese"),
    (r"hafencity", "der HafenCity"), (r"volksdorf", "Volksdorf"), (r"ottensen[- ]nord", "Ottensen-Nord"),
]
DISTRICT_NOTES = "Altonaer Theater (Museumstrasse) und Monsun (Billrothstrasse) sind nur auf Bezirksebene zugeordnet, weil die Stadtteilgrenze unklar ist."
_DATE_WORD = (
    r"heute|morgen|übermorgen|uebermorgen|am|im|in|um|den|dem|diese[nrm]?|nächste[nrm]?|naechste[nrm]?|woche|wochenende|"
    r"montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag|abend|abends|vormittag|nachmittag|mittag|nacht|"
    r"januar|februar|märz|april|mai|juni|juli|august|september|oktober|november|dezember|und|dann|also|bitte|"
    r"\d{1,2}\.?(?:\d{1,2}\.?)?(?:\d{4})?|\d{1,2}[:.]\d{2}\s*uhr|uhr"
)
# Nachricht besteht ausschliesslich aus Datumswoertern (hoechstens 6 Woerter); "wetter morgen" gehoert nicht dazu.
DATE_ONLY = re.compile(rf"(?:(?:{_DATE_WORD})(?:\s+|$)){{1,6}}", re.I)
AGE_Q = re.compile(
    r"ab welchem alter|ab wie viel\w* jahr|ab wie alt|altersempfehlung|altersfreigabe|altersangabe|für welches alter|fuer welches alter"
    r"|wie alt (muss|müssen|sollte|sollten|darf|dürfen)|empfohlen ab|geeignet ab|mindestalter",
    re.I,
)
AGE_IN_TEXT = re.compile(r"altersempfehlung|empfohlen ab|\bab \d+ jahre|für kinder ab|\(ab \d+ jahren\)|\b\d+\+", re.I)

_STOP_PRODUCTIONS = {"führung", "führungen", "premiere", "vorstellung", "theater", "konzert", "gastspiel"}


def _fold(text: str) -> str:
    """ae/oe/ue-Schreibweise und Akzente vereinheitlichen (Dornröschen = Dornroeschen)."""
    import unicodedata
    text = text.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def _norm(text: str) -> str:
    return " " + re.sub(r"[^0-9a-zäöüß]+", " ", text.lower()).strip() + " "


NO_DATA_ROUTE = re.compile(
    r"\banfahrt|\banreise|wie komme ich (\w+ )*?(hin|zum|zur|ins|nach|dorthin)\b|wie kommt man (\w+ )*?(hin|zum|zur|ins|nach)\b"
    r"|wie gelange|parkplatz|parkhaus|\bparken\b|mit der (s-|u-)?bahn|mit dem (bus|auto|zug|fahrrad|taxi)"
    r"|s-bahn|u-bahn|haltestelle|\bhvv\b|öffentlich\w* verkehr"
)
NO_DATA_FOOD = re.compile(r"restaurant|essen gehen|\b(?:ein|das|kein|kostet|kosten) essen\b|essen und trinken|essen im|getränk|getraenk|gastronomie|abendessen|mittagessen|etwas essen|was essen|zu essen|speisekarte|\bsaft\b|\w+saft\b|\bbier\b|\bwein\b|\bsekt\b|cocktail|kaffee|snack|brezel|kuchen|stehtisch|vorbestell\w*|pausengetr\w+")
DRINK_WORD = re.compile(r"\w+saft\b|\bsaft\b|\bbier\b|\bwein\b|\bsekt\b|cocktail|kaffee|snack|brezel|kuchen")
THEATRE_WORD = re.compile(r"theater|\boper\b|spielort|\bhaus\b|bühne|buehne|kampnagel|lichthof|kammerspiele")
CONTENT_Q = re.compile(
    r"worum geht|handlung|\binhalt\b|geht es (in|im|um)|\bstory\b|\broman\b|\bbuch\b|romanvorlage|\bvorlage\b"
    r"|\bautor|schriftsteller|dramatiker|geschrieben|verfasst|nach (dem|einem) (roman|buch|märchen)",
    re.I,
)
CONTENT_PERSON = re.compile(r"(?i:stück|stücke|inszenierung|werk|werke)\b.*\bvon [A-ZÄÖÜ][\wäöüß]+ [A-ZÄÖÜ][\wäöüß]+")
CONTENT_EXCLUDE = re.compile(
    r"\bwann\b|termin|nächst|naechst|heute|morgen|\buhr\b|ausverkauft|premiere|karten|preis|kostet"
    r"|wie lange|dauer|regie|besetzung|wer spielt"
)


COUNT_Q = re.compile(r"\bwie\s?viele\b|\banzahl\b", re.I)
COUNT_EVENTS = re.compile(r"vorstellung|termin|aufführung|auffuehrung|veranstaltung|abende|mal\b", re.I)
COUNT_PRODUCTIONS = re.compile(r"\bstück|\bstuecke|produktion|inszenierung|premieren", re.I)
COUNT_EXCLUDE = re.compile(r"zuschauer|besucher|plätze|plaetze|sitzplätze|personen|menschen|schauspieler|mitwirkende|darsteller|einwohner|karten\b|euro\b")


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
        self._names_folded = [(_fold(norm), name) for norm, name in names]
        venues = set()
        for text in event_texts:
            found = re.search(r"Spielort: ([^\n]+)", text)
            if found:
                core = re.split(r"[,(]", found.group(1))[0].strip()
                if len(core) >= 8 and ":" not in core:
                    venues.add(core)
        self._venues = sorted(venues, key=lambda v: -len(v))

    # --- Teilregeln -------------------------------------------------------------
    def _fuzzy_houses(self, low: str) -> list:
        """Tippfehler im Hausnamen ("talia", "kampnaggel"): nur wenn sonst kein Haus erkannt wurde."""
        import difflib
        keys = {}
        for pattern, token in HOUSE_ALIASES.items():
            for key in re.findall(r"[a-zäöü]{5,}", pattern):
                if key in ("theater", "schauspiel"):
                    continue
                keys[key] = token
        found = []
        for word in re.findall(r"[a-zäöüß]{5,}", low):
            for key in difflib.get_close_matches(word, list(keys), n=1, cutoff=0.86):
                if key[0] == word[0]:
                    for _, name in self._house_patterns:
                        if keys[key] in name.lower() and name not in found:
                            found.append(name)
        return found

    def _production(self, text: str):
        """Gibt (Produktion, Fragetext ohne den Produktionsnamen) zurueck. Der Fragetext behaelt Satzzeichen."""
        padded = _norm(text)
        low = text.lower()
        for norm, name in self._names:
            if norm in padded:
                pattern = r"(?<![0-9a-zäöüß])" + r"[^0-9a-zäöüß]+".join(map(re.escape, norm.split())) + r"(?![0-9a-zäöüß])"
                return name, re.sub(pattern, " ", low)
        # Zweiter Versuch ohne Umlaute und Akzente, falls die Frage so getippt wurde (Dornroeschen).
        folded = _fold(padded)
        for norm_f, name in self._names_folded:
            if norm_f in folded:
                pattern = r"(?<![0-9a-z])" + r"[^0-9a-z]+".join(map(re.escape, norm_f.split())) + r"(?![0-9a-z])"
                return name, re.sub(pattern, " ", _fold(low))
        # Dritter Versuch: Tippfehler und Endungen ("zerbrochnen Krug"), nur fuer mehrwortige Namen, streng.
        tokens = re.findall(r"[0-9a-z]+", folded)
        for norm_f, name in self._names_folded:
            words = [w for w in norm_f.split() if True]
            if words and words[0] in ("der", "die", "das", "ein", "eine"):
                words = words[1:]
            if len(words) < 2 or len(" ".join(words)) < 10:
                continue
            size = len(words)
            target = " ".join(words)
            for i in range(len(tokens) - size + 1):
                window = tokens[i:i + size]
                if window[0][0] != words[0][0]:
                    continue
                if difflib.SequenceMatcher(None, " ".join(window), target).ratio() >= 0.93:
                    rest = tokens[:i] + tokens[i + size:]
                    return name, " ".join(rest)
        return None, low

    def _resolve(self, day, month, year):
        try:
            if year:
                return date(year, month, day)
            candidate = date(self.today.year, month, day)
            # Datum ohne Jahr, das erst kuerzlich (bis 30 Tage) vorbei ist, meint dieses Jahr, nicht das naechste.
            if candidate >= self.today or (self.today - candidate).days <= 30:
                return candidate
            return date(self.today.year + 1, month, day)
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
        days = re.search(r"n(?:ä|ae)chsten?\s+(\d{1,2})\s+tage", work)
        if days and 1 <= int(days.group(1)) <= 60:
            return today.isoformat(), (today + timedelta(days=int(days.group(1)) - 1)).isoformat(), True
        if "wochenende" in work or re.search(r"\bwe\b|\bw\.e\.", work):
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
        if re.search(r"\bweihnachten\b|weihnachtstag|weihnachtsfeiertag", work):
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
            "production": None, "status": None, "status_not": None, "kind": None, "on_tour": None, "limit": None,
            "date_from": None, "date_to": None, "date_explicit": False, "time_from": None, "time_to": None,
            "rule_needs_events": False, "no_data": None, "content_question": False, "count_question": None,
            "district": None, "no_house_district": None, "age_question": False, "zielgruppe": None,
        }
        for pattern, label in NOT_COVERED:
            found = re.search(pattern, low)
            if found and not any(v.lower() in low for v in self._venues):
                if label == "dieser Ort":
                    city = found.group(1)
                    label = {"muenchen": "München", "koeln": "Köln", "zuerich": "Zürich", "luebeck": "Lübeck", "duesseldorf": "Düsseldorf", "nuernberg": "Nürnberg", "muenster": "Münster"}.get(city, city.capitalize())
                result["not_covered"] = label
                return result
        production, low_wo_prod = self._production(question)
        result["production"] = production
        unknown_house = re.search(r"\bTheater (?:im|am|an der|in der|zum|zur) [A-ZÄÖÜ][\wäöüß]+", question)
        time_words = ("montag", "dienstag", "mittwoch", "donnerstag", "freitag", "samstag", "sonntag", "wochenende", "abend",
                      "vormittag", "nachmittag", "morgen", "mittag", "nacht", "januar", "februar", "märz", "april", "mai", "juni",
                      "juli", "august", "september", "oktober", "november", "dezember", "wochenende", "hamburg")
        if unknown_house and unknown_house.group(0).rsplit(" ", 1)[-1].lower() in time_words:
            unknown_house = None
        if unknown_house and not production and not any(pat.search(low) for pat, _ in self._house_patterns):
            result["not_covered"] = unknown_house.group(0)  # unbekanntes Haus ("Theater im Zimmer")
            return result
        houses = []
        for pattern, name in self._house_patterns:
            if pattern.search(low) and name not in houses:
                houses.append(name)
        if not houses:
            for pattern, label in EMPTY_DISTRICTS:
                if re.search(pattern, low):
                    result["no_house_district"] = label
                    return result
            for pattern, label, tokens in DISTRICTS:
                if re.search(pattern, low):
                    mapped = []
                    for token in tokens:
                        for _, name in self._house_patterns:
                            if token in name.lower() and name not in mapped:
                                mapped.append(name)
                    if mapped:
                        houses = mapped
                        result["district"] = label
                        break
        if not houses:
            houses = self._fuzzy_houses(low)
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
        if re.search(r"\b(nicht|kein|keine|keinen|ohne)\s+(mehr\s+|schon\s+|gleich\s+)?ausverkauft", low):
            result["status_not"] = "ausverkauft"  # Verneinung: alles ausser ausverkauft
        elif re.search(r"ausverkauft", low):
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
        relative_span = re.search(r"nächste[nrs]?\s+(?:\d{1,2}\s+)?(woche|monat|wochenende|jahr|tage)", low)
        if re.search(r"\bnächst\w*|\bnaechst\w*", low) and not relative_span:
            result["limit"] = 3
        words = r"wann|termin|spielt|spielen|läuft|laeuft|laufen|vorstellung|karten|karte|preis|kostet|kosten|spielplan|programm|aufführung|gastspiel|premiere|restkarten|ausverkauft|veranstaltung|zu sehen|gibt es|\bsehen\b|ansehen|anschauen|anzusehen|besuchen|hingehen|unternehmen|\blos\b|gezeigt|aufgeführt|aufgefuehrt|gespielt|gegeben|geboten|angeboten|stattfinden|findet\b.*\bstatt|zu erleben|\berleben\b|steht an|stehen an"
        # Ein Datum allein reicht nicht ("Wetter morgen"): es braucht Theaterbezug.
        result["rule_needs_events"] = bool(
            houses or result["venue"] or result["production"] and re.search(words, low)
            or result["status"] or result["status_not"] or result["kind"] or result["on_tour"] or re.search(words, low)
        )
        # Anfahrt und Parken stehen nirgends in den Daten (geprueft). Nur mit Hausbezug, damit
        # etwa "Spielt das Stueck in der U-Bahn?" nicht faelschlich greift.
        if NO_DATA_FOOD.search(low) and not result["production"] and (houses or result["venue"] or THEATRE_WORD.search(low) or DRINK_WORD.search(low)):
            result["no_data"] = "Restaurants und Essen"
        elif NO_DATA_ROUTE.search(low) and (houses or result["venue"] or THEATRE_WORD.search(low)):
            result["no_data"] = "Anfahrt und Parken"
        if AGE_Q.search(low) and (houses or result["venue"] or result["production"] or THEATRE_WORD.search(low)):
            result["age_question"] = True
        if result["date_explicit"] and THEATRE_WORD.search(low) and not result["rule_needs_events"]:
            result["rule_needs_events"] = True  # Datum + Theaterwort ("heute auf den Buehnen") ist eine Terminfrage
        if result["date_explicit"] and not result["rule_needs_events"] and DATE_ONLY.fullmatch(re.sub(r"[?!.,;:]+(?=\s|$)", "", low).strip()):
            result["rule_needs_events"] = True  # Nachricht besteht nur aus Datumswoertern ("Morgen?", "Am Samstag?")
        kids_q, youth_q = ZIEL_KINDER.search(low), ZIEL_JUGEND.search(low)
        if (kids_q or youth_q) and not result["production"] and not result["age_question"]:
            result["zielgruppe"] = "kinder_jugend" if kids_q and youth_q else "jugend" if youth_q else "kinder"
            result["rule_needs_events"] = True
            if not result["limit"] and not result["date_explicit"]:
                result["limit"] = 5  # ohne Zeitraum: die naechsten Termine
        # Zaehlfragen ("Wie viele Vorstellungen ..."): Python zaehlt, das Modell rechnet nie.
        if COUNT_Q.search(question) and not COUNT_EXCLUDE.search(low):
            if COUNT_EVENTS.search(low):
                result["count_question"] = "events"
            elif COUNT_PRODUCTIONS.search(low):
                result["count_question"] = "productions"
            if result["count_question"]:
                result["rule_needs_events"] = True
        # Inhaltsfragen (Handlung, Autor, Vorlage) brauchen Produktionsdokumente, keine Terminliste.
        if (
            CONTENT_Q.search(question) or CONTENT_PERSON.search(question)
        ) and not CONTENT_EXCLUDE.search(low) and not result["date_explicit"] \
                and not result["time_from"] and not result["time_to"] and not result["status"] and not result["status_not"] and not result["kind"]:
            result["content_question"] = True
            result["rule_needs_events"] = False
        return result


def _hm(hour: str, minute: str | None) -> str:
    return f"{int(hour):02d}:{int(minute or 0):02d}"


def _minus_minute(hm: str) -> str:
    total = int(hm[:2]) * 60 + int(hm[3:]) - 1
    return f"{total // 60:02d}:{total % 60:02d}"


ZIEL_JUGEND = re.compile(r"jugendstück|jugendtheater|jugendliche|\\bjugend\\b|teenager|\\bteens\\b", re.IGNORECASE)
ZIEL_KINDER = re.compile(
    r"kinderstück|kindertheater|kinderprogramm|kindervorstellung|für kinder|mit kindern|familienstück|familienvorstellung"
    r"|märchen|\bkids\b|\bkinder\b",
    re.IGNORECASE,
)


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
