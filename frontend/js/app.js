/**
 * Hauptlogik Theaterbot-Frontend (Chat, Vergleichsmodus, Terminübersicht).
 */

import {
  ApiError,
  activateModel,
  compareModels,
  deleteSession,
  getEvents,
  getHealth,
  getModels,
  isFrontendMockActive,
  sendChat,
  setFrontendMockActive,
} from "./api.js?v=20261207b";
import {
  buildAssistantMessageElement,
  buildCompareColumnElement,
  formatDateDe,
  formatElapsed,
  formatHouseName,
  renderTicketCard,
} from "./components.js?v=20261207b";
import { initDraggable, resetAllDragged } from "./drag.js?v=20261207b";
import { getLang, initLang, setLang, t } from "./i18n.js?v=20261207b";
import { escapeHtml } from "./markdown.js?v=20261207b";

const SAMPLE_QUESTIONS = [
  "Was läuft heute im Thalia Theater?",
  "Wer führt bei Asche Regie?",
  "Welche Premiere gibt es im Februar 2027?",
];

const HOUSE_LINKS = {
  "Allee Theater / Hamburger Kammeroper (Hamburg)": "https://alleetheater.de/kammeroper/spielplan-uebersicht-kammeroper/",
  "Altonaer Theater (Hamburg)": "https://www.altonaer-theater.de/theater/spielplan/",
  "Deutsches Schauspielhaus (Hamburg)": "https://schauspielhaus.de/spielplan",
  "Ernst Deutsch Theater (Hamburg)": "https://www.ernst-deutsch-theater.de/spielplan",
  "Hamburger Kammerspiele (Hamburg)": "https://hamburger-kammerspiele.de/programm/",
  "Kampnagel (Hamburg)": "https://kampnagel.de/kalender",
  "Komödie Winterhuder Fährhaus (Hamburg)": "https://komoedie-hamburg.de/spielplan",
  "Lichthof Theater (Hamburg)": "https://www.lichthof-theater.de/programm/",
  "Ohnsorg-Theater (Hamburg)": "https://www.ohnsorg.de/spielplan/",
  "Staatsoper Hamburg": "https://www.die-hamburgische-staatsoper.de/de/kalender",
  "Thalia Theater (Hamburg)": "https://www.thalia-theater.de/de/termine",
  "monsun.theater (Hamburg)": "https://monsun.theater/spielplan",
};

const MODEL_POLL_INTERVAL_MS = 2000;
const MODEL_POLL_TIMEOUT_MS = 180_000; // 180 Sekunden laut Freigabe

const appState = {
  view: "chat",
  health: null,
  models: [],
  activeModelId: "haiku",
  sessionId: null,
  busy: false,
  chatAbortController: null,
  chatTimerInterval: null,
  compareBusy: false,
  compareAbortController: null,
  compareTimerInterval: null,
  compareSelectedIds: new Set(["haiku", "apertus"]),
  eventsLoadedOnce: false,
  pollTimer: null,
  pollStartedAt: null,
  activatingModelId: null,
  newChatArmed: false,
  newChatArmTimer: null,
  userScrolledDuringLoad: false,
};

// DOM-Referenzen
const els = {
  housesDropdown: document.getElementById("houses-dropdown"),
  housesSummary: document.getElementById("houses-summary"),
  housesMenuList: document.getElementById("houses-menu-list"),
  healthMeta: document.getElementById("health-meta"),
  staleBadge: document.getElementById("stale-badge"),
  mockBadge: document.getElementById("mock-badge"),
  resetLayoutBtn: document.getElementById("reset-layout-btn"),
  langToggle: document.getElementById("lang-toggle"),
  infoBtn: document.getElementById("info-btn"),
  infoModal: document.getElementById("info-modal"),
  infoCloseBtn: document.getElementById("info-close-btn"),
  infoModalBody: document.getElementById("info-modal-body"),
  themeToggle: document.getElementById("theme-toggle"),
  modelBar: document.getElementById("model-bar"),
  globalBanner: document.getElementById("global-banner"),
  tabButtons: document.querySelectorAll(".tab-btn"),
  views: {
    chat: document.getElementById("view-chat"),
    compare: document.getElementById("view-compare"),
    events: document.getElementById("view-events"),
  },
  // Chat
  newChatBtn: document.getElementById("new-chat-btn"),
  chatMessages: document.getElementById("chat-messages"),
  chatLoading: document.getElementById("chat-loading"),
  loadingModelName: document.getElementById("loading-model-name"),
  loadingTimer: document.getElementById("loading-timer"),
  loadingHint: document.getElementById("loading-hint"),
  cancelChatBtn: document.getElementById("cancel-chat-btn"),
  chatForm: document.getElementById("chat-form"),
  chatInput: document.getElementById("chat-input"),
  charCounter: document.getElementById("char-counter"),
  micBtn: document.getElementById("mic-btn"),
  sendBtn: document.getElementById("send-btn"),
  // Vergleich
  newCompareBtn: document.getElementById("new-compare-btn"),
  compareForm: document.getElementById("compare-form"),
  compareInput: document.getElementById("compare-input"),
  compareSubmitBtn: document.getElementById("compare-submit-btn"),
  compareModelChecks: document.getElementById("compare-model-checks"),
  comparePipelineNote: document.getElementById("compare-pipeline-note"),
  compareSamples: document.getElementById("compare-samples"),
  compareLoading: document.getElementById("compare-loading"),
  compareStepLabel: document.getElementById("compare-step-label"),
  compareProgressFill: document.getElementById("compare-progress-fill"),
  compareTimer: document.getElementById("compare-timer"),
  compareLoadingHint: document.getElementById("compare-loading-hint"),
  cancelCompareBtn: document.getElementById("cancel-compare-btn"),
  compareError: document.getElementById("compare-error"),
  compareResults: document.getElementById("compare-results"),
  // Termine
  eventsForm: document.getElementById("events-form"),
  eventsSummary: document.getElementById("events-summary"),
  evDate: document.getElementById("ev-date"),
  evDateFrom: document.getElementById("ev-date-from"),
  evDateTo: document.getElementById("ev-date-to"),
  evHouse: document.getElementById("ev-house"),
  evStatus: document.getElementById("ev-status"),
  evKind: document.getElementById("ev-kind"),
  evSubmitBtn: document.getElementById("ev-submit-btn"),
  evResetBtn: document.getElementById("ev-reset-btn"),
  eventsError: document.getElementById("events-error"),
  eventsList: document.getElementById("events-list"),
};

// ============================================================================
// Theme (Hell / Dunkel)
// ============================================================================

function applyTheme(theme) {
  const safeTheme = theme === "light" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", safeTheme);
  els.themeToggle.textContent = safeTheme === "dark" ? t("themeToLight") : t("themeToDark");
  try {
    localStorage.setItem("theaterbot_theme", safeTheme);
  } catch {
    // ignorieren
  }
}

function initTheme() {
  let saved = "dark";
  try {
    saved = localStorage.getItem("theaterbot_theme") || "dark";
  } catch {
    saved = "dark";
  }
  applyTheme(saved);
}

// ============================================================================
// Sprache (DE / EN) & Info-Modal
// ============================================================================

function renderInfoModalContent() {
  const sections = t("infoSections") || [];
  els.infoModalBody.innerHTML = sections
    .map(
      (sec) => `
        <section class="modal-section">
          <h3>${escapeHtml(sec.heading)}</h3>
          <p>${escapeHtml(sec.body)}</p>
        </section>
      `
    )
    .join("");
}

function applyLanguageUi() {
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.dataset.i18n;
    if (key) el.textContent = t(key);
  });

  els.langToggle.textContent = getLang() === "de" ? "EN" : "DE";

  const currentTheme = document.documentElement.getAttribute("data-theme") || "dark";
  els.themeToggle.textContent = currentTheme === "dark" ? t("themeToLight") : t("themeToDark");

  els.compareInput.placeholder = t("comparePlaceholder");
  els.sendBtn.title = t("sendBtn");
  els.sendBtn.setAttribute("aria-label", t("sendBtn"));
  if (els.micBtn && !els.micBtn.classList.contains("is-listening")) {
    els.micBtn.title = t("micTitle");
    els.micBtn.setAttribute("aria-label", t("micTitle"));
  }

  const houseCount = appState.health?.houses?.length || 12;
  els.housesSummary.textContent = `${houseCount} ${t("housesWord")} ▾`;
  if (appState.health) {
    populateHouseDropdown(appState.health.houses || []);
    const ageDays = getSnapshotAgeDays(appState.health.data_snapshot);
    const snapDe = formatDateDe(appState.health.data_snapshot);
    if (ageDays > 1 && snapDe) {
      els.staleBadge.textContent = t("staleData", snapDe.slice(0, 6));
    }
  }

  renderInfoModalContent();
  renderModels();
}

function openInfoModal() {
  renderInfoModalContent();
  els.infoModal.classList.remove("hidden");
}

function closeInfoModal() {
  els.infoModal.classList.add("hidden");
}

// ============================================================================
// Banner-Hilfsfunktionen
// ============================================================================

function showBanner(type, message, actionButton = null) {
  els.globalBanner.className = `banner banner--${type}`;
  els.globalBanner.innerHTML = "";

  const textSpan = document.createElement("span");
  textSpan.textContent = message;
  els.globalBanner.appendChild(textSpan);

  if (actionButton) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn btn--ghost btn--sm";
    btn.textContent = actionButton.label;
    btn.addEventListener("click", actionButton.onClick);
    els.globalBanner.appendChild(btn);
  }
}

function hideBanner() {
  els.globalBanner.className = "banner hidden";
  els.globalBanner.innerHTML = "";
}

// ============================================================================
// Health & Modelle
// ============================================================================

function getSnapshotAgeDays(isoDate) {
  if (!isoDate || !/^\d{4}-\d{2}-\d{2}$/.test(isoDate)) return 0;
  const [y, m, d] = isoDate.split("-").map(Number);
  const snapDate = new Date(y, m - 1, d);
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  return Math.floor((today - snapDate) / 86_400_000);
}

function renderHealth(health) {
  appState.health = health;
  const houses = health.houses || [];
  const snapDe = formatDateDe(health.data_snapshot);

  els.housesSummary.textContent = `${houses.length || 12} ${t("housesWord")} ▾`;
  renderHousesMenu(houses);

  // Claudes Kompromiss: nur anzeigen, wenn Daten älter als 1 Tag sind
  const ageDays = getSnapshotAgeDays(health.data_snapshot);
  if (ageDays > 1 && snapDe) {
    const shortDe = snapDe.slice(0, 6); // z. B. "28.11."
    els.staleBadge.textContent = t("staleData", shortDe);
    els.staleBadge.classList.remove("hidden");
  } else {
    els.staleBadge.classList.add("hidden");
  }

  const details = [
    `Letzter Spielplan-Abruf: ${snapDe}`,
    `${health.events} Termine · ${health.documents} Dokumente`,
  ];
  if (health.history?.enabled) {
    details.push(
      `Archiv: ${health.history.snapshots} Schnappschüsse seit ${formatDateDe(health.history.first_snapshot)}`
    );
  }
  els.healthMeta.title = details.join(" | ");

  const isMock = Boolean(health.mock) || isFrontendMockActive();
  els.mockBadge.classList.toggle("hidden", !isMock);
  els.mockBadge.textContent = isFrontendMockActive() ? "Notfall-Mock" : "Mock";

  populateHouseDropdown(houses);
}

function renderHousesMenu(houses) {
  els.housesMenuList.innerHTML = "";
  const list = houses.length > 0 ? houses : Object.keys(HOUSE_LINKS);
  for (const house of list) {
    const li = document.createElement("li");
    const url = HOUSE_LINKS[house];
    const shortName = house.replace(/\s*\(Hamburg\)$/, "");
    if (url) {
      const a = document.createElement("a");
      a.href = url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.innerHTML = `<span>${escapeHtml(shortName)}</span><span class="mono">↗</span>`;
      li.appendChild(a);
    } else {
      const span = document.createElement("span");
      span.textContent = shortName;
      li.appendChild(span);
    }
    els.housesMenuList.appendChild(li);
  }
}

function populateHouseDropdown(houses) {
  const currentVal = els.evHouse.value;
  els.evHouse.innerHTML = `<option value="">${escapeHtml(t("fieldAllHouses", houses.length || 12))}</option>`;
  for (const house of houses) {
    const opt = document.createElement("option");
    opt.value = house;
    opt.textContent = formatHouseName(house);
    els.evHouse.appendChild(opt);
  }
  if (currentVal && houses.includes(currentVal)) {
    els.evHouse.value = currentVal;
  }
}

function getModelById(id) {
  return appState.models.find((m) => m.id === id) || null;
}

function updateActiveModelLabel() {
  const m = getModelById(appState.activeModelId);
  const anyLoading = appState.models.some((item) => item.status === "loading");

  // Chat sperren, solange das gewählte Modell lädt (oder gerade ein lokaler Modellwechsel läuft)
  const lockChat = appState.busy || anyLoading || (m && m.status !== "ready");
  els.sendBtn.disabled = Boolean(lockChat);
  els.chatInput.disabled = Boolean(appState.busy || anyLoading);
  els.chatInput.placeholder = anyLoading
    ? t("chatLockedPlaceholder")
    : t("chatPlaceholder");
}

function renderModels() {
  els.modelBar.innerHTML = "";

  if (appState.models.length === 0) {
    els.modelBar.innerHTML = `<span class="muted-inline">${escapeHtml(t("modelsEmpty"))}</span>`;
    updateActiveModelLabel();
    renderCompareModelChecks();
    return;
  }

  for (const model of appState.models) {
    const chip = document.createElement("div");
    const isSelected = model.id === appState.activeModelId;
    const isReady = model.status === "ready";
    const isLoading = model.status === "loading";
    const hasError = Boolean(model.error);

    chip.className = [
      "model-chip",
      isReady ? "model-chip--selectable" : "",
      isSelected ? "is-selected" : "",
      hasError ? "model-chip--has-error" : "",
    ]
      .filter(Boolean)
      .join(" ");

    const titleParts = [model.detail, model.note, model.error ? `Fehler: ${model.error}` : null].filter(Boolean);
    if (titleParts.length > 0) {
      chip.title = titleParts.join(" — ");
    }

    const statusLabel = isReady ? t("statusReady") : isLoading ? t("statusLoading") : t("statusOffline");

    chip.innerHTML = `
      <span class="status-dot status-dot--${escapeHtml(model.status)}" aria-hidden="true"></span>
      <span class="model-name">${escapeHtml(model.label)}</span>
      <span class="model-status-text">${escapeHtml(statusLabel)}</span>
    `;

    if (isReady) {
      chip.addEventListener("click", () => {
        appState.activeModelId = model.id;
        renderModels();
      });
    }

    if (model.kind === "local" && model.status === "offline") {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "model-activate-btn";
      btn.textContent = t("activateBtn");
      btn.disabled = Boolean(appState.pollTimer || appState.compareBusy);
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        handleActivateModel(model.id);
      });
      chip.appendChild(btn);
    }

    els.modelBar.appendChild(chip);
  }

  updateActiveModelLabel();
  renderCompareModelChecks();
}

function stopModelPolling() {
  if (appState.pollTimer) {
    clearInterval(appState.pollTimer);
    appState.pollTimer = null;
  }
  appState.pollStartedAt = null;
  appState.activatingModelId = null;
}

function startModelPolling(targetModelId) {
  stopModelPolling();
  appState.activatingModelId = targetModelId;
  appState.pollStartedAt = Date.now();

  appState.pollTimer = setInterval(async () => {
    const elapsed = Date.now() - appState.pollStartedAt;
    if (elapsed >= MODEL_POLL_TIMEOUT_MS) {
      const m = getModelById(targetModelId);
      stopModelPolling();
      renderModels();
      showBanner(
        "error",
        `Das Laden von ${m ? m.label : targetModelId} hat das Zeitlimit von 180 Sekunden überschritten.`
      );
      return;
    }

    try {
      const data = await getModels();
      appState.models = data.models || [];
      const target = getModelById(targetModelId);

      if (!target) {
        stopModelPolling();
        renderModels();
        return;
      }

      if (target.status === "ready") {
        stopModelPolling();
        appState.activeModelId = target.id;
        hideBanner();
        renderModels();
        return;
      }

      if (target.status === "offline") {
        stopModelPolling();
        renderModels();
        showBanner("error", target.error || `${target.label} konnte nicht gestartet werden.`);
        return;
      }

      renderModels();
    } catch (err) {
      stopModelPolling();
      renderModels();
      showBanner("error", err.message || "Modellstatus konnte nicht abgefragt werden.");
    }
  }, MODEL_POLL_INTERVAL_MS);
}

async function handleActivateModel(id) {
  const m = getModelById(id);
  hideBanner();
  try {
    await activateModel(id);
    appState.models.forEach((item) => {
      if (item.kind === "local") {
        item.status = item.id === id ? "loading" : "offline";
        item.error = null;
      }
    });
    renderModels();
    showBanner("info", `${m ? m.label : id} wird geladen…`);
    startModelPolling(id);
  } catch (err) {
    showBanner("error", err.message || "Modell konnte nicht aktiviert werden.");
  }
}

async function loadInitialData() {
  hideBanner();
  try {
    const [health, modelsRes] = await Promise.all([getHealth(), getModels()]);
    renderHealth(health);
    appState.models = modelsRes.models || [];

    const errored = appState.models.find((m) => m.error);
    if (errored) {
      showBanner("error", `${errored.label}: ${errored.error}`);
    }

    const loadingModel = appState.models.find((m) => m.status === "loading");
    if (loadingModel) {
      startModelPolling(loadingModel.id);
    }

    const current = getModelById(appState.activeModelId);
    if (!current || current.status !== "ready") {
      const firstReady = appState.models.find((m) => m.status === "ready");
      if (firstReady) appState.activeModelId = firstReady.id;
    }

    renderModels();
  } catch (err) {
    renderModels();
    showBanner(
      "warn",
      `${err.message} Starte uvicorn oder teste vorübergehend im Notfall-Mock.`,
      {
        label: "Notfall-Mock aktivieren",
        onClick: () => {
          setFrontendMockActive(true);
          loadInitialData();
        },
      }
    );
  }
}

// ============================================================================
// Ansicht 1: Chat
// ============================================================================

function renderSampleQuestions() {
  // Kompakte Schnell-Chips nur noch im Vergleichsmodus
  els.compareSamples.innerHTML = "";
  for (const q of SAMPLE_QUESTIONS) {
    const pill = document.createElement("button");
    pill.type = "button";
    pill.className = "sample-pill";
    pill.textContent = q;
    pill.addEventListener("click", () => {
      els.compareInput.value = q;
      updateNewCompareBtn();
      els.compareInput.focus();
    });
    els.compareSamples.appendChild(pill);
  }
}

function appendUserBubble(text) {
  const el = document.createElement("div");
  el.className = "msg msg--user";
  el.textContent = text;
  els.chatMessages.appendChild(el);
  els.newChatBtn.disabled = false;
  el.scrollIntoView({ behavior: "smooth", block: "start" });
  return el;
}

function appendErrorBubble(message, modelId = null) {
  const el = document.createElement("div");
  el.className = "msg msg--error";
  els.newChatBtn.disabled = false;

  const text = document.createElement("div");
  text.textContent = message;
  el.appendChild(text);

  if (modelId) {
    const m = getModelById(modelId);
    if (m && m.kind === "local" && m.status === "offline") {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn--ghost btn--sm";
      btn.style.marginTop = "8px";
      btn.textContent = `${m.label} jetzt aktivieren`;
      btn.addEventListener("click", () => handleActivateModel(m.id));
      el.appendChild(btn);
    }
  }

  els.chatMessages.appendChild(el);
  if (!appState.userScrolledDuringLoad) {
    el.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
}

function startChatLoading(model) {
  appState.busy = true;
  els.sendBtn.disabled = true;
  els.chatInput.disabled = true;

  els.loadingModelName.textContent = model ? model.label : appState.activeModelId;
  els.loadingTimer.textContent = "0:00";
  els.loadingHint.textContent = "";

  els.chatLoading.classList.remove("hidden");

  let elapsed = 0;
  clearInterval(appState.chatTimerInterval);
  appState.chatTimerInterval = setInterval(() => {
    elapsed += 1;
    els.loadingTimer.textContent = formatElapsed(elapsed);
    if (elapsed === 45) {
      els.loadingHint.textContent = t("slowHint");
    }
  }, 1000);
}

function stopChatLoading() {
  appState.busy = false;
  els.sendBtn.disabled = false;
  els.chatInput.disabled = false;
  els.chatLoading.classList.add("hidden");
  clearInterval(appState.chatTimerInterval);
  appState.chatTimerInterval = null;
  appState.chatAbortController = null;
  els.chatInput.focus({ preventScroll: true });
}

function markModelOfflineAfterTimeout(modelId) {
  const m = getModelById(modelId);
  if (m && m.kind === "local") {
    m.status = "offline";
    renderModels();
  }
}

function clearOpenOffers() {
  els.chatMessages.querySelectorAll(".offer-bar").forEach((bar) => bar.remove());
}

async function submitChatMessage(rawText, offerId = null) {
  const text = rawText.trim();
  if (!text || appState.busy) return;

  clearOpenOffers();
  appState.userScrolledDuringLoad = false;

  const model = getModelById(appState.activeModelId);
  const userEl = appendUserBubble(text);
  if (!offerId) {
    els.chatInput.value = "";
    updateCharCounter();
  }

  const controller = new AbortController();
  appState.chatAbortController = controller;
  startChatLoading(model);

  try {
    const response = await sendChat(
      {
        message: text,
        model: appState.activeModelId,
        session_id: appState.sessionId,
        offer_id: offerId,
      },
      controller.signal
    );

    if (response.session_id) {
      appState.sessionId = response.session_id;
    }

    const msgEl = buildAssistantMessageElement(
      response,
      model ? model.label : response.model,
      (offer) => submitChatMessage(offer.label, offer.id)
    );
    els.chatMessages.appendChild(msgEl);

    // Nur scrollen, wenn der Nutzer nicht selbst gescrollt hat:
    // Passt Frage + Antwort zusammen ins Fenster, kurz nachführen; bei langen Antworten
    // bleibt die Frage oben stehen und der Anfang der Antwort direkt sichtbar.
    if (!appState.userScrolledDuringLoad) {
      const composerEl = els.chatForm.closest(".composer-shell");
      const composerH = composerEl ? composerEl.offsetHeight : 100;
      const availableH = window.innerHeight - composerH - 40;
      const combinedH = userEl.offsetHeight + msgEl.offsetHeight + 16;
      if (combinedH <= availableH) {
        msgEl.scrollIntoView({ behavior: "smooth", block: "nearest" });
      } else {
        userEl.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    }
  } catch (err) {
    if (err?.name === "AbortError") {
      appendErrorBubble(t("aborted"));
    } else if (err instanceof ApiError) {
      if (err.code === "model_timeout") {
        markModelOfflineAfterTimeout(appState.activeModelId);
      }
      appendErrorBubble(
        err.message,
        err.code === "model_not_ready" || err.code === "model_timeout"
          ? appState.activeModelId
          : null
      );
    } else {
      appendErrorBubble(t("unexpectedError"));
    }
  } finally {
    stopChatLoading();
  }
}

function disarmNewChat() {
  appState.newChatArmed = false;
  clearTimeout(appState.newChatArmTimer);
  appState.newChatArmTimer = null;
  els.newChatBtn.classList.remove("btn--confirm-danger");
  els.newChatBtn.textContent = t("newChat");
}

async function handleNewChat() {
  if (els.chatMessages.children.length === 0) return;

  // Zwei-Klick-Schutz: 1. Klick fragt 4 Sekunden lang "Wirklich leeren?"
  if (!appState.newChatArmed) {
    appState.newChatArmed = true;
    els.newChatBtn.classList.add("btn--confirm-danger");
    els.newChatBtn.textContent = t("newChatConfirm");
    clearTimeout(appState.newChatArmTimer);
    appState.newChatArmTimer = setTimeout(disarmNewChat, 4000);
    return;
  }

  disarmNewChat();

  if (appState.busy && appState.chatAbortController) {
    appState.chatAbortController.abort();
  }

  const oldSessionId = appState.sessionId;
  appState.sessionId = null;
  els.chatMessages.innerHTML = "";
  els.newChatBtn.disabled = true;

  if (oldSessionId) {
    try {
      await deleteSession(oldSessionId);
    } catch {
      // still abfangen
    }
  }
}

function updateCharCounter() {
  const len = els.chatInput.value.length;
  els.charCounter.textContent = `${len} / 1000`;
  els.charCounter.classList.toggle("hidden", len < 700);
}

// ============================================================================
// Spracheingabe (Browser Web Speech API — Speech-to-Text, ohne Backend)
// ============================================================================

function initSpeechInput() {
  const SpeechRecognition =
    window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition || !els.micBtn) return;

  els.micBtn.classList.remove("hidden");
  let recognition = null;
  let listening = false;
  let baseText = "";

  const stopListening = () => {
    listening = false;
    els.micBtn.classList.remove("is-listening");
    els.micBtn.title = t("micTitle");
    els.micBtn.setAttribute("aria-label", t("micTitle"));
    if (recognition) {
      try {
        recognition.stop();
      } catch {
        // ignorieren
      }
      recognition = null;
    }
  };

  els.micBtn.addEventListener("click", () => {
    if (listening) {
      stopListening();
      return;
    }
    if (els.chatInput.disabled) return;

    try {
      recognition = new SpeechRecognition();
      recognition.lang = getLang() === "en" ? "en-US" : "de-DE";
      recognition.interimResults = true;
      recognition.continuous = false;

      baseText = els.chatInput.value.trim();
      listening = true;
      els.micBtn.classList.add("is-listening");
      els.micBtn.title = t("micListening");
      els.micBtn.setAttribute("aria-label", t("micListening"));

      recognition.onresult = (event) => {
        let transcript = "";
        for (let i = 0; i < event.results.length; i += 1) {
          transcript += event.results[i][0].transcript;
        }
        const combined = baseText ? `${baseText} ${transcript.trim()}` : transcript.trim();
        els.chatInput.value = combined.slice(0, 1000);
        updateCharCounter();
      };

      recognition.onerror = () => {
        stopListening();
        showBanner("warn", t("micError"));
      };

      recognition.onend = () => {
        stopListening();
        els.chatInput.focus();
      };

      recognition.start();
    } catch {
      stopListening();
      showBanner("warn", t("micError"));
    }
  });
}

// ============================================================================
// Ansicht 2: Vergleichsmodus (Pipeline über /api/models/{id}/activate + /api/compare)
// ============================================================================

function sleepAbortable(ms, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(new DOMException("Abgebrochen", "AbortError"));
      return;
    }
    const timer = setTimeout(() => {
      if (signal) signal.removeEventListener("abort", onAbort);
      resolve();
    }, ms);
    const onAbort = () => {
      clearTimeout(timer);
      reject(new DOMException("Abgebrochen", "AbortError"));
    };
    if (signal) signal.addEventListener("abort", onAbort, { once: true });
  });
}

function updateComparePipelineNote() {
  if (!els.comparePipelineNote) return;
  const selected = appState.models.filter((m) => appState.compareSelectedIds.has(m.id));
  const selectedLocals = selected.filter((m) => m.kind === "local");
  const needsPipeline =
    selectedLocals.length > 1 || selectedLocals.some((m) => m.status !== "ready");

  if (needsPipeline) {
    els.comparePipelineNote.textContent = t("comparePipelineNote");
    els.comparePipelineNote.classList.remove("hidden");
  } else {
    els.comparePipelineNote.classList.add("hidden");
  }
}

function renderCompareModelChecks() {
  els.compareModelChecks.innerHTML = "";
  for (const model of appState.models) {
    const label = document.createElement("label");
    label.className = "model-check";

    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.value = model.id;
    cb.checked = appState.compareSelectedIds.has(model.id);
    cb.disabled = Boolean(appState.compareBusy);
    cb.addEventListener("change", () => {
      if (cb.checked) {
        appState.compareSelectedIds.add(model.id);
      } else {
        appState.compareSelectedIds.delete(model.id);
      }
      updateComparePipelineNote();
    });

    const dot = document.createElement("span");
    dot.className = `status-dot status-dot--${model.status}`;
    dot.setAttribute("aria-hidden", "true");

    const name = document.createElement("span");
    name.textContent = model.label;

    label.appendChild(cb);
    label.appendChild(dot);
    label.appendChild(name);
    els.compareModelChecks.appendChild(label);
  }
  updateComparePipelineNote();
}

function setCompareProgress(percent, stepText, hintText = "") {
  const clamped = Math.max(4, Math.min(100, Math.round(percent)));
  if (els.compareProgressFill) {
    els.compareProgressFill.style.width = `${clamped}%`;
    const bar = els.compareProgressFill.parentElement;
    if (bar) bar.setAttribute("aria-valuenow", String(clamped));
  }
  if (els.compareStepLabel) {
    els.compareStepLabel.textContent = stepText;
  }
  if (els.compareLoadingHint) {
    els.compareLoadingHint.textContent = hintText;
  }
}

function startCompareLoading() {
  appState.compareBusy = true;
  els.compareSubmitBtn.disabled = true;
  els.compareInput.disabled = true;
  els.compareError.classList.add("hidden");
  els.compareTimer.textContent = "0:00";
  setCompareProgress(6, t("compareRunning"), "");
  els.compareLoading.classList.remove("hidden");
  renderModels();

  let elapsed = 0;
  clearInterval(appState.compareTimerInterval);
  appState.compareTimerInterval = setInterval(() => {
    elapsed += 1;
    els.compareTimer.textContent = formatElapsed(elapsed);
  }, 1000);
}

function updateNewCompareBtn() {
  if (!els.newCompareBtn) return;
  const hasContent =
    els.compareResults.children.length > 0 ||
    !els.compareError.classList.contains("hidden") ||
    els.compareInput.value.trim().length > 0 ||
    appState.compareBusy;
  els.newCompareBtn.disabled = !hasContent;
}

function handleNewCompare() {
  if (appState.compareBusy && appState.compareAbortController) {
    appState.compareAbortController.abort();
  }
  els.compareResults.innerHTML = "";
  els.compareError.classList.add("hidden");
  els.compareError.textContent = "";
  els.compareInput.value = "";
  updateNewCompareBtn();
  els.compareInput.focus();
}

function stopCompareLoading() {
  appState.compareBusy = false;
  els.compareSubmitBtn.disabled = false;
  els.compareInput.disabled = false;
  els.compareLoading.classList.add("hidden");
  clearInterval(appState.compareTimerInterval);
  appState.compareTimerInterval = null;
  appState.compareAbortController = null;
  renderModels();
  updateNewCompareBtn();
}

async function activateAndWaitForModel(modelId, signal) {
  stopModelPolling();
  await activateModel(modelId);
  appState.models.forEach((item) => {
    if (item.kind === "local") {
      item.status = item.id === modelId ? "loading" : "offline";
      item.error = null;
    }
  });
  renderModels();

  const startedAt = Date.now();
  while (true) {
    await sleepAbortable(MODEL_POLL_INTERVAL_MS, signal);
    const data = await getModels();
    appState.models = data.models || [];
    const target = getModelById(modelId);
    renderModels();

    if (target && target.status === "ready") {
      return target;
    }
    if (target && target.error) {
      throw new ApiError("model_failed", target.error, 502);
    }
    if (target && target.status === "offline") {
      throw new ApiError("model_failed", t("modelFailedBanner", target.label), 502);
    }
    if (Date.now() - startedAt > MODEL_POLL_TIMEOUT_MS) {
      throw new ApiError(
        "timeout",
        t("modelTimeoutBanner", target ? target.label : modelId),
        504
      );
    }
  }
}

async function handleCompareSubmit(e) {
  e.preventDefault();
  if (appState.compareBusy) return;

  const message = els.compareInput.value.trim();
  const selectedModels = appState.models.filter((m) =>
    appState.compareSelectedIds.has(m.id)
  );

  if (!message) {
    els.compareError.textContent = t("compareNeedMsg");
    els.compareError.classList.remove("hidden");
    return;
  }

  if (selectedModels.length === 0) {
    els.compareError.textContent = t("compareNeedModel");
    els.compareError.classList.remove("hidden");
    return;
  }

  // Reihenfolge: zuerst bereits bereite Modelle (Cloud, dann aktives lokales),
  // danach die übrigen lokalen Modelle nacheinander — spart einen Modellwechsel.
  const queue = [
    ...selectedModels.filter((m) => m.kind === "cloud"),
    ...selectedModels.filter((m) => m.kind === "local" && m.status === "ready"),
    ...selectedModels.filter((m) => m.kind === "local" && m.status !== "ready"),
  ].map((m) => m.id);

  const controller = new AbortController();
  appState.compareAbortController = controller;
  els.compareResults.innerHTML = "";
  startCompareLoading();

  const total = queue.length;

  try {
    for (let idx = 0; idx < total; idx += 1) {
      if (controller.signal.aborted) {
        throw new DOMException("Abgebrochen", "AbortError");
      }

      const modelId = queue[idx];
      let modelObj = getModelById(modelId);
      const label = modelObj ? modelObj.label : modelId;
      const stepHeader = t("compareStepProgress", idx + 1, total, label);

      // Lokales Modell bei Bedarf automatisch laden (entlädt vorheriges lokales Modell)
      if (modelObj && modelObj.kind === "local" && modelObj.status !== "ready") {
        setCompareProgress(
          ((idx + 0.15) / total) * 100,
          stepHeader,
          t("comparePhaseLoading", label)
        );
        try {
          modelObj = await activateAndWaitForModel(modelId, controller.signal);
        } catch (loadErr) {
          if (loadErr?.name === "AbortError") throw loadErr;
          const errEntry = {
            model: modelId,
            ok: false,
            error: {
              code: loadErr?.code || "model_failed",
              message: t("compareLoadFailed", label, loadErr?.message || "Unbekannter Fehler"),
            },
          };
          els.compareResults.appendChild(
            buildCompareColumnElement(errEntry, modelObj, handleActivateModel)
          );
          continue;
        }
      }

      // Modell abfragen
      setCompareProgress(
        ((idx + 0.55) / total) * 100,
        stepHeader,
        t("comparePhaseQuerying", label)
      );

      try {
        const data = await compareModels({ message, models: [modelId] }, controller.signal);
        const results = data?.results || [];
        const entry = results[0] || {
          model: modelId,
          ok: false,
          error: { code: "model_failed", message: t("compareNoAnswer") },
        };
        if (!entry.ok && entry.error?.code === "model_timeout") {
          markModelOfflineAfterTimeout(modelId);
        }
        const col = buildCompareColumnElement(entry, getModelById(modelId), handleActivateModel);
        els.compareResults.appendChild(col);
      } catch (queryErr) {
        if (queryErr?.name === "AbortError") throw queryErr;
        if (queryErr?.code === "model_timeout") {
          markModelOfflineAfterTimeout(modelId);
        }
        const errEntry = {
          model: modelId,
          ok: false,
          error: {
            code: queryErr?.code || "model_failed",
            message: queryErr?.message || t("compareFailed"),
          },
        };
        els.compareResults.appendChild(
          buildCompareColumnElement(errEntry, getModelById(modelId), handleActivateModel)
        );
      }

      setCompareProgress(((idx + 1) / total) * 100, stepHeader, "");
    }
  } catch (err) {
    if (err?.name === "AbortError") {
      els.compareError.textContent = t("compareAborted");
      els.compareError.classList.remove("hidden");
    } else {
      els.compareError.textContent = err?.message || t("compareFailed");
      els.compareError.classList.remove("hidden");
    }
  } finally {
    stopCompareLoading();
  }
}

// ============================================================================
// Ansicht 3: Terminübersicht (GET /api/events)
// ============================================================================

async function loadEventsList() {
  els.eventsError.classList.add("hidden");
  els.evSubmitBtn.disabled = true;
  els.eventsSummary.textContent = "Lädt…";

  const params = {
    date: els.evDate.value || null,
    date_from: els.evDate.value ? null : els.evDateFrom.value || null,
    date_to: els.evDate.value ? null : els.evDateTo.value || null,
    house: els.evHouse.value || null,
    status: els.evStatus.value || null,
    kind: els.evKind.value || null,
  };

  try {
    const data = await getEvents(params);
    appState.eventsLoadedOnce = true;

    const events = data?.events || [];
    const count = typeof data?.count === "number" ? data.count : events.length;
    const truncNote = data?.truncated ? " (gekürzt)" : "";
    els.eventsSummary.textContent = `${count} Termine${truncNote}`;

    if (events.length === 0) {
      const isMock = Boolean(appState.health?.mock) || isFrontendMockActive();
      els.eventsList.innerHTML = `
        <div class="events-empty">
          Keine Termine für diesen Filter gefunden.
          ${
            isMock
              ? "<br>Hinweis (Mock-Modus): Im Mock liegen nur die 5 Ohnsorg-Termine vom 05.12.2026."
              : ""
          }
        </div>
      `;
      return;
    }

    els.eventsList.innerHTML = events.map(renderTicketCard).join("");
  } catch (err) {
    els.eventsSummary.textContent = "Fehler";
    els.eventsError.textContent = err.message || "Termine konnten nicht geladen werden.";
    els.eventsError.classList.remove("hidden");
  } finally {
    els.evSubmitBtn.disabled = false;
  }
}

function resetEventsFilters() {
  els.evDate.value = "";
  els.evDateFrom.value = "";
  els.evDateTo.value = "";
  els.evHouse.value = "";
  els.evStatus.value = "";
  els.evKind.value = "";
  loadEventsList();
}

// ============================================================================
// Ansichten-Wechsel & Events
// ============================================================================

function switchView(viewName) {
  if (!els.views[viewName]) return;
  appState.view = viewName;

  els.tabButtons.forEach((btn) => {
    btn.classList.toggle("is-active", btn.dataset.view === viewName);
  });

  Object.entries(els.views).forEach(([key, section]) => {
    section.classList.toggle("hidden", key !== viewName);
    section.classList.toggle("is-active", key === viewName);
  });

  if (viewName === "events" && !appState.eventsLoadedOnce) {
    loadEventsList();
  }
}

function bindEvents() {
  els.themeToggle.addEventListener("click", () => {
    const current = document.documentElement.getAttribute("data-theme");
    applyTheme(current === "dark" ? "light" : "dark");
  });

  els.langToggle.addEventListener("click", () => {
    setLang(getLang() === "de" ? "en" : "de");
    applyLanguageUi();
  });

  els.infoBtn.addEventListener("click", openInfoModal);
  els.infoCloseBtn.addEventListener("click", closeInfoModal);
  els.infoModal.addEventListener("click", (e) => {
    if (e.target === els.infoModal) closeInfoModal();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !els.infoModal.classList.contains("hidden")) {
      closeInfoModal();
    }
  });

  els.tabButtons.forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

  // Chat
  els.chatForm.addEventListener("submit", (e) => {
    e.preventDefault();
    submitChatMessage(els.chatInput.value);
  });

  els.chatInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submitChatMessage(els.chatInput.value);
    }
  });

  els.chatInput.addEventListener("input", updateCharCounter);

  els.cancelChatBtn.addEventListener("click", () => {
    if (appState.chatAbortController) {
      appState.chatAbortController.abort();
    }
  });

  els.newChatBtn.addEventListener("click", handleNewChat);
  initSpeechInput();

  // Wenn der Nutzer waehrend des Ladens manuell scrollt, nicht mehr automatisch springen
  const markManualScroll = () => {
    if (appState.busy) {
      appState.userScrolledDuringLoad = true;
    }
  };
  window.addEventListener("wheel", markManualScroll, { passive: true });
  window.addEventListener("touchmove", markManualScroll, { passive: true });
  window.addEventListener("keydown", (e) => {
    if (
      appState.busy &&
      ["ArrowUp", "ArrowDown", "PageUp", "PageDown", "Home", "End", " "].includes(e.key)
    ) {
      appState.userScrolledDuringLoad = true;
    }
  });

  // Vergleich
  els.compareForm.addEventListener("submit", handleCompareSubmit);
  els.compareInput.addEventListener("input", updateNewCompareBtn);
  els.newCompareBtn.addEventListener("click", handleNewCompare);
  els.cancelCompareBtn.addEventListener("click", () => {
    if (appState.compareAbortController) {
      appState.compareAbortController.abort();
    }
  });

  // Termine
  els.eventsForm.addEventListener("submit", (e) => {
    e.preventDefault();
    loadEventsList();
  });
  els.evResetBtn.addEventListener("click", resetEventsFilters);

  // "12 Bühnen"-Dropdown beim Klick außerhalb schließen
  document.addEventListener("click", (e) => {
    if (els.housesDropdown.open && !els.housesDropdown.contains(e.target)) {
      els.housesDropdown.open = false;
    }
  });

  // Verschobene Kacheln zurücksetzen
  els.resetLayoutBtn.addEventListener("click", () => {
    resetAllDragged((hasMoved) => {
      els.resetLayoutBtn.classList.toggle("hidden", !hasMoved);
    });
  });
}

// Start
initLang();
initTheme();
applyLanguageUi();
renderHousesMenu([]);
renderSampleQuestions();
bindEvents();
initDraggable((hasMoved) => {
  els.resetLayoutBtn.classList.toggle("hidden", !hasMoved);
});
loadInitialData();
