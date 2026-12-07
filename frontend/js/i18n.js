/**
 * Zentrale Sprachdatei (DE / EN) für die Theaterbot-Oberfläche.
 * Hinweis: Backend-Antworttexte bleiben in der Sprache der API;
 * im englischen Modus wird transparent darauf hingewiesen, dass Abfragen aktuell für Deutsch optimiert sind.
 */

const TRANSLATIONS = {
  de: {
    brandKicker: "HAMBURG // SPIELZEIT 26/27 //",
    housesWord: "BÜHNEN",
    housesMenuHead: "Enthaltene Theaterhäuser (öffnet in neuem Tab)",
    resetLayout: "Anordnung zurücksetzen",
    infoBtn: "Info",
    themeToLight: "Hell",
    themeToDark: "Dunkel",
    tabChat: "Chat",
    tabCompare: "Vergleich",
    tabEvents: "Termine",
    modelsLoading: "Modelle werden geladen…",
    modelsEmpty: "Keine Modelle verfügbar",
    statusReady: "bereit",
    statusLoading: "lädt…",
    statusOffline: "offline",
    activateBtn: "Aktivieren",
    activateNow: (label) => `${label} jetzt aktivieren`,
    modelLoadingBanner: (label) => `${label} wird geladen…`,
    modelTimeoutBanner: (label) =>
      `Das Laden von ${label} hat das Zeitlimit von 180 Sekunden überschritten.`,
    modelFailedBanner: (label) => `${label} konnte nicht gestartet werden.`,
    activeModelPrefix: "AKTIVES MODELL //",
    newChat: "Neues Gespräch",
    newChatConfirm: "Wirklich leeren?",
    modelWorking: "RECHNET…",
    cancel: "Abbrechen",
    slowHint: "Das dauert etwas länger, das Modell arbeitet noch.",
    chatPlaceholder:
      "Frag nach Programm, Vorstellungen, Spielorten oder Kartenstatus der 12 Hamburger Bühnen…",
    chatLockedPlaceholder: "Lokales Modell wird gerade geladen — Chat ist kurz gesperrt…",
    sendBtn: "Absenden",
    micTitle: "Frage einsprechen",
    micListening: "Hört zu… (klicken zum Stoppen)",
    micError: "Spracheingabe konnte nicht gestartet werden (Mikrofon-Freigabe prüfen).",
    aborted: "Anfrage wurde abgebrochen.",
    unexpectedError: "Unerwarteter Fehler bei der Anfrage.",
    // Vergleich
    compareKicker: "DIREKTER VERGLEICH // POST /API/COMPARE",
    compareTitle: "EINE FRAGE — MEHRERE MODELLE",
    comparePlaceholder: "Frage für alle gewählten Modelle eingeben…",
    compareBtn: "Vergleichen",
    compareReset: "Neuer Vergleich",
    compareRunning: "VERGLEICH LÄUFT…",
    compareNeedMsg: "Bitte gib zuerst eine Frage ein.",
    compareNeedModel: "Bitte wähle mindestens ein Modell für den Vergleich aus.",
    compareAborted: "Vergleich wurde abgebrochen.",
    compareFailed: "Vergleich fehlgeschlagen.",
    compareErrTitle: "Fehler",
    compareNoAnswer: "Modell hat nicht geantwortet.",
    comparePipelineNote:
      "Pipeline-Modus: Auf diesem Rechner läuft immer nur ein lokales Modell gleichzeitig im Arbeitsspeicher. Die gewählten Modelle werden automatisch nacheinander geladen, abgefragt und sofort angezeigt — das dauert bei mehreren lokalen Modellen einige Minuten.",
    compareStepProgress: (cur, total, label) => `MODELL ${cur} VON ${total} // ${label}`,
    comparePhaseLoading: (label) =>
      `${label} wird in den Arbeitsspeicher geladen (vorheriges lokales Modell wird entladen)…`,
    comparePhaseQuerying: (label) => `${label} erstellt Antwort…`,
    compareLoadFailed: (label, reason) => `${label} konnte nicht geladen werden: ${reason}`,
    offerActionPrefix: "Vorschlag übernehmen:",
    // Termine
    eventsKicker: "DIREKTZUGRIFF // OHNE SPRACHMODELL",
    eventsTitle: "TERMINÜBERSICHT",
    eventsNotLoaded: "Noch nicht geladen",
    eventsLoading: "Lädt…",
    eventsCount: (n, trunc) => `${n} Termine${trunc ? " (gekürzt)" : ""}`,
    eventsError: "Fehler",
    eventsLoadFailed: "Termine konnten nicht geladen werden.",
    eventsEmpty: "Keine Termine für diesen Filter gefunden.",
    eventsEmptyMock: "Hinweis (Mock-Modus): Im Mock liegen nur die 5 Ohnsorg-Termine vom 05.12.2026.",
    fieldDate: "Datum (einzelner Tag)",
    fieldFrom: "Von",
    fieldTo: "Bis",
    fieldHouse: "Haus",
    fieldAllHouses: (n) => `Alle ${n} Häuser`,
    fieldStatus: "Kartenstatus",
    fieldAllStatuses: "Alle Status",
    fieldKind: "Art",
    fieldAllKinds: "Alle Arten",
    eventsSubmit: "Termine laden",
    eventsReset: "Zurücksetzen",
    // Status & Arten & Chips
    ticketAvailable: "Karten verfügbar",
    ticketLow: "Nur noch Restkarten",
    ticketSoldout: "Ausverkauft",
    ticketUnknown: "Status unbekannt",
    kindSonst: "Sonstige Veranstaltung",
    kindGasp: "Gastspiel-Vorstellung",
    chipHouse: "Haus",
    chipDate: "Datum",
    chipRange: "Zeitraum",
    chipFrom: "ab",
    chipTo: "bis",
    chipTime: "Uhrzeit",
    chipProduction: "Produktion",
    chipStatus: "Status",
    chipKind: "Art",
    chipTour: "Gastspiel",
    answeredPython: "Antwort direkt aus den Daten",
    answeredModel: "Antwort vom Modell",
    durationLabel: "Dauer",
    waitedLabel: (s) => `wartete ${Math.round(s)} s auf ein anderes Modell`,
    modelLabel: "Modell",
    sourcesHeading: (n) => `Fundstellen (${n})`,
    quickSourcesLabel: "Quellen:",
    openLink: "Link öffnen",
    expandAnswer: "Vollständige Antwort anzeigen",
    collapseAnswer: "Weniger anzeigen",
    staleData: (shortDate) => `Daten vom ${shortDate}`,
    noDate: "Ohne Datum",
    pieceInfo: "Stückinfo",
    untitled: "Ohne Titel",
    timeUnit: "Uhr",
    // Info-Fenster
    infoKicker: "ÜBER DAS PROJEKT",
    infoTitle: "HAMBURGER THEATERBOT",
    infoClose: "Schließen",
    infoSections: [
      {
        heading: "Worum es geht",
        body: "Ein lokaler Spielplan-Assistent für 12 Hamburger Theaterhäuser — entstanden als Studien- und Spaßprojekt im AI-Engineering-Modul. Ziel ist ein ehrlicher Praxistest: Wie gut schlagen sich lokale europäische Sprachmodelle auf einem normalen 16-GB-MacBook im Vergleich zu einem Cloud-Modell?",
      },
      {
        heading: "Wie die Antworten entstehen",
        body: "Der Bot kombiniert eine deterministische Python-Schicht (Filter nach Datum, Haus, Uhrzeit und Zählungen direkt auf den Daten) mit Sprachmodellen (Claude Haiku in der Cloud sowie Apertus 8B von ETH Zürich/EPFL, EuroLLM 9B und Ministral 3 8B lokal über llama.cpp). Unter jeder Antwort siehst du, ob sie direkt aus den Daten oder vom Modell formuliert wurde.",
      },
      {
        heading: "Ehrliche Grenzen heute",
        body: "Abgedeckt sind ausschließlich die 12 verlinkten Hamburger Bühnen (keine Anfahrtsinfos, keine Termine vor dem ersten Datenabruf). Die Abfrageregeln sind derzeit auf Deutsch optimiert; englische Fragen funktionieren noch nicht zuverlässig.",
      },
      {
        heading: "Ausblick",
        body: "Die Architektur ist so angelegt, dass sie sich leicht ausbauen lässt: tägliche automatische Abrufe, ein wachsendes Archiv über mehrere Spielzeiten (z. B. Premieren- und Ausverkaufsverläufe), englische Abfrageregeln und weitere Städte.",
      },
    ],
    infoRepoLabel: "Code auf GitHub ansehen",
  },

  en: {
    brandKicker: "HAMBURG // SEASON 26/27 //",
    housesWord: "THEATRES",
    housesMenuHead: "Included Hamburg theatres (opens in new tab)",
    resetLayout: "Reset layout",
    infoBtn: "About",
    themeToLight: "Light",
    themeToDark: "Dark",
    tabChat: "Chat",
    tabCompare: "Compare",
    tabEvents: "Schedule",
    modelsLoading: "Loading models…",
    modelsEmpty: "No models available",
    statusReady: "ready",
    statusLoading: "loading…",
    statusOffline: "offline",
    activateBtn: "Activate",
    activateNow: (label) => `Activate ${label} now`,
    modelLoadingBanner: (label) => `Loading ${label}…`,
    modelTimeoutBanner: (label) =>
      `Loading ${label} exceeded the 180-second timeout.`,
    modelFailedBanner: (label) => `Failed to start ${label}.`,
    activeModelPrefix: "ACTIVE MODEL //",
    newChat: "New chat",
    newChatConfirm: "Clear chat?",
    modelWorking: "WORKING…",
    cancel: "Cancel",
    slowHint: "Taking a little longer — the model is still working.",
    chatPlaceholder:
      "Ask about schedules, venues, or tickets… (Tip: queries currently work best in German — English query support coming later)",
    chatLockedPlaceholder: "Local model is loading — chat temporarily paused…",
    sendBtn: "Send",
    micTitle: "Dictate question",
    micListening: "Listening… (click to stop)",
    micError: "Could not start voice input (please check microphone permission).",
    aborted: "Request cancelled.",
    unexpectedError: "Unexpected error during request.",
    // Compare
    compareKicker: "SIDE BY SIDE // POST /API/COMPARE",
    compareTitle: "ONE QUESTION — MULTIPLE MODELS",
    comparePlaceholder: "Enter a question for all selected models (German works best)…",
    compareBtn: "Compare",
    compareReset: "New comparison",
    compareRunning: "COMPARING…",
    compareNeedMsg: "Please enter a question first.",
    compareNeedModel: "Please select at least one model to compare.",
    compareAborted: "Comparison cancelled.",
    compareFailed: "Comparison failed.",
    compareErrTitle: "Error",
    compareNoAnswer: "Model did not respond.",
    comparePipelineNote:
      "Pipeline mode: Only one local model fits in memory at a time on this machine. Selected models will be loaded, queried, and shown sequentially — this takes a few minutes when comparing multiple local models.",
    compareStepProgress: (cur, total, label) => `MODEL ${cur} OF ${total} // ${label}`,
    comparePhaseLoading: (label) =>
      `Loading ${label} into memory (unloading previous local model)…`,
    comparePhaseQuerying: (label) => `${label} is generating a reply…`,
    compareLoadFailed: (label, reason) => `Failed to load ${label}: ${reason}`,
    offerActionPrefix: "Accept suggestion:",
    // Schedule
    eventsKicker: "DIRECT LOOKUP // NO LLM",
    eventsTitle: "SCHEDULE BROWSER",
    eventsNotLoaded: "Not loaded yet",
    eventsLoading: "Loading…",
    eventsCount: (n, trunc) => `${n} events${trunc ? " (truncated)" : ""}`,
    eventsError: "Error",
    eventsLoadFailed: "Failed to load events.",
    eventsEmpty: "No events found for this filter.",
    eventsEmptyMock: "Mock mode note: Only the 5 Ohnsorg events on 2026-12-05 are present in mock mode.",
    fieldDate: "Date (single day)",
    fieldFrom: "From",
    fieldTo: "To",
    fieldHouse: "Theatre",
    fieldAllHouses: (n) => `All ${n} theatres`,
    fieldStatus: "Ticket status",
    fieldAllStatuses: "All statuses",
    fieldKind: "Event type",
    fieldAllKinds: "All types",
    eventsSubmit: "Load schedule",
    eventsReset: "Reset",
    // Status & Types & Chips
    ticketAvailable: "Tickets available",
    ticketLow: "Few tickets left",
    ticketSoldout: "Sold out",
    ticketUnknown: "Status unknown",
    kindSonst: "Special event",
    kindGasp: "Guest performance",
    chipHouse: "Theatre",
    chipDate: "Date",
    chipRange: "Range",
    chipFrom: "from",
    chipTo: "until",
    chipTime: "Time",
    chipProduction: "Production",
    chipStatus: "Status",
    chipKind: "Type",
    chipTour: "Guest performance",
    answeredPython: "Answered directly from data",
    answeredModel: "Answered by model",
    durationLabel: "Duration",
    waitedLabel: (s) => `waited ${Math.round(s)} s for another model`,
    modelLabel: "Model",
    sourcesHeading: (n) => `Sources (${n})`,
    quickSourcesLabel: "Sources:",
    openLink: "Open link",
    expandAnswer: "Show full answer",
    collapseAnswer: "Show less",
    staleData: (shortDate) => `Data from ${shortDate}`,
    noDate: "No date",
    pieceInfo: "Production info",
    untitled: "Untitled",
    timeUnit: "",
    // About modal
    infoKicker: "ABOUT THIS PROJECT",
    infoTitle: "HAMBURG THEATRE BOT",
    infoClose: "Close",
    infoSections: [
      {
        heading: "What this is",
        body: "A local RAG schedule assistant over the public calendars of 12 Hamburg theatres — built as a bootcamp & fun experiment. The real goal is an honest benchmark: how well do local European language models on a regular 16 GB MacBook hold up against a US cloud model?",
      },
      {
        heading: "How answers are built",
        body: "The bot combines deterministic Python rules (filtering by date, theatre, time, and counts directly on the data) with language models (Claude Haiku in the cloud vs. Apertus 8B from ETH Zürich/EPFL, EuroLLM 9B, and Ministral 3 8B running locally via llama.cpp). Each answer clearly shows whether it came directly from the data or from the model.",
      },
      {
        heading: "Honest limitations today",
        body: "Covers only the 12 linked Hamburg theatres (no transit directions, no past events before the first snapshot). Query rules are currently tuned for German — English questions are not yet optimized and will be added later.",
      },
      {
        heading: "Where this could go",
        body: "Designed to grow into a full archive: daily automated snapshots, multi-season history (tracking premieres and sell-outs over time), native English query rules, and additional cities.",
      },
    ],
    infoRepoLabel: "View code on GitHub",
  },
};

let currentLang = "de";

export function initLang() {
  try {
    const saved = localStorage.getItem("theaterbot_lang");
    currentLang = saved === "en" ? "en" : "de";
  } catch {
    currentLang = "de";
  }
  document.documentElement.lang = currentLang;
  return currentLang;
}

export function getLang() {
  return currentLang;
}

export function setLang(lang) {
  currentLang = lang === "en" ? "en" : "de";
  document.documentElement.lang = currentLang;
  try {
    localStorage.setItem("theaterbot_lang", currentLang);
  } catch {
    // ignorieren
  }
  return currentLang;
}

export function t(key, ...args) {
  const dict = TRANSLATIONS[currentLang] || TRANSLATIONS.de;
  const val = dict[key] ?? TRANSLATIONS.de[key];
  if (typeof val === "function") return val(...args);
  return val ?? key;
}
