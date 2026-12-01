import json
import re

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
        if rules["past"]:
            self.last_plan = {"kind": "past", "date_from": rules["date_from"], "earliest": self._rules.earliest}
            return [
                self._note(
                    f"Der Datenstand beginnt am {self._rules.earliest}. Zu frueheren Terminen "
                    f"(angefragt: {rules['date_from']}) gibt es keine Daten. Keine Termine nennen."
                )
            ]
        vector_nodes = self._vector.retrieve(query_bundle)
        needs = rules["rule_needs_events"]
        production = rules["production"]
        if not needs or not production:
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
                return docs + [n for n in vector_nodes if n.node.node_id not in doc_ids][:8]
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
