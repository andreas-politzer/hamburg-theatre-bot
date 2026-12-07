import json
import math
import os
import re
import unicodedata

from llama_index.core import QueryBundle
from llama_index.core.retrievers import BaseRetriever
from llama_index.core.schema import NodeWithScore, TextNode

from src.config import (
    FILTER_LENIENT_PARSE,
    FILTER_PROMPT,
    FILTER_PROMPT_C,
    FILTER_PROMPT_C3,
    OUT_OF_SCOPE_MAX_SCORE,
    C2_FEATURES,
    FILTER_VARIANT,
    LLM_BACKEND,
    SIMILARITY_REFUSAL_THRESHOLD,
    FILTERED_EXTRA_VECTOR_HITS,
    MAX_FILTERED_EVENTS,
)


class TheaterRetriever(BaseRetriever):
    """Datumsfilter vor der Aehnlichkeitssuche.

    1. Das LLM uebersetzt die Frage in einen Filter (Datum, Produktion, Status ...).
    2. Termine werden deterministisch aus den Metadaten gewaehlt und sortiert.
    3. Ein Hinweisknoten sagt dem Modell, wie viele Termine es gibt (auch null).
    4. Wenige Aehnlichkeitstreffer kommen als Zusatzkontext dazu.
    """

    def __init__(self, vector_retriever, event_nodes, llm, today_iso: str, today_label: str, rules=None, production_nodes=None):
        super().__init__()
        self._vector = vector_retriever
        self._events = sorted(event_nodes, key=lambda n: (n.metadata["date"], n.metadata["time"]))
        self._names = sorted({n.metadata["production_name"] for n in self._events})
        self._houses = sorted({n.metadata["house"] for n in self._events})
        self._names_by_house = {
            house: sorted({n.metadata["production_name"] for n in self._events if n.metadata["house"] == house})
            for house in self._houses
        }
        self._prod_docs: dict[str, list] = {}
        for node in production_nodes or []:
            self._prod_docs.setdefault(node.metadata.get("production_name"), []).append(node)
        self._prod_text = {
            name: "\n".join(n.text for n in nodes).lower() for name, nodes in self._prod_docs.items() if name
        }
        from src.zielgruppe import zielgruppen

        self._zg = zielgruppen(self._prod_text)
        self._rules = rules  # RuleFilter (Variante C) oder None (Variante A)
        self._llm = llm
        self._today_iso = today_iso
        self._today_label = today_label
        self.last_filter: dict | None = None
        self.last_plan: dict | None = None

    def _extract_filter(self, question: str) -> dict:
        prompt = (
            FILTER_PROMPT.replace("@TODAY_LABEL@", self._today_label)
            .replace("@TODAY_ISO@", self._today_iso)
            .replace("@HOUSES@", "; ".join(self._houses))
            .replace("@NAMES@", "\n".join(f"- {h}: " + "; ".join(n) for h, n in self._names_by_house.items()))
            .replace("@QUESTION@", question)
        )
        try:
            raw = str(self._llm.complete(prompt)).strip()
            raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.M).strip()
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ValueError("kein JSON-Objekt")
        except Exception as error:  # im Zweifel reine Aehnlichkeitssuche
            return {"needs_events": False, "error": str(error)}
        if FILTER_LENIENT_PARSE:
            data = self._normalise(data)
        if data.get("production") not in self._names:
            data["production"] = None
        if data.get("house") not in self._houses:
            data["house"] = None
        return data

    @staticmethod
    def _normalise(data: dict) -> dict:
        """Macht aus Text-Werten echte Werte: "null" -> None, "true"/"false" -> bool, "3" -> 3.

        Kleine Modelle liefern oft {"on_tour": "false"}; als Text gilt das in Python
        als wahr und wuerde faelschlich filtern. Nur aktiv mit THEATERBOT_LENIENT=1.
        """
        clean = {}
        for key, value in data.items():
            if isinstance(value, str):
                low = value.strip().lower()
                if low in ("", "null", "none", "n/a"):
                    value = None
                elif low == "true":
                    value = True
                elif low == "false":
                    value = False
                elif key == "limit" and low.isdigit():
                    value = int(low)
            clean[key] = value
        return clean

    def _select(self, flt: dict) -> list:
        selected = []
        for node in self._events:
            meta = node.metadata
            if flt.get("date_from") and meta["date"] < flt["date_from"]:
                continue
            if flt.get("date_to") and meta["date"] > flt["date_to"]:
                continue
            if flt.get("house") and meta["house"] != flt["house"]:
                continue
            if flt.get("production") and meta["production_name"] != flt["production"]:
                continue
            if flt.get("status_not") and meta["status"] == flt["status_not"]:
                continue
            if flt.get("status") and meta["status"] != flt["status"]:
                continue
            if flt.get("kind") and meta["kind"] != flt["kind"]:
                continue
            if flt.get("on_tour") and not meta["is_on_tour"]:
                continue
            selected.append(node)
        return selected

    @staticmethod
    def _describe(flt: dict) -> str:
        labels = {
            "date_from": "ab",
            "date_to": "bis",
            "house": "Haus",
            "production": "Produktion",
            "status": "Kartenstatus",
            "kind": "Art",
            "on_tour": "nur Gastspiele",
        }
        parts = [f"{label} {flt[key]}" for key, label in labels.items() if flt.get(key)]
        return ", ".join(parts) or "ohne Einschraenkung"

    # ------------------------------------------------------------------ Variante C
    @staticmethod
    def _note(text: str) -> NodeWithScore:
        return NodeWithScore(node=TextNode(text="Hinweis zur Auswahl (intern, nicht erwaehnen): " + text), score=1.0)

    def _llm_assist(self, question: str, vector_nodes, rules: dict) -> dict:
        """Kleiner Zusatzaufruf: Terminbezug und Produktion aus kurzer Kandidatenliste. Darf nur ergaenzen."""
        candidates = []
        for node in vector_nodes:
            name = node.node.metadata.get("production_name")
            if name and name not in candidates:
                candidates.append(name)
        candidates = candidates[:6]
        prompt = (FILTER_PROMPT_C3 if FILTER_VARIANT == "c3" else FILTER_PROMPT_C).replace("@QUESTION@", question).replace(
            "@CANDIDATES@", "; ".join(candidates) or "keine"
        )
        schema = {
            "type": "object",
            "properties": {
                "in_scope": {"type": "boolean"},
                "needs_events": {"type": "boolean"},
                "production": {"type": ["string", "null"]},
            },
            "required": ["in_scope", "needs_events", "production"] if FILTER_VARIANT == "c3" else ["needs_events", "production"],
            "additionalProperties": False,
        }
        raw = None
        try:
            if LLM_BACKEND == "local":
                raw = str(
                    self._llm.complete(
                        prompt,
                        response_format={"type": "json_schema", "json_schema": {"name": "filter", "strict": True, "schema": schema}},
                    )
                )
            else:
                raw = str(self._llm.complete(prompt))
        except Exception:
            try:
                raw = str(self._llm.complete(prompt))
            except Exception as error:
                return {"error": str(error)}
        try:
            raw = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip()
            data = self._normalise(json.loads(raw))
            if not isinstance(data, dict):
                raise ValueError("kein JSON-Objekt")
        except Exception as error:
            return {"error": str(error), "raw": raw[:200] if raw else None}
        out = {"needs_events": data.get("needs_events") is True}
        if "in_scope" in data:
            out["in_scope"] = data.get("in_scope") is not False
        if data.get("production") in candidates and data.get("production") in self._names:
            out["production"] = data["production"]
        return out

    @staticmethod
    def _venue_of(node) -> str:
        found = re.search(r"Spielort: ([^\n]+)", node.text)
        return found.group(1).strip() if found else "keine Angabe"

    @staticmethod
    def _compact_line(node, full: bool) -> str:
        """Eine Zeile je Termin ohne IDs und Link-Wust; bei kurzen Listen mit Preisen und Link."""
        lines = node.text.split("\n")
        title = lines[0].split(": ", 1)[-1].strip() if lines else ""
        fields = {}
        for line in lines[1:]:
            key, _, value = line.partition(": ")
            fields.setdefault(key.strip(), value.strip())
        parts = [fields.get("Datum", node.metadata.get("date", "")), title, node.metadata["house"]]
        if fields.get("Spielort"):
            parts.append("Spielort: " + fields["Spielort"])
        if fields.get("Art"):
            parts.append("Art: " + fields["Art"])
        if fields.get("Gastspiel"):
            parts.append("Gastspiel: " + fields["Gastspiel"])
        parts.append("Kartenstatus: " + fields.get("Kartenstatus", "keine Angabe"))
        hint = fields.get("Hinweis")
        if hint and len(hint) <= 120:
            parts.append("Hinweis: " + hint)
        if full:
            for key in ("Preis ab", "Preise nach Platzgruppe", "Preise"):
                if fields.get(key):
                    parts.append(f"{key}: {fields[key]}")
            link = fields.get("Tickets") or fields.get("Quelle")
            if link:
                parts.append("Link: " + link)
        return "- " + " | ".join(parts)

    def _production_docs_all(self, production) -> list:
        return [NodeWithScore(node=n, score=1.0) for n in self._prod_docs.get(production, [])[:2]]

    def _production_docs(self, production, question: str) -> list:
        """Produktionsdokument gezielt in den Kontext (Besetzung, Regie, Dauer, Alter), ausser bei Terminfragen."""
        if not production or not self._prod_docs:
            return []
        if self._rules is not None and re.search(r"\bwann\b|termin|nächst|naechst|premiere|karten|preis|kostet", question.lower()):
            return []
        return [NodeWithScore(node=n, score=1.0) for n in self._prod_docs.get(production, [])[:2]]

    def _zg_names(self, zielgruppe: str) -> set:
        zg = getattr(self, "_zg", {})
        if zielgruppe == "kinder_jugend":
            return zg.get("kinder", set()) | zg.get("jugend", set())
        return zg.get(zielgruppe, set())

    def _select_c(self, flt: dict, with_dates: bool = True) -> list:
        selected = []
        for node in self._events:
            meta = node.metadata
            if with_dates:
                if flt.get("date_from") and meta["date"] < flt["date_from"]:
                    continue
                if flt.get("date_to") and meta["date"] > flt["date_to"]:
                    continue
            if flt.get("houses") and meta["house"] not in flt["houses"]:
                continue
            if flt.get("venue") and ("spielort: " + flt["venue"].lower()) not in node.text.lower():
                continue
            if flt.get("production") and meta["production_name"] != flt["production"]:
                continue
            if flt.get("zielgruppe") and meta["production_name"] not in self._zg_names(flt["zielgruppe"]):
                continue
            if flt.get("status_not") and meta["status"] == flt["status_not"]:
                continue
            if flt.get("status") and meta["status"] != flt["status"]:
                continue
            if flt.get("kind") and meta["kind"] != flt["kind"]:
                continue
            if flt.get("on_tour") and not meta["is_on_tour"]:
                continue
            if flt.get("time_from") and (not meta.get("time") or meta["time"] < flt["time_from"]):
                continue
            if flt.get("time_to") and (not meta.get("time") or meta["time"] > flt["time_to"]):
                continue
            selected.append(node)
        return selected

    def plan_for_rules(self, rules: dict, production=None) -> dict:
        """Terminliste fuer fertige Regeln (angenommenes Angebot). Gleiche Auswahl und Kappung wie die normale Suche."""
        selected = self._select_c({**rules, "production": production})
        cap = min(rules.get("limit") or MAX_FILTERED_EVENTS, MAX_FILTERED_EVENTS)
        shown = selected[:cap]
        self.last_filter = {
            "variant": FILTER_VARIANT.upper(), **rules, "production": production,
            "needs_events": True, "selected": len(selected),
        }
        self.last_plan = {
            "kind": "events", "shown": shown, "total": len(selected), "complete": len(selected) <= len(shown),
            "limited": bool(rules.get("limit")), "rules": rules,
        }
        return self.last_plan

    LEX_TRIGGER = re.compile(
        r"(?i:\bwer (spielt|verkörpert|verkoerpert|ist|singt|tanzt|tritt)\b|\brolle\b|\bfigur\b"
        r"|\b(autor|dramatiker|schriftsteller)\b)"
        r"|(?i:\b(stücke|stuecke|inszenierungen|werke|stück|werk)\b.*\b(von|nach)\b)\s+[A-ZÄÖÜ]"
    )
    LEX_STOP = set(
        "wer was welche welcher welches wann wie wo worum gibt spielt spielen läuft laufen stücke stück "
        "inszenierung inszenierungen werke werk hamburg hamburger theater theatern kann könnte ich mir uns bitte "
        "es in im am den der die das ein eine einen einem von mit und oder auch noch mal gerne rolle figur "
        "autor autorin dramatiker schriftsteller verkörpert singt tanzt tritt".split()
    )

    def _lexical_hits(self, question: str, rules: dict) -> list:
        """Stichwortsuche in den Produktionsunterlagen fuer Eigennamen (Autor, Rolle, Person).

        Die Aehnlichkeitssuche findet 'Shakespeare' oder 'Lady Milford' nicht verlaesslich.
        Nur bei Frageformen, die nach einer Person, Rolle oder einem Autor fragen.
        """
        if not self._prod_text or not self.LEX_TRIGGER.search(question):
            return []
        if rules["production"] or rules["status"] or rules["kind"] or rules["on_tour"] \
                or rules["date_explicit"] or rules.get("time_from") or rules.get("time_to") or rules.get("zielgruppe"):
            return []
        known = {w for h in self._houses for w in re.findall(r"[a-zäöüß]+", h.lower())}
        phrases, current, last_end = [], [], -1
        for match in re.finditer(r"[A-ZÄÖÜ][\wäöüß\-]+", question):
            low = match.group(0).lower()
            adjacent = last_end >= 0 and question[last_end:match.start()].strip() == ""
            if low in self.LEX_STOP or low in known or len(low) < 4:
                if current:
                    phrases.append(current)
                    current = []
                last_end = -1
                continue
            if current and not adjacent:
                phrases.append(current)
                current = []
            current.append(low)
            last_end = match.end()
        if current:
            phrases.append(current)
        hits: dict = {}
        for phrase in phrases:
            joined = " ".join(phrase)
            candidates = [joined] if len(phrase) > 1 else []
            candidates += phrase
            for term in candidates:
                found = [n for n, text in self._prod_text.items() if term in text]
                if 0 < len(found) <= 4:
                    for name in found:
                        hits[name] = hits.get(name, 0) + (2 if " " in term else 1)
                    break
        ranked = sorted(hits, key=lambda n: -hits[n])
        return ranked[:4]

    LEXICAL_MODE = os.getenv("THEATERBOT_LEXICAL", "bm25").lower()  # "bm25" (neu) oder "pattern" (alt)
    BM25_K1, BM25_B = 1.5, 0.75
    BM25_STOP = set(
        "nächste nächsten nächster nächstes naechste naechsten heute morgen übermorgen gestern jetzt aktuell "
        "aktuelle aktuellen spielplan vorstellung vorstellungen termin termine gibt gibts etwas welches welchen "
        "wieviel viele lang dauert dauer jemand wissen sagen kannst kann könnte hallo danke bitte".split()
    )

    @staticmethod
    def _fold(text: str) -> str:
        """Umlaute und Akzente vereinheitlichen (ü=ue, é=e), damit Schreibweisen ohne Sonderzeichen treffen."""
        text = text.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
        return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))

    def _bm25_index(self):
        """Kleiner BM25-Index ueber die Produktionsunterlagen (ohne Zusatzpaket), einmal gebaut."""
        if getattr(self, "_bm25", None) is None:
            docs = {n: re.findall(r"[0-9a-z]+", self._fold(t)) for n, t in self._prod_text.items()}
            df: dict = {}
            for toks in docs.values():
                for w in set(toks):
                    df[w] = df.get(w, 0) + 1
            tf = {n: {} for n in docs}
            for n, toks in docs.items():
                for w in toks:
                    tf[n][w] = tf[n].get(w, 0) + 1
            avg = (sum(len(t) for t in docs.values()) / len(docs)) if docs else 1.0
            self._bm25 = {"tf": tf, "df": df, "len": {n: len(t) for n, t in docs.items()}, "avg": avg, "n": len(docs)}
        return self._bm25

    def _bm25_hits(self, question: str, rules: dict) -> list:
        """Stichwortsuche per BM25 ohne Muster-Liste: jede Frage mit seltenen Woertern darf treffen.

        Nur Woerter, die in 1-4 Produktionen vorkommen, zaehlen als Suchbegriffe.
        Gleiche Schutzbedingungen wie die alte Suche (keine harten Filter in der Frage).
        """
        if not self._prod_text:
            return []
        if rules["production"] or rules["status"] or rules["kind"] or rules["on_tour"] \
                or rules["date_explicit"] or rules.get("time_from") or rules.get("time_to") or rules.get("zielgruppe"):
            return []
        # Stadtteil in der Frage ("Roter Baum", "Grindelviertel"): seine Woerter sind kein Eigenname fuer die Stichwortsuche.
        if rules.get("district") and not self.LEX_TRIGGER.search(question):
            return []
        idx = self._bm25_index()
        stop = {self._fold(w) for w in (*self.LEX_STOP, *self.BM25_STOP)}
        known = {self._fold(w) for h in self._houses for w in re.findall(r"[a-zäöüß]+", h.lower())}
        terms = []
        for raw in re.findall(r"[0-9A-Za-zÄÖÜäöüßÉéÈèÀàÂâÊêÎîÔôÛûÇç]+", question):
            w = self._fold(raw)
            if len(w) < 4 or w in stop or w in known or w.isdigit():
                continue
            if not raw[0].isupper() and len(w) < 6:
                continue  # kurze kleingeschriebene Woerter ("essen") sind selten Eigennamen
            if 1 <= idx["df"].get(w, 0) <= 4:
                terms.append(w)
        if not terms:
            return []
        scores = {}
        for name, tfs in idx["tf"].items():
            norm = 1 - self.BM25_B + self.BM25_B * idx["len"][name] / idx["avg"]
            total = 0.0
            for w in set(terms):
                f = tfs.get(w, 0)
                if not f:
                    continue
                d = idx["df"][w]
                idf = math.log(1 + (idx["n"] - d + 0.5) / (d + 0.5))
                total += idf * f * (self.BM25_K1 + 1) / (f + self.BM25_K1 * norm)
            if total:
                scores[name] = total
        if not scores:
            return []
        ranked = sorted(scores, key=lambda n: -scores[n])
        if len(set(terms)) == 1:
            return ranked[:4]  # ein einziger seltener Begriff: alle Produktionen mit diesem Begriff
        top = scores[ranked[0]]
        return [n for n in ranked if scores[n] >= 0.35 * top][:4]

    def _retrieve_c(self, query_bundle: QueryBundle) -> list[NodeWithScore]:
        question = query_bundle.query_str
        self.last_plan = None
        rules = self._rules.parse(question)
        self.last_filter = {"variant": FILTER_VARIANT.upper(), **rules}
        if rules["not_covered"]:
            self.last_plan = {"kind": "not_covered", "label": rules["not_covered"], "houses": list(self._houses)}
            return [
                self._note(
                    f"{rules['not_covered']} gehoert nicht zu den erfassten Haeusern, dazu liegen keine Daten vor. "
                    f"Erfasst sind nur diese {len(self._houses)} Haeuser: " + "; ".join(self._houses) + ". "
                    "Keine Termine fuer das angefragte Haus nennen."
                )
            ]
        if rules.get("no_house_district"):
            self.last_plan = {"kind": "no_house", "label": rules["no_house_district"], "houses": list(self._houses)}
            return [self._note(f"In {rules['no_house_district']} liegt keines der erfassten Haeuser. Keine Termine nennen.")]
        from src.houses import is_house_info_question, render_district_houses, render_house_where
        info_kind = is_house_info_question(question.lower())
        if info_kind and not rules.get("production") and not rules.get("zielgruppe"):
            text = None
            if info_kind == "where" and rules.get("houses") and not rules.get("district"):
                text = render_house_where(rules["houses"])
            elif info_kind == "which" and rules.get("district"):
                text = render_district_houses(rules["district"], rules["houses"])
            if text:
                self.last_plan = {"kind": "house_info", "text": text, "houses": list(self._houses)}
                return [self._note(text)]
        if rules.get("age_question") and rules.get("production") and self._prod_docs:
            from src.rules import AGE_IN_TEXT
            docs = self._prod_docs.get(rules["production"], [])[:2]
            if docs and not any(AGE_IN_TEXT.search(d.text) for d in docs):
                self.last_plan = {"kind": "no_data", "label": "Altersangaben zu dieser Produktion", "houses": list(self._houses)}
                return [self._note("Zu dieser Produktion steht keine Altersangabe in den Daten. Nichts erfinden.")]
        if rules["past"]:
            self.last_plan = {"kind": "past", "date_from": rules["date_from"], "earliest": self._rules.earliest}
            return [
                self._note(
                    f"Der Datenstand beginnt am {self._rules.earliest}. Zu frueheren Terminen "
                    f"(angefragt: {rules['date_from']}) gibt es keine Daten. Keine Termine nennen."
                )
            ]
        if rules["no_data"]:
            self.last_plan = {"kind": "no_data", "label": rules["no_data"], "houses": list(self._houses)}
            return [self._note(f"Zu {rules['no_data']} liegen keine Daten vor. Nichts erfinden.")]
        vector_nodes = self._vector.retrieve(query_bundle)
        needs = rules["rule_needs_events"]
        production = rules["production"]
        lex_names: list = []
        # Autor-/Rollen-/Personenfragen ("Was habt ihr von Brecht?"): Die Stichwortsuche entscheidet vor dem Modell,
        # damit der Weg der Antwort nicht davon abhaengt, was das gewaehlte Modell im Hilfsaufruf meldet.
        pre_lex: list = []
        if not production:
            pre_lex = (
                self._bm25_hits(question, rules) if self.LEXICAL_MODE == "bm25"
                else self._lexical_hits(question, rules)
            )
        if (not needs or not production) and not pre_lex:
            assist = self._llm_assist(question, vector_nodes, rules)
            self.last_filter["llm"] = assist
            llm_needs = assist.get("needs_events", False)
            if FILTER_VARIANT == "c3":
                # Das Modell darf Terminlisten nur anschalten, wenn eine Produktion im Spiel ist.
                llm_needs = llm_needs and bool(production or assist.get("production"))
            needs = needs or llm_needs
            # Produktion vom Modell nur, wenn die Regeln sonst nichts gefunden haben und der Name
            # wirklich in der Frage vorkommt. Sonst verengt eine falsche Wahl die Auswahl zu stark.
            hard = (
                rules["houses"] or rules["venue"] or rules["status"] or rules["kind"]
                or rules["on_tour"] or rules["date_explicit"]
            )
            candidate = assist.get("production")
            if not production and candidate and not hard:
                words = [w for w in re.findall(r"[0-9a-zäöüß]+", candidate.lower()) if len(w) >= 4]
                if any(w in question.lower() for w in words):
                    production = candidate
        if not production:
            # Eigennamen (Autor, Rolle, Person), die die Aehnlichkeitssuche nicht findet: Stichwortsuche.
            lex_names = pre_lex
            self.last_filter["lexical"] = lex_names
            if lex_names:
                needs = False
                rules = {**rules, "content_question": True}
        if rules.get("content_question"):
            needs = False  # Inhaltsfrage: Produktionsdokumente statt Terminliste
        self.last_filter["needs_events"] = needs
        self.last_filter["production"] = production
        top = max((n.score or 0 for n in vector_nodes), default=0.0)
        self.last_filter["top_score"] = round(top, 3)
        if not needs:
            signals = (
                rules["houses"] or rules["venue"] or rules["status"] or rules["kind"] or rules["on_tour"]
            )
            in_scope = (self.last_filter.get("llm") or {}).get("in_scope", True)
            if FILTER_VARIANT == "c3" and not production and not signals and not in_scope and top < OUT_OF_SCOPE_MAX_SCORE:
                self.last_plan = {"kind": "out_of_scope", "houses": list(self._houses)}
                return [self._note("Die Frage hat nichts mit den Hamburger Spielplaenen zu tun. Nicht beantworten, nur auf den Themenbereich hinweisen.")]
            if SIMILARITY_REFUSAL_THRESHOLD and top < SIMILARITY_REFUSAL_THRESHOLD and not production:
                return [self._note("Zu dieser Frage liegen keine passenden Spielplandaten vor. Sie hat nichts mit den Hamburger Spielplaenen zu tun.")]
            if C2_FEATURES:
                docs = self._production_docs(production, question)
                doc_ids = {d.node.node_id for d in docs}
                result = docs + [n for n in vector_nodes if n.node.node_id not in doc_ids][:8]
                if lex_names:
                    lex_docs = []
                    for name in lex_names[:3]:
                        lex_docs.extend(NodeWithScore(node=n, score=1.0) for n in self._prod_docs.get(name, [])[:2])
                    lex_ids = {d.node.node_id for d in lex_docs}
                    houses_of = {
                        name: (self._prod_docs[name][0].metadata.get("house") or "").replace(" (Hamburg)", "")
                        for name in lex_names if self._prod_docs.get(name)
                    }
                    listing = "; ".join(f"{name} ({houses_of.get(name, '')})" for name in lex_names)
                    note = self._note(
                        "Hinweis zur Auswahl: In den Produktionsunterlagen kommt der gesuchte Name in diesen Produktionen vor: "
                        + listing + ". Beantworte die Frage nur aus diesen Unterlagen, nenne nichts, was dort nicht steht. "
                        "Behaupte nie, es gaebe keine Termine. Nenne keine Termine, biete sie hoechstens am Ende an."
                    )
                    return [note] + lex_docs + [n for n in vector_nodes if n.node.node_id not in lex_ids][:4]
                if rules.get("content_question"):
                    # Ohne Terminliste behaupten Modelle sonst "keine Termine in den Daten".
                    result = [self._note(
                        "Hinweis zur Auswahl: Das ist eine Inhaltsfrage. Zu den Stuecken gibt es in den Daten Termine, "
                        "sie sind hier nur nicht aufgelistet. Behaupte nie, es gaebe keine Termine. Nenne keine Termine "
                        "und keine Spieltage, biete sie hoechstens am Ende an."
                    )] + result
                return result
            return vector_nodes

        flt = {**rules, "production": production}
        selected = self._select_c(flt)
        total = len(selected)
        cap = rules["limit"] if rules["limit"] else MAX_FILTERED_EVENTS
        cap = min(cap, MAX_FILTERED_EVENTS)
        # C2: Wer nach "der naechsten Vorstellung" (Einzahl) fragt, bekommt nur diesen einen Termin gezeigt.
        # Das verhindert, dass ein kleines Modell aus drei Zeilen den falschen waehlt.
        if C2_FEATURES and rules["limit"] and re.search(
            r"nächste[nrs]?\s+(vorstellung|termin|aufführung|veranstaltung)\b|als nächstes|nächstes mal", question.lower()
        ):
            cap = 1
        if rules.get("count_question") and total:
            kinds: dict = {}
            for n in selected:
                match = re.search(r"Art: ([^\n]+)", n.text)
                label = match.group(1).strip() if match else "keine Angabe"
                kinds[label] = kinds.get(label, 0) + 1
            names = {n.metadata["production_name"] for n in selected}
            self.last_filter["selected"] = total
            self.last_plan = {
                "kind": "count", "total": total, "productions": len(names), "kinds": kinds,
                "what": rules["count_question"], "rules": rules, "production": production,
            }
            amount = len(names) if rules["count_question"] == "productions" else total
            unit = "verschiedene Produktionen" if rules["count_question"] == "productions" else "Termine"
            return [self._note(
                f"Zaehlfrage. Im Datenstand gibt es fuer diese Auswahl genau {amount} {unit} "
                f"({total} Termine, {len(names)} Produktionen). Nenne genau diese Zahl und rechne nie selbst."
            )]
        shown = selected[:cap]
        self.last_filter["selected"] = total
        self.last_plan = {"kind": "events", "shown": shown, "total": total, "complete": total <= len(shown), "limited": bool(rules["limit"]), "rules": rules}
        scope = "; ".join(rules["houses"]) if rules["houses"] else (
            f"Spielort {rules['venue']}" if rules["venue"] else f"allen {len(self._houses)} erfassten Haeusern"
        )
        criteria = []
        if rules["date_explicit"]:
            criteria.append(f"Datum {rules['date_from']}" + (f" bis {rules['date_to']}" if rules["date_to"] and rules["date_to"] != rules["date_from"] else ""))
        else:
            criteria.append(f"ab {rules['date_from']} (heutiger Stand)")
        for key, label in (("production", "Produktion"), ("status", "Kartenstatus"), ("kind", "Art")):
            if flt.get(key):
                criteria.append(f"{label} {flt[key]}")
        if rules["on_tour"]:
            criteria.append("nur Gastspiele")
        if rules.get("time_from") or rules.get("time_to"):
            criteria.append(f"Uhrzeit {rules.get('time_from') or '00:00'} bis {rules.get('time_to') or '23:59'}")
        description = f"Suche in {scope}, " + ", ".join(criteria)
        if not shown:
            later = [n for n in self._select_c(flt, with_dates=False) if n.metadata["date"] > (rules["date_to"] or rules["date_from"])][:3]
            text = f"{description}. Treffer: keiner. Das ist ein sicheres Ergebnis: Im Datenstand ist dafuer kein Termin eingetragen, es wurde alles Erfasste durchsucht."
            if later:
                text += " Naechste eingetragene Termine dieser Auswahl danach: " + "; ".join(
                    f"{n.metadata['date']} {n.metadata['time']} {n.metadata['production_name']} ({n.metadata['house']}, Spielort: {self._venue_of(n)})" for n in later
                ) + "."
            elif production and rules["houses"]:
                others = sorted({h for h, names in self._names_by_house.items() if production in names})
                if others:
                    text += f" Die Produktion {production} ist nur in diesen Haeusern eingetragen: " + "; ".join(others) + "."
            note = self._note(text)
            today_iso = self._rules.today.isoformat()
            other_events = []
            if production and rules["houses"]:
                other_events = [
                    n for n in self._events
                    if n.metadata["production_name"] == production and n.metadata["house"] not in rules["houses"]
                    and n.metadata["date"] >= today_iso
                ][:3]
            self.last_plan = {"kind": "empty", "shown": [], "rules": rules, "production": production, "later": later, "other_events": other_events}
        elif total > len(shown):
            note = self._note(f"{description}. Treffer: {total}, chronologisch sortiert. Gezeigt {'wird nur der naechste Termin' if len(shown) == 1 else f'werden die ersten {len(shown)}'}; weitere folgen spaeter, die Liste ist nicht vollstaendig dargestellt.")
        else:
            note = self._note(f"{description}. Treffer: genau {total}, chronologisch sortiert. Die Liste ist vollstaendig.")
        shown_ids = {n.node_id for n in shown}
        extras = [n for n in vector_nodes if n.node.node_id not in shown_ids][:FILTERED_EXTRA_VECTOR_HITS]
        # Reine Listenfragen (Datum, Status, Art, Gastspiel, Haus ohne Produktion): Zusatztreffer
        # verleiten dazu, fremde Termine in die Liste zu mischen. Bei Produktionsfragen bleiben sie.
        list_question = (
            rules["date_explicit"] or rules["status"] or rules["kind"] or rules["on_tour"]
            or rules["houses"] or rules["venue"] or rules.get("time_from") or rules.get("time_to")
        ) and not flt.get("production") and total <= cap
        if list_question:
            extras = []
        if C2_FEATURES:
            docs = self._production_docs(flt.get("production"), question)
            doc_ids = {d.node.node_id for d in docs}
            extras = [n for n in extras if n.node.node_id not in doc_ids]
            if not shown:
                return [note] + docs + extras
            full = len(shown) <= 5
            listing = "Terminliste (vollstaendig, chronologisch; alle Zeilen uebernehmen):\n" + "\n".join(
                self._compact_line(n, full) for n in shown
            )
            return [note, NodeWithScore(node=TextNode(text=listing), score=1.0)] + docs + extras
        return [note] + [NodeWithScore(node=n, score=1.0) for n in shown] + extras

    def _retrieve(self, query_bundle: QueryBundle) -> list[NodeWithScore]:
        if self._rules is not None:
            return self._retrieve_c(query_bundle)
        flt = self._extract_filter(query_bundle.query_str)
        self.last_filter = flt
        vector_nodes = self._vector.retrieve(query_bundle)
        if not flt.get("needs_events"):
            return vector_nodes

        selected = self._select(flt)
        total = len(selected)
        cap = flt["limit"] if isinstance(flt.get("limit"), int) and flt["limit"] > 0 else MAX_FILTERED_EVENTS
        cap = min(cap, MAX_FILTERED_EVENTS)
        shown = selected[:cap]
        description = self._describe(flt)
        if not shown:
            note = (
                f"Filterergebnis: Fuer die Auswahl ({description}) ist im Datenstand kein Termin "
                "eingetragen."
            )
        elif total > len(shown):
            note = (
                f"Filterergebnis: {total} Termine fuer die Auswahl ({description}), chronologisch "
                f"sortiert. Gezeigt werden nur die ersten {len(shown)}."
            )
        else:
            note = (
                f"Filterergebnis: Genau {total} Termine fuer die Auswahl ({description}), "
                "chronologisch sortiert. Die Liste ist vollstaendig."
            )
        shown_ids = {n.node_id for n in shown}
        extras = [n for n in vector_nodes if n.node.node_id not in shown_ids][:FILTERED_EXTRA_VECTOR_HITS]
        nodes = [NodeWithScore(node=TextNode(text=note), score=1.0)]
        nodes += [NodeWithScore(node=n, score=1.0) for n in shown]
        return nodes + extras
