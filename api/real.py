"""Echter Modus der Theaterbot-API (THEATERBOT_MOCK=0): Pipeline C3, Modelle, Gespraeche.

Alles laeuft lokal. Die Pipeline (Index, Regeln, HybridEngine) kommt aus src/.
Blockierende Aufrufe laufen in FastAPI-Threads; ein Lock stellt sicher, dass immer nur eine Frage
gleichzeitig bearbeitet wird (llama-server hat einen Slot, die Engine-Zustaende sind nicht thread-sicher).
"""
import atexit
import contextlib
import os
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter
from fastapi.responses import Response
from pydantic import BaseModel, Field

from api.errors import ApiError

ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = ROOT / "logs"
DATE_PATTERN_LEN = 10
LOCAL_TIMEOUT = float(os.environ.get("THEATERBOT_LOCAL_TIMEOUT", "150"))  # Sekunden, danach wird der llama-Server beendet
CLOUD_TIMEOUT = 180.0
LOCK_WAIT = 120.0  # so lange darf eine Anfrage auf eine andere warten
MODEL_IDS = ("haiku", "apertus", "eurollm", "ministral")
LABELS = {"haiku": "Claude Haiku 5.5", "apertus": "Apertus 8B", "eurollm": "EuroLLM 9B", "ministral": "Ministral 3 8B"}
NOTES = {
    "haiku": "Referenzmodell über die Anthropic-API",
    "apertus": "Schweizer, vollständig offenes Modell",
    "eurollm": "Europäisches Modell (8192 Token Kontext)",
    "ministral": "Französisches Modell von Mistral AI (Apache 2.0)",
}
DETAILS = {"apertus": "Apertus-8B-Instruct-2509 (Q4_K_M)", "eurollm": "EuroLLM-9B-Instruct (Q4_K_M)",
           "ministral": "Ministral-3-8B-Instruct-2512 (Q4_K_M)"}
PORT = os.getenv("LOCAL_LLM_PORT", "8080")
LOCAL_COMMANDS = {
    "apertus": ["-hf", "jondale/Apertus-8B-Instruct-2509-GGUF:Q4_K_M", "-c", "16384", "-np", "1", "--port", PORT],
    # EuroLLM wurde mit 4096 Token Kontext trainiert; ohne YaRN kappt llama.cpp auf 4096, auch bei -c 8192.
    "eurollm": ["-hf", "lmstudio-community/EuroLLM-9B-Instruct-GGUF:Q4_K_M", "-c", "8192", "-np", "1", "--port", PORT,
                "--rope-scaling", "yarn", "--rope-scale", "2", "--yarn-orig-ctx", "4096"],
    "ministral": ["-hf", "mistralai/Ministral-3-8B-Instruct-2512-GGUF:Q4_K_M", "-c", "16384", "-np", "1", "--port", PORT,
                  "--jinja", "--no-mmproj"],
}
LOCAL_CONTEXT = {"apertus": 16384, "eurollm": 8192, "ministral": 16384}
SOURCES_CAP = 30


def _snapshot_iso(german: str) -> str:
    day, month, year = german.split(".")
    return f"{year}-{month}-{day}"


class Backend:
    def __init__(self) -> None:
        # Imports erst hier, damit die Attrappe ohne llama_index startet
        from src.engine import _today, get_chat_engine, get_snapshot_date, get_vector_store, load_documents
        from src.model_loader import initialise_llm

        self._get_chat_engine = get_chat_engine
        self._initialise_llm = initialise_llm
        self.index = get_vector_store()
        docs = load_documents()
        self.events = [d.metadata | {"text": d.text} for d in docs if d.metadata.get("type") == "termin"]
        self.documents = len(docs)
        self.houses = sorted({e["house"] for e in self.events})
        self.snapshot = _snapshot_iso(get_snapshot_date())
        self.today = _today().isoformat()
        self.lock = threading.Lock()
        self.sessions: dict[str, dict] = {}
        self.proc: Optional[subprocess.Popen] = None
        self.loading_id: Optional[str] = None
        self.errors: dict[str, str] = {}
        atexit.register(self.stop_server)

    # ---- Modelle ---------------------------------------------------------------
    @staticmethod
    def _probe() -> Optional[str]:
        """Welches Modell bedient der llama-server gerade? None, wenn er nicht antwortet."""
        import json
        import urllib.request

        try:
            with urllib.request.urlopen(f"http://localhost:{PORT}/v1/models", timeout=1.5) as response:
                return json.load(response)["data"][0]["id"].lower()
        except Exception:
            return None

    @staticmethod
    def _which(served: Optional[str]) -> Optional[str]:
        if served is None:
            return None
        return "eurollm" if "eurollm" in served else "apertus" if "apertus" in served else "ministral" if "ministral" in served else "unbekannt"

    def models(self) -> list[dict]:
        served = self._which(self._probe())
        if self.loading_id and (served == self.loading_id or (self.proc and self.proc.poll() is not None)):
            if served != self.loading_id:
                self.errors[self.loading_id] = f"Start fehlgeschlagen, Details in logs/llama_server.log."
            self.loading_id = None
        result = []
        for model_id in MODEL_IDS:
            if model_id == "haiku":
                has_key = bool(os.getenv("ANTHROPIC_API_KEY"))
                status, detail, error = ("ready", None, None) if has_key else ("offline", None, "ANTHROPIC_API_KEY fehlt in .env.")
            else:
                if served == model_id:
                    status, detail, error = "ready", DETAILS[model_id], None
                elif self.loading_id == model_id:
                    status, detail, error = "loading", None, None
                else:
                    status, detail, error = "offline", None, self.errors.get(model_id)
            result.append(
                {
                    "id": model_id, "label": LABELS[model_id], "kind": "cloud" if model_id == "haiku" else "local",
                    "status": status, "open_weights": model_id != "haiku", "detail": detail,
                    "note": NOTES[model_id], "error": error,
                }
            )
        return result

    def stop_server(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None

    def activate(self, model_id: str) -> dict:
        if model_id not in MODEL_IDS:
            raise ApiError(400, "invalid_request", f"Unbekanntes Modell: {model_id}.")
        if model_id == "haiku":
            raise ApiError(400, "not_switchable", "Claude Haiku läuft in der Cloud und muss nicht aktiviert werden.")
        served = self._which(self._probe())
        if served == model_id:
            return {"id": model_id, "status": "loading"}
        own = self.proc is not None and self.proc.poll() is None
        if served and not own:
            self.errors[model_id] = (
                f"Auf Port {PORT} läuft ein Server, den die App nicht gestartet hat. Bitte im Terminal mit Ctrl+C beenden."
            )
            return {"id": model_id, "status": "loading"}
        binary = shutil.which("llama-server")
        if not binary:
            self.errors[model_id] = "llama-server wurde nicht gefunden (brew install llama.cpp)."
            return {"id": model_id, "status": "loading"}
        self.stop_server()
        self.errors.pop(model_id, None)
        LOG_DIR.mkdir(exist_ok=True)
        log = open(LOG_DIR / "llama_server.log", "ab")
        self.proc = subprocess.Popen([binary, *LOCAL_COMMANDS[model_id]], stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        self.loading_id = model_id
        return {"id": model_id, "status": "loading"}

    def _ready(self, model_id: str) -> bool:
        return next(m for m in self.models() if m["id"] == model_id)["status"] == "ready"

    def _llm(self, model_id: str):
        if model_id == "haiku":
            return self._initialise_llm("haiku")
        return self._initialise_llm("local", LOCAL_CONTEXT[model_id])

    # ---- Fragen ------------------------------------------------------------------
    @staticmethod
    def _sources(engine, nodes) -> list[dict]:
        from llama_index.core.schema import NodeWithScore

        out = []
        retriever = getattr(engine, "_retriever", None)
        plan = getattr(retriever, "last_plan", None)
        listed = list(nodes)
        if plan and plan.get("kind") == "events":
            # In C3 bekommt das Modell die Termine als einen Textblock. Die gezeigten Termine einzeln als Quellen.
            shown_nodes = [NodeWithScore(node=n, score=None) for n in plan["shown"]]
            if getattr(retriever, "last_filter", {}).get("rendered"):
                listed = shown_nodes  # Python hat die Liste geschrieben: genau diese Termine sind die Quellen
            else:
                seen = {n.node.node_id for n in listed}
                listed = [n for n in shown_nodes if n.node.node_id not in seen] + listed
        for item in listed:
            node = item.node
            meta = node.metadata or {}
            text = node.get_content()
            entry = {
                "kind": None, "house": meta.get("house"), "production": meta.get("production_name"),
                "date": meta.get("date"), "time": meta.get("time"), "venue": meta.get("venue"),
                "status": meta.get("status"), "event_type": meta.get("kind"),
                "score": round(item.score, 3) if item.score is not None and meta.get("type") else None,
                "url": None, "snippet": text[:300],
            }
            if meta.get("type") == "termin":
                entry["kind"] = "termin"
                for line in text.split("\n"):
                    key, _, value = line.partition(": ")
                    if key in ("Tickets", "Quelle") and value.startswith("http") and not entry["url"]:
                        entry["url"] = value.strip()
            elif meta.get("type") == "produktion":
                entry["kind"] = "produktion"
            else:
                continue  # interne Hinweise und Terminliste fuer das Modell, nicht anzeigen
            out.append(entry)
        return out[:SOURCES_CAP]

    def _date_label(self, start: Optional[str], end: Optional[str]) -> Optional[str]:
        def de(iso: str) -> str:
            y, m, d = iso.split("-")
            return f"{d}.{m}.{y}"

        if not start and not end:
            return None
        if start and start == end:
            return ("heute, " if start == self.today else "") + de(start)
        if start and end:
            return f"{de(start)} bis {de(end)}"
        return ("ab " + de(start)) if start else ("bis " + de(end))

    def _summary(self, engine) -> Optional[str]:
        """Lesbare Kurzfassung der Suche fuer die Oberflaeche (ersetzt den internen Auswahl-Hinweis)."""
        retriever = getattr(engine, "_retriever", None)
        used = getattr(retriever, "last_filter", None)
        plan = getattr(retriever, "last_plan", None)
        if not used or not plan or plan.get("kind") not in ("events", "empty"):
            return None
        from src.render import KIND_LABEL, short_house

        parts = []
        houses = used.get("houses") or []
        parts.append(", ".join(short_house(h) for h in houses) if houses else f"alle {len(self.houses)} Häuser")
        if used.get("venue"):
            parts.append(f"Spielort {used['venue']}")
        if used.get("production"):
            parts.append(f"Produktion {used['production']}")
        if used.get("status"):
            parts.append(f"Kartenstatus {used['status']}")
        if used.get("kind"):
            parts.append(KIND_LABEL.get(used["kind"], used["kind"]))
        if used.get("on_tour"):
            parts.append("nur Gastspiele")
        from src.render import time_label

        tl = time_label(used.get("time_from"), used.get("time_to"))
        if tl:
            parts.append(tl)
        label = self._date_label(used.get("date_from"), used.get("date_to")) if used.get("date_explicit") else None
        if label:
            parts.append(label)
        text = "Gesucht: " + " · ".join(parts) + ". "
        if plan.get("kind") == "empty":
            return text + "Keine Termine gefunden."
        total = plan.get("total", 0)
        if plan.get("complete"):
            return text + f"{total} Termine gefunden, die Liste ist vollständig."
        return text + f"{total} Termine gefunden, gezeigt werden {len(plan.get('shown') or [])}."

    @staticmethod
    def _filter(engine) -> Optional[dict]:
        used = getattr(getattr(engine, "_retriever", None), "last_filter", None)
        if not used:
            return None
        houses = used.get("houses") or []
        rendered = used.get("rendered")
        return {
            "source": "rules",
            "needs_events": bool(used.get("needs_events", used.get("rule_needs_events"))),
            "date_from": used.get("date_from") if used.get("date_explicit") else None,
            "date_to": used.get("date_to") if used.get("date_explicit") else None,
            "house": used.get("house") or (houses[0] if len(houses) == 1 else None),
            "production": used.get("production"), "status": used.get("status"),
            "kind": used.get("kind"), "on_tour": used.get("on_tour"), "limit": used.get("limit"),
            "time_from": used.get("time_from"), "time_to": used.get("time_to"),
            "answered_by": "python" if rendered else "model",
        }

    def _engine_for(self, session_id: Optional[str], model_id: str, keep: bool):
        session = self.sessions.get(session_id) if session_id else None
        if session and session["model"] == model_id:
            return session_id, session["engine"]
        engine = self._get_chat_engine(self.index, self._llm(model_id))
        if not keep:
            return None, engine
        session_id = session_id or "s_" + uuid.uuid4().hex[:6]
        self.sessions[session_id] = {"model": model_id, "engine": engine}
        return session_id, engine

    @contextlib.contextmanager
    def _queue(self):
        """Eine Frage nach der anderen. Wer zu lange warten muss, bekommt 503 statt ewigem Hängen."""
        if not self.lock.acquire(timeout=LOCK_WAIT):
            raise ApiError(503, "busy", "Ein anderes Modell antwortet noch. Bitte gleich noch einmal versuchen.")
        try:
            yield
        finally:
            self.lock.release()

    def _run(self, engine, message, offer_id, keep, model_id):
        """Fragt das Modell in einem eigenen Thread. Lokale Modelle bekommen ein Zeitlimit;
        danach wird der llama-Server beendet, damit die haengende Anfrage das Lock freigibt."""
        box: dict = {}

        def work():
            try:
                if hasattr(engine, "offers_enabled"):
                    engine.offers_enabled = keep  # Vergleichsansicht hat keine Sitzung: keine Rueckfrage
                    box["r"] = engine.chat(message, offer_id=offer_id)
                else:
                    box["r"] = engine.chat(message)
            except Exception as exc:
                box["e"] = exc

        thread = threading.Thread(target=work, daemon=True)
        thread.start()
        thread.join(CLOUD_TIMEOUT if model_id == "haiku" else LOCAL_TIMEOUT)
        if thread.is_alive():
            if model_id != "haiku":
                self.stop_server()
                thread.join(20)
            raise ApiError(504, "model_timeout", f"{LABELS[model_id]} hat nach {int(LOCAL_TIMEOUT if model_id != 'haiku' else CLOUD_TIMEOUT)} Sekunden nicht geantwortet.")
        if "e" in box:
            raise box["e"]
        return box["r"]

    def ask(self, message: str, model_id: str, session_id: Optional[str], keep: bool = True, offer_id: Optional[str] = None) -> dict:
        if model_id not in MODEL_IDS:
            raise ApiError(400, "invalid_request", f"Unbekanntes Modell: {model_id}.")
        if not message.strip():
            raise ApiError(400, "invalid_request", "Die Frage darf nicht leer sein.")
        arrived = time.time()
        with self._queue():
            if not self._ready(model_id):
                raise ApiError(409, "model_not_ready", f"{LABELS[model_id]} ist nicht geladen.")
            start = time.time()
            try:
                session_id, engine = self._engine_for(session_id, model_id, keep)
                response = self._run(engine, message, offer_id, keep, model_id)
            except ApiError:
                raise
            except Exception as exc:  # Modell oder Server hat nicht geantwortet
                raise ApiError(502, "model_failed", f"{LABELS[model_id]} hat nicht geantwortet ({type(exc).__name__}).")
            result = {
                "session_id": session_id, "model": model_id, "answer": str(response),
                "seconds": round(time.time() - start, 1), "waited_s": round(start - arrived, 1), "data_snapshot": self.snapshot,
                "filter": self._filter(engine), "search_summary": self._summary(engine),
                "sources": self._sources(engine, response.source_nodes),
                "offer": getattr(engine, "last_offer", None) if keep else None,
            }
            if not keep:
                result.pop("session_id")
            return result

    def delete_session(self, session_id: str) -> None:
        self.sessions.pop(session_id, None)

    # ---- Uebersicht ----------------------------------------------------------------
    def list_events(self, date, date_from, date_to, house, status, kind, limit, include_past) -> dict:
        selected = []
        for e in self.events:
            if date and e["date"] != date:
                continue
            if date_from and e["date"] < date_from:
                continue
            if date_to and e["date"] > date_to:
                continue
            if not include_past and e["date"] < self.today:
                continue
            if house and e["house"] != house:
                continue
            if status and e["status"] != status:
                continue
            if kind and e["kind"] != kind:
                continue
            selected.append(e)
        selected.sort(key=lambda e: (e["date"], e["time"] or "", e["house"]))
        events = []
        for e in selected[:limit]:
            url = next(
                (v.strip() for k, _, v in (l.partition(": ") for l in e["text"].split("\n")) if k in ("Tickets", "Quelle") and v.startswith("http")),
                None,
            )
            events.append(
                {
                    "event_id": e["event_id"], "house": e["house"], "production": e["production_name"],
                    "date": e["date"], "time": e["time"], "weekday": e["weekday"], "venue": e["venue"],
                    "status": e["status"], "kind": e["kind"], "is_on_tour": e["is_on_tour"], "url": url,
                }
            )
        return {"count": len(events), "truncated": len(selected) > limit, "data_snapshot": self.snapshot, "events": events}


_backend: Optional[Backend] = None
_backend_lock = threading.Lock()


def get_backend() -> Backend:
    global _backend
    with _backend_lock:
        if _backend is None:
            _backend = Backend()
        return _backend


def shutdown() -> None:
    if _backend:
        _backend.stop_server()


# ---- Endpunkte (Vertrag: docs/api_contract.md) ------------------------------------------

router = APIRouter(prefix="/api")


@router.get("/health")
def health() -> dict:
    b = get_backend()
    return {
        "status": "ok", "mock": False, "data_snapshot": b.snapshot, "reference_date": b.today,
        "documents": b.documents, "events": len(b.events), "houses": b.houses,
        "history": {"enabled": False, "snapshots": 1, "first_snapshot": b.snapshot},
    }


@router.get("/models")
def models() -> dict:
    return {"models": get_backend().models()}


@router.post("/models/{model_id}/activate", status_code=202)
def activate(model_id: str) -> dict:
    return get_backend().activate(model_id)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    model: str
    session_id: Optional[str] = None
    offer_id: Optional[str] = Field(default=None, max_length=40)


@router.post("/chat")
def chat(request: ChatRequest) -> dict:
    return get_backend().ask(request.message, request.model, request.session_id, offer_id=request.offer_id)


class CompareRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    models: list[str] = Field(min_length=1, max_length=4)


@router.post("/compare")
def compare(request: CompareRequest) -> dict:
    if len(set(request.models)) != len(request.models):
        raise ApiError(400, "invalid_request", "Ein Modell darf nur einmal ausgewählt werden.")
    backend = get_backend()
    results = []
    for model_id in request.models:
        try:
            results.append({"model": model_id, "ok": True, "response": backend.ask(request.message, model_id, None, keep=False)})
        except ApiError as exc:
            if exc.code == "invalid_request":
                raise
            results.append({"model": model_id, "ok": False, "error": {"code": exc.code, "message": exc.message}})
    return {"message": request.message, "results": results}


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(session_id: str) -> Response:
    get_backend().delete_session(session_id)
    return Response(status_code=204)


@router.get("/events")
def events(
    date: Optional[str] = None, date_from: Optional[str] = None, date_to: Optional[str] = None,
    house: Optional[str] = None, status: Optional[str] = None, kind: Optional[str] = None,
    limit: int = 100, include_past: bool = False,
) -> dict:
    for value in (date, date_from, date_to):
        if value is not None and (len(value) != DATE_PATTERN_LEN or value[4] != "-" or value[7] != "-"):
            raise ApiError(400, "invalid_request", "Datum bitte als JJJJ-MM-TT angeben.")
    if not 1 <= limit <= 500:
        raise ApiError(400, "invalid_request", "limit muss zwischen 1 und 500 liegen.")
    return get_backend().list_events(date, date_from, date_to, house, status, kind, limit, include_past)
