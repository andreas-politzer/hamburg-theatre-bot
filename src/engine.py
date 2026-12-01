import hashlib
import json
import re
from datetime import date, datetime

from llama_index.core import (
    Document,
    Settings,
    StorageContext,
    VectorStoreIndex,
    load_index_from_storage,
)
from llama_index.core.chat_engine import CondensePlusContextChatEngine
from llama_index.core.memory import ChatMemoryBuffer
from llama_index.core.node_parser import SentenceSplitter

from src.config import (
    CHAT_MEMORY_TOKEN_LIMIT,
    CHUNK_OVERLAP,
    CHUNK_SIZE,
    DATA_PATH,
    EMBEDDING_MODEL_NAME,
    FILTER_VARIANT,
    LLM_SYSTEM_PROMPT,
    LLM_SYSTEM_PROMPT_C,
    INTRO_PROMPT,
    LLM_SYSTEM_PROMPT_C2,
    LLM_SYSTEM_PROMPT_C3,
    REFERENCE_DATE,
    SIMILARITY_TOP_K,
    USE_DATE_FILTER,
    VECTOR_STORE_ROOT,
)
from src.model_loader import get_embedding_model, initialise_llm
from src.retriever import TheaterRetriever
from src.render import (
    asked_attributes,
    availability_intro,
    fallback_intro,
    intro_ok,
    list_intro,
    render_empty,
    render_events,
    render_not_covered,
    render_out_of_scope,
    render_past,
    render_production,
)
from src.rules import RuleFilter

WEEKDAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]


def _today() -> date:
    if REFERENCE_DATE:
        return datetime.strptime(REFERENCE_DATE, "%Y-%m-%d").date()
    return date.today()


def build_system_prompt(snapshot: str) -> str:
    today = _today()
    label = f"{WEEKDAYS[today.weekday()]}, {today:%d.%m.%Y}"
    template = {"c": LLM_SYSTEM_PROMPT_C, "c2": LLM_SYSTEM_PROMPT_C2, "c3": LLM_SYSTEM_PROMPT_C3}.get(FILTER_VARIANT, LLM_SYSTEM_PROMPT)
    return template.format(today=label, snapshot=snapshot)


def load_documents() -> list[Document]:
    """Reads the prepared JSONL files (one Document per production / per event)."""

    documents: list[Document] = []
    for file in _data_files():
        with open(file, encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                document = Document(text=row["text"], metadata=row["metadata"])
                # Der Text enthaelt schon alle Fakten. Nur der Titel kommt als
                # Kontext in jeden Chunk, damit Folge-Chunks erkennbar bleiben.
                keep = {"production_name"}
                document.excluded_embed_metadata_keys = [k for k in row["metadata"] if k not in keep]
                document.excluded_llm_metadata_keys = [k for k in row["metadata"] if k not in keep]
                documents.append(document)
    if not documents:
        raise FileNotFoundError(f"Keine Daten in {DATA_PATH}. Erst die scripts/ ausfuehren.")
    return documents


def _data_files():
    return sorted(DATA_PATH.glob("*/*.jsonl"))


def get_snapshot_date() -> str:
    first = _data_files()[0]
    with open(first, encoding="utf-8") as handle:
        return json.loads(handle.readline())["metadata"]["snapshot_date"]


def _store_path():
    slug = re.sub(r"[^A-Za-z0-9]+", "_", EMBEDDING_MODEL_NAME).strip("_")
    # Fingerabdruck der Daten: neue oder geaenderte Dateien ergeben automatisch einen neuen Index
    fingerprint = hashlib.md5(
        "|".join(f"{f.parent.name}/{f.name}:{f.stat().st_size}" for f in _data_files()).encode()
    ).hexdigest()[:8]
    return VECTOR_STORE_ROOT / f"{slug}_{fingerprint}"


def get_vector_store(rebuild: bool = False) -> VectorStoreIndex:
    """Loads the persisted index, or builds it once. One folder per embedding model."""

    Settings.embed_model = get_embedding_model()
    path = _store_path()
    if path.exists() and not rebuild:
        print(f"Lade Index aus {path}")
        storage = StorageContext.from_defaults(persist_dir=str(path))
        return load_index_from_storage(storage)

    print(f"Baue neuen Index ({EMBEDDING_MODEL_NAME}), das dauert beim ersten Mal ...")
    documents = load_documents()
    splitter = SentenceSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
    index = VectorStoreIndex.from_documents(
        documents, transformations=[splitter], show_progress=True
    )
    path.mkdir(parents=True, exist_ok=True)
    index.storage_context.persist(persist_dir=str(path))
    print(f"Index gespeichert in {path} ({len(documents)} Dokumente)")
    return index


class _HybridResponse:
    def __init__(self, text, source_nodes):
        self.response = text
        self.source_nodes = source_nodes

    def __str__(self):
        return self.response


ATTRIBUTE_QUESTION = re.compile(
    r"regie|regisseur|dauer|wie lange|besetzung|wer spielt|wer tritt|mitwirk|alter|ab wie viel|inhalt|worum|beschreib|untertitel|autor|von wem"
)


class HybridEngine:
    """Variante C3: Termin-Listen schreibt Python, alles andere der normale Chat-Engine."""

    def __init__(self, inner, retriever, llm):
        self._inner = inner
        self._retriever = retriever
        self._llm = llm

    def reset(self):
        return self._inner.reset()

    def _intro(self, question, count, complete):
        try:
            raw = str(self._llm.complete(INTRO_PROMPT.replace("@QUESTION@", question).replace("@COUNT@", str(count)))).strip()
            raw = raw.splitlines()[0].strip() if raw else ""
        except Exception:
            raw = ""
        return raw if intro_ok(raw, count) else fallback_intro(count, complete)

    def chat(self, question: str):
        response = self._chat(question)
        if isinstance(response, _HybridResponse):
            self._remember(question, response.response)
        return response

    def _remember(self, question: str, answer: str) -> None:
        """Von Python geschriebene Antworten kennt die innere Engine nicht. Ins Gedaechtnis legen (gekuerzt)."""
        memory = getattr(self._inner, "_memory", None)
        if memory is None:
            return
        try:
            from llama_index.core.llms import ChatMessage, MessageRole

            memory.put(ChatMessage(role=MessageRole.USER, content=question))
            memory.put(ChatMessage(role=MessageRole.ASSISTANT, content=answer[:600]))
        except Exception:
            pass

    def _chat(self, question: str):
        from llama_index.core import QueryBundle

        retriever = self._retriever
        nodes = retriever.retrieve(QueryBundle(question))
        plan = retriever.last_plan
        if plan and plan.get("kind") == "not_covered":
            retriever.last_filter["rendered"] = "nicht_erfasst"
            return _HybridResponse(render_not_covered(plan["label"], plan["houses"]), nodes)
        if plan and plan.get("kind") == "out_of_scope":
            retriever.last_filter["rendered"] = "ausserhalb"
            return _HybridResponse(render_out_of_scope(plan["houses"]), nodes)
        if plan and plan.get("kind") == "past":
            retriever.last_filter["rendered"] = "vergangenheit"
            return _HybridResponse(render_past(plan["date_from"], plan["earliest"]), nodes)
        if plan and plan.get("kind") == "events" and plan["shown"] and not ATTRIBUTE_QUESTION.search(question.lower()) and (plan["complete"] or plan["limited"]):
            shown = plan["shown"]
            intro = availability_intro(question, shown) or list_intro(
                plan["rules"], retriever.last_filter.get("production"), plan["total"], len(shown), plan["complete"],
                _today(), len(retriever._houses),
            )
            text = intro + "\n\n" + render_events(
                shown, plan["total"], plan["complete"],
                day_in_intro=bool(plan["rules"].get("date_explicit") and plan["rules"].get("date_from") == plan["rules"].get("date_to")),
            )
            retriever.last_filter["rendered"] = True
            return _HybridResponse(text, nodes)
        production = (retriever.last_filter or {}).get("production")
        asked = asked_attributes(question)
        if production and asked and not (plan and plan.get("kind") == "events" and plan["shown"] and not ATTRIBUTE_QUESTION.search(question.lower())):
            docs = [d.node for d in retriever._production_docs_all(production)]
            text = render_production(docs, asked)
            if text:
                retriever.last_filter["rendered"] = "steckbrief"
                return _HybridResponse("Hier die Angaben aus dem Spielplan:\n\n" + text, nodes)
        if plan and plan.get("kind") == "empty" and not ATTRIBUTE_QUESTION.search(question.lower()):
            retriever.last_filter["rendered"] = "leer"
            text = render_empty(plan["rules"], plan["production"], plan["later"], plan["other_events"], len(retriever._houses))
            return _HybridResponse(text, nodes)
        return self._inner.chat(question)


_PRODUCTION_CACHE: list = []


def _full_production_docs() -> list:
    """Produktionen ungeteilt (der Index teilt lange Dokumente, die Besetzung steht oft im zweiten Stueck)."""
    if not _PRODUCTION_CACHE:
        _PRODUCTION_CACHE.extend(d for d in load_documents() if d.metadata.get("type") == "produktion")
    return _PRODUCTION_CACHE


def get_chat_engine(index: VectorStoreIndex, llm=None) -> CondensePlusContextChatEngine:
    """A fresh chat engine with its own memory (condense question + retrieve + answer)."""

    llm = llm or initialise_llm()
    retriever = index.as_retriever(similarity_top_k=SIMILARITY_TOP_K)
    if USE_DATE_FILTER:
        event_nodes = [
            node for node in index.docstore.docs.values() if node.metadata.get("type") == "termin"
        ]
        today = _today()
        rules = None
        if FILTER_VARIANT in ("c", "c2", "c3"):
            dates = sorted(n.metadata["date"] for n in event_nodes)
            rules = RuleFilter(
                sorted({n.metadata["house"] for n in event_nodes}),
                sorted({n.metadata["production_name"] for n in event_nodes}),
                [n.text for n in event_nodes],
                today,
                dates[0],
                dates[-1],
            )
        retriever = TheaterRetriever(
            retriever,
            event_nodes,
            llm,
            today_iso=f"{today:%Y-%m-%d}",
            today_label=f"{WEEKDAYS[today.weekday()]}, {today:%d.%m.%Y}",
            rules=rules,
            production_nodes=_full_production_docs(),
        )
    engine = CondensePlusContextChatEngine.from_defaults(
        retriever=retriever,
        llm=llm,
        memory=ChatMemoryBuffer.from_defaults(token_limit=CHAT_MEMORY_TOKEN_LIMIT),
        system_prompt=build_system_prompt(get_snapshot_date()),
    )
    if FILTER_VARIANT == "c3" and USE_DATE_FILTER:
        return HybridEngine(engine, retriever, llm)
    return engine


def main_chat_loop() -> None:
    index = get_vector_store()
    engine = get_chat_engine(index)
    print("Theater-Bot bereit. Mit 'exit' beenden.")
    while True:
        question = input("\nDu: ").strip()
        if question.lower() in {"exit", "quit"}:
            break
        if not question:
            continue
        response = engine.chat(question)
        print(f"\nBot: {response}")
