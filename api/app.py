"""Theaterbot-API, Version 0.1 (siehe docs/api_contract.md).

Start (aus dem Projektordner, .venv aktiv):
    python -m uvicorn api.app:app --host 127.0.0.1 --port 8000

Ohne Angabe startet die echte Pipeline (api/real.py, Variante C3). Fehlen die Termindaten in data/,
faellt die App mit einer Meldung im Terminal auf den Demo-Modus zurueck (feste Beispielantworten aus
docs/mock_responses.json). THEATERBOT_MOCK=1 erzwingt den Demo-Modus, THEATERBOT_MOCK=0 die echte Pipeline.
Das Frontend (Ordner frontend/) wird unter / mit ausgeliefert.
"""
import os

os.environ.setdefault("THEATERBOT_VARIANT", "c3")  # die API nutzt die Hybrid-Pipeline C3
os.environ.setdefault("THEATERBOT_TODAY", "real")  # in der App ist "heute" das echte Datum (Tests: Datenstand)

import asyncio
import copy
import json
import os
import re
import time
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from api.errors import ApiError

ROOT = Path(__file__).resolve().parent.parent
_mock_env = os.getenv("THEATERBOT_MOCK")
MOCK = _mock_env == "1"
if _mock_env is None and not any((ROOT / "data").glob("*/termine.jsonl")):
    MOCK = True
    print("Theaterbot: keine Termindaten in data/ gefunden, Start im Demo-Modus (feste Beispielantworten). "
          "Siehe README, Abschnitt Data.")
MOCK_DELAY_SECONDS = float(os.getenv("THEATERBOT_MOCK_DELAY", "1.5"))
ACTIVATION_SECONDS = 6

MOCKS: dict = json.loads((ROOT / "docs" / "mock_responses.json").read_text(encoding="utf-8"))
MODEL_IDS = ("haiku", "apertus", "eurollm")
LOCAL_DETAIL = {
    "apertus": "Apertus-8B-Instruct-2509 (Q4_K_M)",
    "eurollm": "EuroLLM-9B-Instruct (Mock)",
}
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _error_response(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})


app = FastAPI(title="Theaterbot API", version="0.1")
router = APIRouter(prefix="/api")


@app.exception_handler(ApiError)
async def _api_error(_: Request, exc: ApiError) -> JSONResponse:
    return _error_response(exc.status, exc.code, exc.message)


@app.exception_handler(RequestValidationError)
async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    first = exc.errors()[0] if exc.errors() else {}
    where = ".".join(str(part) for part in first.get("loc", []) if part != "body")
    return _error_response(400, "invalid_request", f"Ungültige Anfrage ({where or 'Eingabe'}).")


@app.exception_handler(StarletteHTTPException)
async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    code = "invalid_request" if exc.status_code < 500 else "internal"
    return _error_response(exc.status_code, code, "Anfrage nicht gefunden." if exc.status_code == 404 else str(exc.detail))


@app.exception_handler(Exception)
async def _unexpected(_: Request, exc: Exception) -> JSONResponse:
    return _error_response(500, "internal", "Unerwarteter Fehler im Backend.")


# --- Zustand der Modelle (nur Mock) -------------------------------------------------

_models = copy.deepcopy(MOCKS["GET /api/models"]["models"])
_activation: dict = {"id": None, "ready_at": 0.0}


def _current_models() -> list[dict]:
    if _activation["id"] and time.time() >= _activation["ready_at"]:
        target = _activation["id"]
        for model in _models:
            if model["kind"] == "local":
                is_target = model["id"] == target
                model["status"] = "ready" if is_target else "offline"
                model["detail"] = LOCAL_DETAIL[model["id"]] if is_target else None
        _activation["id"] = None
    return _models


def _status_of(model_id: str) -> str:
    return next(m["status"] for m in _current_models() if m["id"] == model_id)


def _check_model(model_id: str) -> None:
    if model_id not in MODEL_IDS:
        raise ApiError(400, "invalid_request", f"Unbekanntes Modell: {model_id}.")


def _not_ready(model_id: str) -> dict:
    label = next(m["label"] for m in _current_models() if m["id"] == model_id)
    return {"code": "model_not_ready", "message": f"{label} ist nicht geladen."}


def _mock_answer(message: str, model_id: str) -> dict:
    key = (
        "POST /api/chat (Beispiel Nachfrage, Hinweis auf anderes Haus)"
        if "hamlet" in message.lower()
        else "POST /api/chat (Beispiel Terminliste)"
    )
    response = copy.deepcopy(MOCKS[key]["response"])
    response["model"] = model_id
    response["seconds"] = round(MOCK_DELAY_SECONDS, 1)
    return response


# --- Endpunkte -----------------------------------------------------------------------


@router.get("/health")
def health() -> dict:
    return copy.deepcopy(MOCKS["GET /api/health"])


@router.get("/models")
def models() -> dict:
    return {"models": copy.deepcopy(_current_models())}


@router.post("/models/{model_id}/activate", status_code=202)
def activate(model_id: str) -> dict:
    _check_model(model_id)
    if model_id == "haiku":
        raise ApiError(400, "not_switchable", "Claude Haiku läuft in der Cloud und muss nicht aktiviert werden.")
    _current_models()
    for model in _models:
        if model["kind"] == "local":
            model["status"] = "loading" if model["id"] == model_id else "offline"
            model["detail"] = None
    _activation.update(id=model_id, ready_at=time.time() + ACTIVATION_SECONDS)
    return {"id": model_id, "status": "loading"}


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    model: str
    session_id: Optional[str] = None
    offer_id: Optional[str] = Field(default=None, max_length=40)


@router.post("/chat")
async def chat(request: ChatRequest) -> dict:
    _check_model(request.model)
    if not request.message.strip():
        raise ApiError(400, "invalid_request", "Die Frage darf nicht leer sein.")
    if _status_of(request.model) != "ready":
        raise ApiError(409, "model_not_ready", _not_ready(request.model)["message"])
    await asyncio.sleep(MOCK_DELAY_SECONDS)
    response = _mock_answer(request.message, request.model)
    response["session_id"] = request.session_id or "s_" + uuid.uuid4().hex[:6]
    return response


class CompareRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    models: list[str] = Field(min_length=1, max_length=3)


@router.post("/compare")
async def compare(request: CompareRequest) -> dict:
    if len(set(request.models)) != len(request.models):
        raise ApiError(400, "invalid_request", "Ein Modell darf nur einmal ausgewählt werden.")
    for model_id in request.models:
        _check_model(model_id)
    if not request.message.strip():
        raise ApiError(400, "invalid_request", "Die Frage darf nicht leer sein.")
    results = []
    for model_id in request.models:
        if _status_of(model_id) != "ready":
            results.append({"model": model_id, "ok": False, "error": _not_ready(model_id)})
            continue
        await asyncio.sleep(MOCK_DELAY_SECONDS)
        response = _mock_answer(request.message, model_id)
        response.pop("session_id", None)
        results.append({"model": model_id, "ok": True, "response": response})
    return {"message": request.message, "results": results}


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(session_id: str) -> Response:
    return Response(status_code=204)


@router.get("/events")
def events(
    date: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    house: Optional[str] = None,
    status: Optional[str] = None,
    kind: Optional[str] = None,
    limit: int = 100,
    include_past: bool = False,
) -> dict:
    for value in (date, date_from, date_to):
        if value is not None and not DATE_PATTERN.match(value):
            raise ApiError(400, "invalid_request", "Datum bitte als JJJJ-MM-TT angeben.")
    if not 1 <= limit <= 500:
        raise ApiError(400, "invalid_request", "limit muss zwischen 1 und 500 liegen.")
    key = next(k for k in MOCKS if k.startswith("GET /api/events"))
    selected = []
    for event in MOCKS[key]["events"]:
        if date and event["date"] != date:
            continue
        if date_from and event["date"] < date_from:
            continue
        if date_to and event["date"] > date_to:
            continue
        if house and event["house"] != house:
            continue
        if status and event["status"] != status:
            continue
        if kind and event["kind"] != kind:
            continue
        selected.append(copy.deepcopy(event))
    truncated = len(selected) > limit
    return {
        "count": len(selected[:limit]),
        "truncated": truncated,
        "data_snapshot": MOCKS[key]["data_snapshot"],
        "events": selected[:limit],
    }


if MOCK:
    app.include_router(router)
else:
    from api.real import router as real_router

    app.include_router(real_router)

    @app.on_event("startup")
    def _warm_up() -> None:
        from api.real import get_backend

        print("Theaterbot: echte Pipeline, Index und Embedding-Modell werden geladen "
              "(beim ersten Start einige Minuten).")
        get_backend()  # Index und Embedding-Modell einmal beim Start laden

    @app.on_event("shutdown")
    def _shutdown() -> None:
        from api.real import shutdown

        shutdown()

# Frontend zuletzt einhaengen, damit /api Vorrang hat
_frontend = ROOT / "frontend"
if _frontend.is_dir():
    app.mount("/", StaticFiles(directory=_frontend, html=True), name="frontend")
