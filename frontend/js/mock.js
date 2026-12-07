/**
 * Kompakter Notfall-Mock für den Fall, dass das lokale Backend nicht läuft (?mock=1).
 * Quelle der Beispielantworten: docs/mock_responses.json (Version 0.1).
 * Standard im Betrieb ist immer das echte Backend (uvicorn api.app:app).
 */

const state = {
  models: [
    {
      id: "haiku",
      label: "Claude Haiku 5.5",
      kind: "cloud",
      status: "ready",
      open_weights: false,
      detail: null,
      note: "Referenzmodell über die Anthropic-API",
      error: null,
    },
    {
      id: "apertus",
      label: "Apertus 8B",
      kind: "local",
      status: "ready",
      open_weights: true,
      detail: "Apertus-8B-Instruct-2509 (Q4_K_M)",
      note: "Schweizer, vollständig offenes Modell",
      error: null,
    },
    {
      id: "eurollm",
      label: "EuroLLM 9B",
      kind: "local",
      status: "offline",
      open_weights: true,
      detail: null,
      note: null,
      error: null,
    },
    {
      id: "ministral",
      label: "Ministral 3 8B",
      kind: "local",
      status: "offline",
      open_weights: true,
      detail: "Ministral-3-8B-Instruct-2512 (Q4_K_M)",
      note: "Französisches, offen gewichtetes Modell (Mistral AI)",
      error: null,
    },
  ],
};

function wait(ms, signal) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(resolve, ms);
    if (signal) {
      signal.addEventListener(
        "abort",
        () => {
          clearTimeout(timer);
          reject(new DOMException("Abgebrochen", "AbortError"));
        },
        { once: true }
      );
    }
  });
}

export async function mockGetHealth() {
  return {
    status: "ok",
    mock: true,
    data_snapshot: "2026-11-30",
    reference_date: "2026-11-30",
    documents: 2511,
    events: 2089,
    houses: [
      "Allee Theater / Hamburger Kammeroper (Hamburg)",
      "Altonaer Theater (Hamburg)",
      "Deutsches Schauspielhaus (Hamburg)",
      "Ernst Deutsch Theater (Hamburg)",
      "Hamburger Kammerspiele (Hamburg)",
      "Kampnagel (Hamburg)",
      "Komödie Winterhuder Fährhaus (Hamburg)",
      "Lichthof Theater (Hamburg)",
      "Ohnsorg-Theater (Hamburg)",
      "Staatsoper Hamburg",
      "Thalia Theater (Hamburg)",
      "monsun.theater (Hamburg)",
    ],
    history: { enabled: false, snapshots: 1, first_snapshot: "2026-11-30" },
  };
}

export async function mockGetModels() {
  return { models: state.models.map((m) => ({ ...m })) };
}

export async function mockActivateModel(id) {
  const target = state.models.find((m) => m.id === id);
  if (!target || target.kind === "cloud") {
    throw { code: "not_switchable", message: "Dieses Modell kann nicht lokal umgeschaltet werden." };
  }
  state.models.forEach((m) => {
    if (m.kind === "local") {
      m.status = m.id === id ? "loading" : "offline";
      m.error = null;
    }
  });
  setTimeout(() => {
    const current = state.models.find((m) => m.id === id);
    if (current && current.status === "loading") {
      current.status = "ready";
    }
  }, 4500);
  return { id, status: "loading" };
}

export async function mockChat({ message, model, session_id, offer_id = null }, signal) {
  const target = state.models.find((m) => m.id === model);
  if (!target || target.status !== "ready") {
    throw {
      code: "model_not_ready",
      message: `${target ? target.label : model} ist nicht geladen.`,
    };
  }

  await wait(model === "haiku" ? 900 : 2200, signal);

  if (offer_id === "offer_mock_week") {
    return {
      session_id: session_id || "s_mock_1",
      model,
      answer:
        "Hier sind die **6 Termine in der nächsten Woche** (07.12.–13.12.2026) im Altonaer Theater und Ohnsorg-Theater:\n\n1. **Zwerg Nase**, Mo 07.12., 11:00 Uhr, Ohnsorg-Theater\n2. **Altes Land**, Di 08.12., 19:00 Uhr, Ohnsorg-Theater\n3. **Extrawurst**, Mi 09.12., 19:30 Uhr, Altonaer Theater\n4. **Mord im Orientexpress**, Do 10.12., 19:30 Uhr, Altonaer Theater\n5. **Zwerg Nase**, Sa 12.12., 14:00 Uhr, Ohnsorg-Theater\n6. **De Ohnsorg-Wiehnachtsshow**, So 13.12., 19:00 Uhr, Ohnsorg-Theater",
      seconds: 0.8,
      data_snapshot: "2026-11-30",
      search_summary: "Gesucht: nächste Woche (07.12.–13.12.2026). 6 Termine gefunden.",
      filter: {
        source: "rules",
        answered_by: "python",
        needs_events: true,
        date_from: "2026-12-07",
        date_to: "2026-12-13",
        house: null,
        production: null,
        status: null,
        kind: null,
        on_tour: null,
        limit: null,
      },
      offer: null,
      sources: [],
    };
  }

  const lower = (message || "").toLowerCase();
  if (lower === "hallo" || lower === "moin") {
    return {
      session_id: session_id || "s_mock_1",
      model,
      answer: "Moin! Frag mich gern nach Terminen, Stücken oder Spielorten der 12 Hamburger Bühnen.",
      seconds: 0.3,
      data_snapshot: "2026-11-30",
      filter: { source: "rules", answered_by: "python" },
      offer: null,
      sources: [],
    };
  }

  if (lower.includes("morgen")) {
    const lines = [
      "10:00 Uhr: **Pettersson bekommt Weihnachtsbesuch** · Altonaer Theater",
      "11:00 Uhr: **Weihnachtsmärchen Zwerg Nase** · Ohnsorg-Theater",
      "12:30 Uhr: **Ronja Räubertochter** · Altonaer Theater",
      "13:30 Uhr: **Weihnachtsmärchen Zwerg Nase** · Ohnsorg-Theater",
      "14:00 Uhr: **Der Froschkönig – Küssen verboten** · Komödie Winterhuder Fährhaus",
      "14:30 Uhr: **Die Schöne und das Biest** · Allee Theater",
      "15:00 Uhr: **Ballettgespräch NEUE WELTEN** · Staatsoper Hamburg",
      "16:00 Uhr: **Weihnachtsmärchen Zwerg Nase** · Ohnsorg-Theater",
      "17:30 Uhr: **Ronja Räubertochter** · Altonaer Theater",
      "18:00 Uhr: **NEUE WELTEN** · Staatsoper Hamburg",
      "19:00 Uhr: **Altes Land** · Ohnsorg-Theater",
      "19:30 Uhr: **Der Vogelhändler** · Allee Theater",
      "19:30 Uhr: **Der Club der toten Dichter** · Altonaer Theater",
      "19:30 Uhr: **Der Tatortreiniger Staffel 2** · Hamburger Kammerspiele",
      "19:30 Uhr: **Laios** · Deutsches Schauspielhaus",
      "20:00 Uhr: **Draußen vor der Tür** · Thalia Theater",
      "20:00 Uhr: **Feierabend** · Thalia Theater (Gaußstraße)",
      "20:15 Uhr: **BEFORE WE ARE SWALLOWED [AGAIN]** · Lichthof Theater",
      "20:30 Uhr: **2:22 – Eine Geistergeschichte** · Komödie Winterhuder Fährhaus",
    ];
    return {
      session_id: session_id || "s_mock_1",
      model,
      answer: `19 Termine in Hamburg, morgen:\n\n${lines.map((l) => `- ${l}`).join("\n")}`,
      seconds: 0.9,
      data_snapshot: "2026-11-30",
      search_summary: "Gesucht: alle 12 Häuser · morgen. 19 Termine gefunden, die Liste ist vollständig.",
      filter: {
        source: "rules",
        answered_by: "python",
        needs_events: true,
        date_from: "2026-12-01",
        date_to: "2026-12-01",
      },
      offer: null,
      sources: [],
    };
  }

  if (lower.includes("angebot") || lower.includes("kinder")) {
    return {
      session_id: session_id || "s_mock_1",
      model,
      answer:
        "In dieser Woche ist im Datenstand vom 30.11.2026 kein passender Termin eingetragen. In der nächsten Woche gibt es 6 Termine — soll ich sie dir zeigen?",
      seconds: 0.4,
      data_snapshot: "2026-11-30",
      search_summary: "Gesucht: diese Woche. 0 Termine gefunden.",
      filter: {
        source: "rules",
        answered_by: "python",
        needs_events: true,
        date_from: "2026-11-30",
        date_to: "2026-12-06",
        house: null,
        production: null,
        status: null,
        kind: null,
        on_tour: null,
        limit: null,
      },
      offer: {
        id: "offer_mock_week",
        label: "Nächste Woche suchen (6 Termine)",
      },
      sources: [],
    };
  }

  const isHamlet = lower.includes("hamlet");
  if (isHamlet) {
    return {
      session_id: session_id || "s_mock_1",
      model,
      answer:
        "Im Datenstand vom 30.11.2026 ist für das Thalia Theater kein Termin für „Hamlet“ eingetragen. Hamlet steht in meinen Daten nur im Deutschen Schauspielhaus: Sonntag, 31.01.2027, 17:00 Uhr, SchauSpielHaus.",
      seconds: model === "haiku" ? 6.0 : 41.9,
      data_snapshot: "2026-11-30",
      filter: {
        source: "llm",
        needs_events: true,
        date_from: "2026-11-30",
        date_to: null,
        house: "Thalia Theater (Hamburg)",
        production: "Hamlet",
        status: null,
        kind: null,
        on_tour: null,
        limit: null,
      },
      sources: [
        {
          kind: "hinweis",
          house: null,
          production: null,
          date: null,
          time: null,
          venue: null,
          status: null,
          event_type: null,
          score: null,
          url: null,
          snippet:
            "Auswahl (Haus Thalia Theater (Hamburg), Produktion Hamlet, ab 2026-11-30): keine Termine.",
        },
        {
          kind: "termin",
          house: "Deutsches Schauspielhaus (Hamburg)",
          production: "Hamlet",
          date: "2027-01-31",
          time: "17:00",
          venue: "SchauSpielHaus",
          status: "keine Angabe",
          event_type: "Vorstellung",
          score: 0.71,
          url: "https://schauspielhaus.de/stuecke/hamlet",
          snippet:
            "Termin im Deutsches Schauspielhaus (Hamburg): Hamlet Datum: Sonntag, 31.01.2027, Beginn 17:00 Uhr ...",
        },
      ],
    };
  }

  return {
    session_id: session_id || "s_mock_1",
    model,
    answer:
      "Heute ist Montag, der 30.11.2026. Laut dem Datenstand vom 30.11.2026 sind für heute **drei Termine** im Thalia Theater eingetragen:\n\n1. **The Embassy**, 15:00 Uhr, Gaußstraße Foyer (sonstige Veranstaltung)\n2. **No Body**, 19:00 Uhr, Gaußstrasse Bühne, ab 9,50 €\n3. **Streit.Bar**, 20:00 Uhr, Nachtasyl, ab 9,00 €\n\nDer Kartenstatus ist bei allen drei Terminen unbekannt, prüfe die Verfügbarkeit bitte über die Ticketlinks.",
    seconds: model === "haiku" ? 4.7 : 38.4,
    data_snapshot: "2026-11-30",
    filter: {
      source: "llm",
      needs_events: true,
      date_from: "2026-11-30",
      date_to: "2026-11-30",
      house: "Thalia Theater (Hamburg)",
      production: null,
      status: null,
      kind: null,
      on_tour: null,
      limit: null,
    },
    sources: [
      {
        kind: "termin",
        house: "Thalia Theater (Hamburg)",
        production: "The Embassy",
        date: "2026-11-30",
        time: "15:00",
        venue: "Gaußstraße Foyer",
        status: "keine Angabe",
        event_type: "sonst. Ver",
        score: null,
        url: null,
        snippet:
          "Termin im Thalia Theater (Hamburg): The Embassy Datum: Montag, 30.11.2026, Beginn 15:00 Uhr ...",
      },
      {
        kind: "termin",
        house: "Thalia Theater (Hamburg)",
        production: "No Body",
        date: "2026-11-30",
        time: "19:00",
        venue: "Gaußstrasse Bühne",
        status: "keine Angabe",
        event_type: "Vorstellung",
        score: null,
        url: "https://tickets.thalia-theater.de/de/buyingflow/tickets/16336/43922/",
        snippet:
          "Termin im Thalia Theater (Hamburg): No Body Datum: Montag, 30.11.2026, Beginn 19:00 Uhr ...",
      },
      {
        kind: "termin",
        house: "Thalia Theater (Hamburg)",
        production: "Streit.Bar",
        date: "2026-11-30",
        time: "20:00",
        venue: "Nachtasyl",
        status: "keine Angabe",
        event_type: "Vorstellung",
        score: null,
        url: "https://tickets.thalia-theater.de/de/buyingflow/tickets/17605/44181/",
        snippet:
          "Termin im Thalia Theater (Hamburg): Streit.Bar Datum: Montag, 30.11.2026, Beginn 20:00 Uhr ...",
      },
      {
        kind: "hinweis",
        house: null,
        production: null,
        date: null,
        time: null,
        venue: null,
        status: null,
        event_type: null,
        score: null,
        url: null,
        snippet:
          "Auswahl (Haus Thalia Theater (Hamburg), ab 2026-11-30 bis 2026-11-30): genau 3 Termine. Die Liste ist vollständig.",
      },
    ],
  };
}

export async function mockDeleteSession() {
  return;
}

export async function mockCompare({ message, models }, signal) {
  const results = [];
  for (const modelId of models) {
    try {
      const res = await mockChat({ message, model: modelId, session_id: null }, signal);
      const { session_id, offer, ...rest } = res;
      results.push({ model: modelId, ok: true, response: { ...rest, offer: null } });
    } catch (err) {
      if (err?.name === "AbortError") throw err;
      results.push({
        model: modelId,
        ok: false,
        error: {
          code: err.code || "model_not_ready",
          message: err.message || `${modelId} ist nicht geladen.`,
        },
      });
    }
  }
  return { message, results };
}

export async function mockGetEvents(params = {}) {
  const all = [
    {
      event_id: "mock-1",
      house: "Ohnsorg-Theater (Hamburg)",
      production: "Weihnachtsmärchen Zwerg Nase",
      date: "2026-12-05",
      time: "11:00",
      weekday: "Samstag",
      venue: "Großes Haus",
      status: "keine Angabe",
      kind: "Vorstellung",
      is_on_tour: false,
      url: "https://www.ohnsorg.de/dates/zwerg-nase-geschlossene-vorstellung-2026-12-05-1100/",
    },
    {
      event_id: "mock-2",
      house: "Ohnsorg-Theater (Hamburg)",
      production: "Weihnachtsmärchen Zwerg Nase",
      date: "2026-12-05",
      time: "13:30",
      weekday: "Samstag",
      venue: "Großes Haus",
      status: "keine Angabe",
      kind: "Vorstellung",
      is_on_tour: false,
      url: null,
    },
    {
      event_id: "mock-3",
      house: "Ohnsorg-Theater (Hamburg)",
      production: "Weihnachtsmärchen Zwerg Nase",
      date: "2026-12-05",
      time: "16:00",
      weekday: "Samstag",
      venue: "Großes Haus",
      status: "keine Angabe",
      kind: "Vorstellung",
      is_on_tour: false,
      url: null,
    },
    {
      event_id: "mock-4",
      house: "Ohnsorg-Theater (Hamburg)",
      production: "Altes Land",
      date: "2026-12-05",
      time: "19:00",
      weekday: "Samstag",
      venue: "Ohnsorg Studio",
      status: "keine Angabe",
      kind: "Vorstellung",
      is_on_tour: false,
      url: null,
    },
    {
      event_id: "mock-5",
      house: "Ohnsorg-Theater (Hamburg)",
      production: "De Ohnsorg-Wiehnachtsshow – Alle Jahre wieder",
      date: "2026-12-05",
      time: "20:00",
      weekday: "Samstag",
      venue: "Großes Haus",
      status: "keine Angabe",
      kind: "Vorstellung",
      is_on_tour: false,
      url: null,
    },
  ];
  const filtered = all.filter((ev) => {
    if (params.date && ev.date !== params.date) return false;
    if (params.date_from && ev.date < params.date_from) return false;
    if (params.date_to && ev.date > params.date_to) return false;
    if (params.house && ev.house !== params.house) return false;
    if (params.status && ev.status !== params.status) return false;
    if (params.kind && ev.kind !== params.kind) return false;
    return true;
  });
  return {
    count: filtered.length,
    truncated: false,
    data_snapshot: "2026-11-30",
    events: filtered,
  };
}
