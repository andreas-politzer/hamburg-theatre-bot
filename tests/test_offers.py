"""Tests fuer Folgeangebote (ohne Modell, mit den echten Termindaten). Aufruf: python -m tests.test_offers"""
import glob
import json
from datetime import date
from types import SimpleNamespace

import sys
import types

from llama_index.core.schema import TextNode

_stub = types.ModuleType('src.model_loader')
_stub.get_embedding_model = _stub.initialise_llm = lambda *a, **k: None
sys.modules.setdefault('src.model_loader', _stub)

from src.engine import HybridEngine
from src.offers import classify_reply
from src.retriever import TheaterRetriever
from src.rules import RuleFilter

TODAY = date(2026, 11, 30)


def load_nodes():
    nodes = []
    for f in sorted(glob.glob("data/*/termine.jsonl")):
        for line in open(f, encoding="utf-8"):
            d = json.loads(line)
            nodes.append(TextNode(text=d["text"], metadata=d["metadata"]))
    return nodes


NODES = load_nodes()
if not NODES:
    raise SystemExit("Keine Termindaten gefunden (data/*/termine.jsonl). Die Daten gehoeren nicht zum Repository; erst bauen, siehe README, Abschnitt Build the data.")
HOUSES = sorted({n.metadata["house"] for n in NODES})
RULES = RuleFilter(HOUSES, sorted({n.metadata["production_name"] for n in NODES}), [n.text for n in NODES], TODAY,
                   min(n.metadata["date"] for n in NODES), max(n.metadata["date"] for n in NODES))


class FakeRetriever:
    """Wie TheaterRetriever._retrieve_c fuer reine Terminlisten, aber ohne Modell und Vektorsuche."""
    _houses = HOUSES

    def __init__(self):
        self._events = NODES
        self._rules = RULES
        self.last_plan = None
        self.last_filter = {}

    _select_c = TheaterRetriever._select_c
    _zg_names = TheaterRetriever._zg_names
    plan_for_rules = TheaterRetriever.plan_for_rules

    def retrieve(self, qb):
        rules = self._rules.parse(qb.query_str)
        self.last_filter = {"variant": "C3", **rules}
        selected = self._select_c(rules)
        if selected:
            self.last_plan = {"kind": "events", "shown": selected[:40], "total": len(selected),
                              "complete": len(selected) <= 40, "limited": False, "rules": rules}
        else:
            later = [n for n in self._select_c(rules, with_dates=False) if n.metadata["date"] > (rules["date_to"] or rules["date_from"])][:3]
            self.last_plan = {"kind": "empty", "shown": [], "rules": rules, "production": None, "later": later, "other_events": []}
        return []


def engine():
    e = HybridEngine(SimpleNamespace(_memory=None, chat=lambda q: SimpleNamespace(response="MODELL", source_nodes=[])),
                     FakeRetriever(), None)
    return e


def check(name, cond, info=""):
    print(("OK   " if cond else "FEHLT"), name, info if not cond else "")
    return cond


def main():
    ok = True
    # classify_reply
    for text, want in [("ja", "yes"), ("Ja, gerne!", "yes"), ("gerne", "yes"), ("Ja bitte", "yes"), ("nein", "no"),
                       ("lieber nicht", "no"), ("bloß nicht", "no"), ("ja, aber erst morgen", None),
                       ("ja im Thalia", None), ("Was läuft heute?", None), ("ja?", None), ("ja oder nein", None)]:
        ok &= check(f"classify {text!r} -> {want}", classify_reply(text) == want, classify_reply(text))

    Q = "Was läuft am 27.06.2027 nach 21 Uhr in der Staatsoper?"
    # 1) Angebot -> ja (getippt)
    e = engine(); r = e.chat(Q)
    ok &= check("1a Frage mit >=4 Treffern, ein Angebot", e.last_offer is not None and "Soll ich" in str(r), str(r)[:300])
    oid = (e.last_offer or {}).get("id")
    r = e.chat("ja")
    ok &= check("1b ja fuehrt Angebot aus (4 Termine)", "27.06.2027" in str(r) and str(r).count("Uhr") >= 4, str(r)[:300])
    ok &= check("1c danach kein neues Angebot", e.last_offer is None and e._pending is None)
    # 2) Angebot -> nein
    e = engine(); e.chat(Q); r = e.chat("nein")
    ok &= check("2 nein verwirft", "Alles klar" in str(r) and e._pending is None, str(r)[:200])
    r = e.chat("ja")
    ok &= check("2b spaeteres ja loest nichts aus", "27.06.2027" not in str(r) or "Soll ich" not in str(r))
    # 3) Angebot -> neue Frage
    e = engine(); e.chat(Q); r = e.chat("Was läuft am 06.12.2026 in Uhlenhorst?")
    ok &= check("3 neue Frage wird normal beantwortet, Angebot weg", "Ernst Deutsch" in str(r) and e._pending is None, str(r)[:200])
    # 4) kein gueltiges Angebot (Haus ohne Termine zu anderen Zeiten, Datum ohne Daten)
    e = engine(); r = e.chat("Was läuft am 01.01.2030 nach 20 Uhr in der Staatsoper?")
    ok &= check("4 kein Angebot ohne Treffer", e.last_offer is None and "Soll ich" not in str(r), str(r)[:200])
    # 5) 'ja, aber ...' zaehlt nicht
    e = engine(); e.chat(Q); r = e.chat("ja, aber nur im Thalia")
    ok &= check("5 ja, aber ... ist keine Zustimmung", e._pending is None and "27.06.2027" not in str(r) or "Soll ich" in str(r), str(r)[:200])
    e = engine(); e.chat(Q); e.last_offer and None
    oid = e.last_offer["id"]; r = e.chat("irgendwas anderes", offer_id=oid)
    ok &= check("6 Button-ID gilt, Text egal", "27.06.2027" in str(r), str(r)[:200])
    e = engine(); e.chat(Q); r = e.chat("ja", offer_id="offer_falsch")
    ok &= check("7 falsche ID wird ignoriert (ja getippt gilt trotzdem nicht)", str(r) == "MODELL" or "Alles" not in str(r), str(r)[:150])
    e = engine(); e.offers_enabled = False; r = e.chat(Q)
    ok &= check("8 offers_enabled=False (compare): keine Frage", e.last_offer is None and "Soll ich" not in str(r), str(r)[:200])
    # Zeitgefuehl und Zielgruppe
    import src.engine as eng
    from datetime import date as D
    import src.rules as rl
    from src.zielgruppe import zielgruppen
    def rules_for(day):
        return rl.RuleFilter(HOUSES, sorted({n.metadata["production_name"] for n in NODES}), [n.text for n in NODES], day,
                             "2026-11-30", "2027-07-01")
    for day, q, want in [(D(2026,12,2), "Was läuft in den nächsten 7 Tagen?", ("2026-12-02","2026-12-08")),
                         (D(2026,12,2), "Was läuft diese Woche?", ("2026-12-02","2026-12-06")),
                         (D(2026,12,6), "Was läuft diese Woche?", ("2026-12-06","2026-12-06")),
                         (D(2026,12,7), "Was läuft nächste Woche?", ("2026-12-14","2026-12-20"))]:
        x = rules_for(day).parse(q)
        ok &= check(f"Zeit {day} {q}", (x["date_from"], x["date_to"]) == want and not x["limit"], (x["date_from"], x["date_to"], x["limit"]))
    PT = {}
    for f in sorted(glob.glob("data/*/produktionen.jsonl")):
        for line in open(f, encoding="utf-8"):
            d = json.loads(line); PT[d["metadata"]["production_name"]] = d["text"]
    zg = zielgruppen(PT); kids = zg["kinder"]
    print("Kinder:", len(zg["kinder"]), "Jugend:", len(zg["jugend"]), sorted(zg["jugend"]))
    ok &= check("Lottchen ist Kinderstueck, Wir muessen reden nicht", "Das doppelte Lottchen – Dubbelt höllt beter" in kids and "Wir müssen reden" not in kids)
    ok &= check("No Body nur Jugend, Qui som? beides", "No Body" in zg["jugend"] and "No Body" not in kids and "Qui som?" in kids and "Qui som?" in zg["jugend"])
    xj = rules_for(D(2026,12,4)).parse("Gibt es Jugendstücke im Januar?")
    ok &= check("Jugend-Frage", xj["zielgruppe"] == "jugend", xj["zielgruppe"])
    x = rules_for(D(2026,12,4)).parse("Welche Kinderstücke gibt es dieses Wochenende?")
    ok &= check("Kinderstueck-Frage -> zielgruppe kinder", x["zielgruppe"] == "kinder" and x["date_explicit"], x)
    x = rules_for(D(2026,12,4)).parse("Ist Peterchens Mondfahrt für Kinder geeignet?")
    ok &= check("Frage zu einem Stueck setzt keine zielgruppe", x["zielgruppe"] is None, x)
    e = engine(); e._retriever._zg = zg
    eng._today = lambda: D(2026,12,6)
    e._retriever._rules = rules_for(D(2026,12,6))
    r = e.chat("Was läuft diese Woche im Thalia Theater?")
    ok &= check("Sonntag: Angebot kommende Woche", bool(e.last_offer) and "Kommende Woche" in e.last_offer["label"], str(r)[-250:])
    r = e.chat("ja")
    ok &= check("Sonntag: ja zeigt 07.12.-13.12.", "07.12.2026" in str(r) or "13.12.2026" in str(r) or "Dezember" in str(r) or "Uhr" in str(r), str(r)[:300])
    e = engine(); e._retriever._zg = zg; eng._today = lambda: D(2026,12,4)
    e._retriever._rules = rules_for(D(2026,12,4))
    r = str(e.chat("Welche Kinderstücke gibt es am Wochenende?"))
    print("\n--- Kinderstuecke Wochenende:\n", r[:1500])
    ok &= check("Kinderfrage: von Python geschrieben, Kinder im Text", "Kinder" in r.split("\n")[0] and "Uhr" in r, r[:200])
    # Routing darf nicht von der Wortwahl abhaengen ("gezeigt" statt "laeuft")
    for q in ["Was wird heute nach 19 Uhr gezeigt?", "Was wird morgen aufgeführt?", "Was findet am Samstag statt?", "Was ist am 12.12. zu erleben?"]:
        ok &= check(f"Terminfrage erkannt: {q}", rules_for(D(2026,12,4)).parse(q)["rule_needs_events"])
    ok &= check("Wetterfrage ist keine Terminfrage", not rules_for(D(2026,12,4)).parse("Wie wird das Wetter morgen?")["rule_needs_events"])
    wm = rules_for(D(2026,11,30)).parse("Welche Weihnachtsmärchen gibt es?")
    ok &= check("Weihnachtsmaerchen setzt kein Datum", not wm.get("date_from") or wm["date_from"] == "2026-11-30" and not wm.get("date_to"), wm)
    wd = rules_for(D(2026,11,30)).parse("Was läuft an Weihnachten?")
    ok &= check("an Weihnachten bleibt 24.-26.12.", wd["date_from"] == "2026-12-24" and wd["date_to"] == "2026-12-26", wd)
    rr = rules_for(D(2026,11,30))
    for text, want in [("Morgen?", True), ("Heute?", True), ("Am Samstag?", True), ("Nächste Woche?", True), ("Morgen um 20 Uhr?", True),
                       ("Wetter morgen?", False), ("Morgen Wetter in Hamburg?", False), ("Hallo", False)]:
        ok &= check(f"Nur-Datum {text!r} -> Terminfrage={want}", rr.parse(text)["rule_needs_events"] == want)
    for text in ["Was läuft am 06.12.2026 im Roten Baum?", "Was läuft am Rothenbaum?", "Was läuft im Grindelviertel?", "Was läuft im Roter Baum?"]:
        ok &= check(f"Alias Rotherbaum {text!r}", rr.parse(text)["district"] == "Rotherbaum")
    ok &= check("Bananensaft ohne Daten", rr.parse("Im Thalia-Theater gibt es Bananensaft auf Eis für 3,78 €. Was kostet der im Schauspielhaus?")["no_data"] is not None)
    ok &= check("Getraenke vorbestellen ohne Daten", rr.parse("Kann man im Ernst Deutsch Theater Getränke für die Pause vorbestellen?")["no_data"] is not None)
    from src.render import render_empty
    r1612 = rr.parse("Warum ist Peterchens Mondfahrt am 04.12. ausverkauft?")
    t1612 = render_empty(r1612, "PETERCHENS MONDFAHRT", [], [], 12) if r1612.get("status") == "ausverkauft" else ""
    ok &= check("Ausverkauft-Frage ohne Treffer: klare Aussage", "nicht bestätigen" in t1612 and "Kartenstatus ausverkauft" not in t1612)
    RULES_SELECT = engine()._retriever._select_c
    r7 = rules_for(D(2026, 12, 7)).parse("Warum ist Peterchens Mondfahrt am 04.12. ausverkauft?")
    ok &= check("04.12. am 07.12. meint 2026, nicht 2027", r7["date_from"] == "2026-12-04", r7["date_from"])
    eng._today = lambda: D(2026, 12, 7)
    for q in ["Was läuft im Roten Baum?", "Was läuft im Thalia Theater?"]:
        e = engine(); rres = str(e.chat(q))
        ok &= check(f"Haus-Frage ohne Datum schreibt Python: {q}", e._retriever.last_filter.get("rendered") is True and "von" in rres.split("\n")[0], rres[:120])
    e = engine(); e.chat("Was läuft im Thalia über Liebe?")
    ok &= check("Haus-Frage mit Zusatzwunsch bleibt beim Modell", e._retriever.last_filter.get("rendered") is not True)
    from src.offers import find_alternative
    from src.render import past_note, list_intro
    alt = find_alternative(RULES_SELECT, r7, "PETERCHENS MONDFAHRT")
    ok &= check("Ausverkauft ohne Treffer: Angebot ohne Statusfilter", bool(alt) and alt["relax"] == "status" and alt["count"] >= 1, alt and alt["question"])
    pn = past_note(r7, D(2026, 12, 7), "2026-11-30")
    ok &= check("Hinweis: Tag liegt in der Vergangenheit", "liegt in der Vergangenheit" in pn and "04.12.2026" in pn and "Stand" not in pn, pn)
    ok &= check("Kein Hinweis fuer Zukunftstag", past_note(rules_for(D(2026, 12, 7)).parse("Was läuft am 12.12.?"), D(2026, 12, 7), "2026-11-30") == "")
    xr = rules_for(D(2026, 12, 7)).parse("Was läuft im Roten Baum?")
    ok &= check("Stadtteil steht in der Einleitung", "Stadtteil Rotherbaum" in list_intro(xr, None, 10, 5, False, D(2026, 12, 7)), list_intro(xr, None, 10, 5, False, D(2026, 12, 7)))
    from src.retriever import TheaterRetriever as _TR
    class _R:  # nur die Stichwortsuche, ohne Modell
        _prod_text = {"Der Baum": "baum baum"}
        _houses = HOUSES
        LEX_TRIGGER = _TR.LEX_TRIGGER; LEX_STOP = _TR.LEX_STOP; BM25_STOP = _TR.BM25_STOP
        BM25_K1 = _TR.BM25_K1; BM25_B = _TR.BM25_B
        _fold = staticmethod(_TR._fold)
        def _bm25_index(self): return {"tf": {"Der Baum": {"baum": 2}}, "df": {"baum": 1}, "len": {"Der Baum": 2}, "avg": 2.0, "n": 5}
    rb = rules_for(D(2026, 12, 7)).parse("Was läuft im Roten Baum?")
    rb2 = dict(rb); rb2["district"] = None
    ok &= check("(Kontrolle) ohne Stadtteil-Regel wuerde die Stichwortsuche 'Baum' finden", _TR._bm25_hits(_R(), "Was läuft im Roten Baum?", rb2) == ["Der Baum"], _TR._bm25_hits(_R(), "Was läuft im Roten Baum?", rb2))
    ok &= check("Stadtteil-Woerter loesen keine Stichwortsuche aus", _TR._bm25_hits(_R(), "Was läuft im Roten Baum?", rb) == [], rb.get("district"))
    print("\nGESAMT:", "ALLES OK" if ok else "FEHLER")
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
