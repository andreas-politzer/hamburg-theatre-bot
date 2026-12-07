/**
 * API-Schicht für den Theaterbot (Vertrag docs/api_contract.md v0.1).
 * Standard: echtes Backend unter /api/...
 * Notfall-Fallback: ?mock=1 (oder manuell aktiviert, wenn Backend nicht erreichbar).
 */

import {
  mockActivateModel,
  mockChat,
  mockCompare,
  mockDeleteSession,
  mockGetEvents,
  mockGetHealth,
  mockGetModels,
} from "./mock.js?v=20261207b";

const DEFAULT_TIMEOUT_MS = 300_000; // 300 Sekunden laut Vertrag Abschnitt 6

let useFrontendMock = new URLSearchParams(window.location.search).get("mock") === "1";

export function isFrontendMockActive() {
  return useFrontendMock;
}

export function setFrontendMockActive(enabled) {
  useFrontendMock = Boolean(enabled);
}

export class ApiError extends Error {
  constructor(code, message, status = 0) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
  }
}

async function requestJson(path, { method = "GET", body = null, signal = null, timeoutMs = DEFAULT_TIMEOUT_MS } = {}) {
  const controller = new AbortController();
  let timedOut = false;

  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  const onExternalAbort = () => controller.abort();
  if (signal) {
    if (signal.aborted) {
      clearTimeout(timer);
      throw new DOMException("Abgebrochen", "AbortError");
    }
    signal.addEventListener("abort", onExternalAbort, { once: true });
  }

  try {
    const init = {
      method,
      headers: { Accept: "application/json" },
      signal: controller.signal,
    };
    if (body !== null) {
      init.headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(body);
    }

    const res = await fetch(path, init);

    if (res.status === 204) {
      return null;
    }

    let payload = null;
    try {
      payload = await res.json();
    } catch {
      payload = null;
    }

    if (!res.ok) {
      const errObj = payload && payload.error ? payload.error : null;
      throw new ApiError(
        errObj?.code || "http_error",
        errObj?.message || `Serverfehler (HTTP ${res.status}).`,
        res.status
      );
    }

    return payload;
  } catch (err) {
    if (err instanceof ApiError) {
      throw err;
    }
    if (err?.name === "AbortError") {
      if (timedOut) {
        throw new ApiError(
          "timeout",
          "Die Anfrage hat das Zeitlimit von 300 Sekunden überschritten.",
          504
        );
      }
      throw err;
    }
    throw new ApiError(
      "network_error",
      "Das lokale Backend ist unter http://127.0.0.1:8000/ nicht erreichbar.",
      0
    );
  } finally {
    clearTimeout(timer);
    if (signal) {
      signal.removeEventListener("abort", onExternalAbort);
    }
  }
}

export async function getHealth() {
  if (useFrontendMock) return mockGetHealth();
  return requestJson("/api/health", { timeoutMs: 10_000 });
}

export async function getModels() {
  if (useFrontendMock) return mockGetModels();
  return requestJson("/api/models", { timeoutMs: 10_000 });
}

export async function activateModel(id) {
  if (useFrontendMock) {
    try {
      return await mockActivateModel(id);
    } catch (err) {
      throw new ApiError(err.code || "not_switchable", err.message || "Fehler beim Aktivieren.", 400);
    }
  }
  return requestJson(`/api/models/${encodeURIComponent(id)}/activate`, {
    method: "POST",
    timeoutMs: 15_000,
  });
}

export async function sendChat({ message, model, session_id, offer_id = null }, signal) {
  if (useFrontendMock) {
    try {
      return await mockChat({ message, model, session_id, offer_id }, signal);
    } catch (err) {
      if (err?.name === "AbortError") throw err;
      throw new ApiError(err.code || "model_not_ready", err.message || "Mock-Fehler.", 409);
    }
  }
  const body = { message, model, session_id };
  if (offer_id) {
    body.offer_id = offer_id;
  }
  return requestJson("/api/chat", {
    method: "POST",
    body,
    signal,
    timeoutMs: DEFAULT_TIMEOUT_MS,
  });
}

export async function deleteSession(sessionId) {
  if (!sessionId) return;
  if (useFrontendMock) return mockDeleteSession(sessionId);
  return requestJson(`/api/sessions/${encodeURIComponent(sessionId)}`, {
    method: "DELETE",
    timeoutMs: 10_000,
  });
}

export async function compareModels({ message, models }, signal) {
  if (useFrontendMock) {
    return mockCompare({ message, models }, signal);
  }
  return requestJson("/api/compare", {
    method: "POST",
    body: { message, models },
    signal,
    timeoutMs: DEFAULT_TIMEOUT_MS,
  });
}

export async function getEvents(params = {}, signal = null) {
  if (useFrontendMock) {
    return mockGetEvents(params);
  }
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, val]) => {
    if (val !== null && val !== undefined && String(val).trim() !== "") {
      search.set(key, String(val).trim());
    }
  });
  const query = search.toString();
  const path = query ? `/api/events?${query}` : "/api/events";
  return requestJson(path, {
    method: "GET",
    signal,
    timeoutMs: 30_000,
  });
}
