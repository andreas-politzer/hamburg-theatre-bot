"""Offline-Pruefstand: Regeln und Retriever ohne llama_index und ohne Modell (Platzhalter). Aufruf: THEATERBOT_VARIANT=c3 python scripts/offline_harness.py "Frage"."""
import glob, json, sys, types
from datetime import datetime
sys.path.insert(0, ".")


class QueryBundle:
    def __init__(self, query_str):
        self.query_str = query_str


class TextNode:
    def __init__(self, text, metadata=None):
        self.text, self.metadata = text, metadata or {}
        self.node_id = str(id(self))


class NodeWithScore:
    def __init__(self, node, score=None):
        self.node, self.score = node, score


class BaseRetriever:
    def __init__(self, *a, **k):
        pass

    def retrieve(self, qb):
        return self._retrieve(qb)


for name, attrs in {"llama_index": {}, "llama_index.core": {"QueryBundle": QueryBundle},
                    "llama_index.core.retrievers": {"BaseRetriever": BaseRetriever},
                    "llama_index.core.schema": {"NodeWithScore": NodeWithScore, "TextNode": TextNode}}.items():
    mod = types.ModuleType(name)
    mod.__dict__.update(attrs)
    sys.modules[name] = mod

from src.config import REFERENCE_DATE, FILTER_VARIANT
from src.rules import RuleFilter
from src.retriever import TheaterRetriever

events, prods = [], []
for f in sorted(glob.glob("data/*/termine.jsonl")):
    for l in open(f, encoding="utf-8"):
        d = json.loads(l); events.append(TextNode(d["text"], d["metadata"]))
for f in sorted(glob.glob("data/*/produktionen.jsonl")):
    for l in open(f, encoding="utf-8"):
        d = json.loads(l); prods.append(TextNode(d["text"], d["metadata"]))
today = datetime.strptime(REFERENCE_DATE, "%Y-%m-%d").date()
dates = sorted(e.metadata["date"] for e in events)
rf = RuleFilter(sorted({e.metadata["house"] for e in events}), sorted({e.metadata["production_name"] for e in events}),
                [e.text for e in events], today, dates[0], dates[-1])


class V:
    def retrieve(s, qb): return []


class L:
    def complete(s, p): return "{}"


r = TheaterRetriever(V(), events, L(), REFERENCE_DATE, "x", rules=rf, production_nodes=prods)
r._llm_assist = lambda q, v, rules: {"needs_events": False, "in_scope": True}


def run(q):
    nodes = r.retrieve(QueryBundle(q))
    return nodes, r.last_plan, r.last_filter


if __name__ == "__main__":
    for q in sys.argv[1:]:
        nodes, plan, flt = run(q)
        print("Q:", q, "| plan:", plan and plan["kind"], "| prod:", flt.get("production"), "| lex:", flt.get("lexical"),
              "| total:", (plan or {}).get("total"), "| label:", (plan or {}).get("label"))
