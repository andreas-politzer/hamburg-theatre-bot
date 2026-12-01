/**
 * Wiederverwendbare UI-Bausteine für den Theaterbot:
 * - Datumsformatierung (YYYY-MM-DD -> DD.MM.YYYY)
 * - Kartenstatus-Darstellung ("keine Angabe" strikt neutral als "Status unbekannt")
 * - Filter-Chips
 * - Fundstellen-Karten (Eintrittskarten-Abrisse) & eingeklappte Auswahl-Hinweise
 */

import { escapeHtml, renderSafeMarkdown } from "./markdown.js";

export function formatDateDe(isoDate) {
  if (!isoDate || typeof isoDate !== "string") return "";
  const match = isoDate.match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if (!match) return isoDate;
  return `${match[3]}.${match[2]}.${match[1]}`;
}

export function formatSecondsDe(seconds) {
  if (typeof seconds !== "number" || Number.isNaN(seconds)) return "—";
  return `${seconds.toFixed(1).replace(".", ",")} s`;
}

export function formatElapsed(totalSeconds) {
  const mins = Math.floor(totalSeconds / 60);
  const secs = totalSeconds % 60;
  return `${mins}:${String(secs).padStart(2, "0")}`;
}

export function formatHouseName(house) {
  if (!house || typeof house !== "string") return "";
  return house.replace(/\s*\(Hamburg\)$/, "");
}

export function formatEventKind(kind) {
  if (!kind || typeof kind !== "string") return "";
  switch (kind) {
    case "sonst. Ver":
      return "Sonstige Veranstaltung";
    case "VSt Gasp":
      return "Gastspiel-Vorstellung";
    default:
      return kind;
  }
}

export function formatTicketStatus(status) {
  switch (status) {
    case "Karten verfügbar":
      return { label: "Karten verfügbar", cls: "status-badge--available" };
    case "nur noch Restkarten":
      return { label: "Nur noch Restkarten", cls: "status-badge--low" };
    case "ausverkauft":
      return { label: "Ausverkauft", cls: "status-badge--soldout" };
    case "keine Angabe":
    default:
      return { label: "Status unbekannt", cls: "status-badge--unknown" };
  }
}

function isSafeHttpUrl(url) {
  if (typeof url !== "string") return false;
  return url.startsWith("https://") || url.startsWith("http://");
}

function getHostnameLabel(url) {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return "Quelle";
  }
}

export function renderQuickSourceLinks(sources) {
  if (!Array.isArray(sources) || sources.length === 0) return "";

  const seenUrls = new Set();
  const links = [];
  for (const s of sources) {
    if (s.kind === "hinweis" || !isSafeHttpUrl(s.url)) continue;
    if (seenUrls.has(s.url)) continue;
    seenUrls.add(s.url);
    const label = s.production
      ? `${getHostnameLabel(s.url)} (${s.production})`
      : getHostnameLabel(s.url);
    links.push(
      `<a class="quick-source-link" href="${escapeHtml(s.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(label)} ↗</a>`
    );
    if (links.length >= 4) break;
  }

  if (links.length === 0) return "";
  return `<div class="quick-sources"><span class="quick-sources-label">Quellen:</span> ${links.join("")}</div>`;
}

function attachCollapsibleIfLong(bodyEl) {
  // Wird nach dem Einfügen ins DOM per requestAnimationFrame geprüft
  requestAnimationFrame(() => {
    if (bodyEl.scrollHeight <= 460) return;
    bodyEl.classList.add("md-body--clamped");

    const toggleBtn = document.createElement("button");
    toggleBtn.type = "button";
    toggleBtn.className = "btn btn--ghost btn--sm md-expand-btn";
    toggleBtn.textContent = "Vollständige Antwort anzeigen";
    toggleBtn.addEventListener("click", () => {
      const expanded = bodyEl.classList.toggle("md-body--expanded");
      bodyEl.classList.toggle("md-body--clamped", !expanded);
      toggleBtn.textContent = expanded ? "Weniger anzeigen" : "Vollständige Antwort anzeigen";
    });

    bodyEl.insertAdjacentElement("afterend", toggleBtn);
  });
}

export function renderFilterChips(filter) {
  if (!filter || typeof filter !== "object") return "";

  const chips = [];

  if (filter.house) {
    chips.push(`<span class="chip">Haus: ${escapeHtml(formatHouseName(filter.house))}</span>`);
  }

  if (filter.date_from && filter.date_to) {
    if (filter.date_from === filter.date_to) {
      chips.push(`<span class="chip">Datum: ${escapeHtml(formatDateDe(filter.date_from))}</span>`);
    } else {
      const label = `${formatDateDe(filter.date_from)} – ${formatDateDe(filter.date_to)}`;
      chips.push(`<span class="chip">Zeitraum: ${escapeHtml(label)}</span>`);
    }
  } else if (filter.date_from) {
    chips.push(`<span class="chip">Zeitraum: ab ${escapeHtml(formatDateDe(filter.date_from))}</span>`);
  } else if (filter.date_to) {
    chips.push(`<span class="chip">Zeitraum: bis ${escapeHtml(formatDateDe(filter.date_to))}</span>`);
  }

  if (filter.time_from && filter.time_to) {
    const tLabel =
      filter.time_from === filter.time_to
        ? filter.time_from
        : `${filter.time_from} – ${filter.time_to}`;
    chips.push(`<span class="chip">Uhrzeit: ${escapeHtml(tLabel)}</span>`);
  } else if (filter.time_from) {
    chips.push(`<span class="chip">Uhrzeit: ab ${escapeHtml(filter.time_from)}</span>`);
  } else if (filter.time_to) {
    chips.push(`<span class="chip">Uhrzeit: bis ${escapeHtml(filter.time_to)}</span>`);
  }

  if (filter.production) {
    chips.push(`<span class="chip">Produktion: ${escapeHtml(filter.production)}</span>`);
  }
  if (filter.status) {
    const st = formatTicketStatus(filter.status);
    chips.push(`<span class="chip">Status: ${escapeHtml(st.label)}</span>`);
  }
  if (filter.kind) {
    chips.push(`<span class="chip">Art: ${escapeHtml(formatEventKind(filter.kind))}</span>`);
  }
  if (filter.on_tour === true) {
    chips.push(`<span class="chip">Gastspiel</span>`);
  }
  if (filter.answered_by === "python") {
    chips.push(`<span class="chip chip--source">Antwort direkt aus den Daten</span>`);
  } else if (filter.answered_by === "model") {
    chips.push(`<span class="chip chip--source">Antwort vom Modell</span>`);
  }

  if (chips.length === 0) return "";
  return `<div class="filter-chips">${chips.join("")}</div>`;
}

export function renderTicketCard(item) {
  const isProd = item.kind === "produktion";
  const datePart = item.date ? formatDateDe(item.date) : "";
  const weekdayPart = item.weekday ? `${item.weekday}, ` : "";
  const timePart = item.time ? `${item.time} Uhr` : "";
  const dateTime = [datePart ? `${weekdayPart}${datePart}` : "", timePart].filter(Boolean).join(" · ");

  const rawType =
    item.event_type ||
    (item.kind && item.kind !== "termin" && item.kind !== "produktion"
      ? item.kind
      : isProd
      ? "Produktion"
      : "Termin");
  const typeLabel = formatEventKind(rawType);
  const displayHouse = formatHouseName(item.house);

  const statusInfo = item.status ? formatTicketStatus(item.status) : null;
  const tourHtml = item.is_on_tour ? `<span class="tour-badge">Gastspiel</span>` : "";
  const scoreHtml =
    typeof item.score === "number"
      ? `<span class="mono" title="Ähnlichkeitswert">Score ${item.score.toFixed(2).replace(".", ",")}</span>`
      : "";

  const linkHtml = isSafeHttpUrl(item.url)
    ? `<a class="ticket-link" href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">Link öffnen ↗</a>`
    : "";

  return `
    <article class="ticket-card ${isProd ? "ticket-card--produktion" : ""}">
      <div class="ticket-top">
        <span>${escapeHtml(dateTime || (isProd ? "Stückinfo" : "Ohne Datum"))}</span>
        <span>${escapeHtml(typeLabel)}</span>
      </div>
      <h4 class="ticket-title">${escapeHtml(item.production || "Ohne Titel")}</h4>
      ${displayHouse ? `<div class="ticket-house">${escapeHtml(displayHouse)}</div>` : ""}
      ${item.venue ? `<div class="ticket-venue">${escapeHtml(item.venue)}</div>` : ""}
      <div class="ticket-footer">
        ${
          statusInfo
            ? `<span class="status-badge ${statusInfo.cls}">${escapeHtml(statusInfo.label)}</span>`
            : "<span></span>"
        }
        ${tourHtml}
        ${scoreHtml}
        ${linkHtml}
      </div>
    </article>
  `;
}

export function renderSourcesSection(sources) {
  if (!Array.isArray(sources) || sources.length === 0) return "";

  const cards = sources.filter((s) => s.kind !== "hinweis");
  if (cards.length === 0) return "";

  return `
    <details class="sources-details">
      <summary>Fundstellen (${cards.length})</summary>
      <div class="ticket-list">
        ${cards.map(renderTicketCard).join("")}
      </div>
    </details>
  `;
}

export function buildAssistantMessageElement(response, modelLabel) {
  const el = document.createElement("article");
  el.className = "msg msg--assistant";

  const filterHtml = renderFilterChips(response.filter);
  const summaryHtml = response.search_summary
    ? `<div class="search-summary">${escapeHtml(response.search_summary)}</div>`
    : "";
  const quickSourcesHtml = renderQuickSourceLinks(response.sources);
  const sourcesHtml = renderSourcesSection(response.sources);

  el.innerHTML = `
    <div class="msg-role">${escapeHtml(modelLabel || response.model || "Theaterbot")}</div>
    <div class="md-body">${renderSafeMarkdown(response.answer || "")}</div>
    <div class="answer-meta">
      <div class="answer-stats">
        <span>Dauer: ${escapeHtml(formatSecondsDe(response.seconds))}</span>
        <span>Modell: ${escapeHtml(modelLabel || response.model || "—")}</span>
      </div>
      ${summaryHtml}
      ${filterHtml}
      ${quickSourcesHtml}
      ${sourcesHtml}
    </div>
  `;

  const bodyEl = el.querySelector(".md-body");
  if (bodyEl) attachCollapsibleIfLong(bodyEl);

  return el;
}

export function buildCompareColumnElement(entry, modelObj, onActivateModel = null) {
  const col = document.createElement("article");
  const label = modelObj ? modelObj.label : entry.model;

  if (!entry.ok) {
    col.className = "compare-card compare-card--error";
    const errMsg = entry.error?.message || "Modell hat nicht geantwortet.";
    col.innerHTML = `
      <div class="compare-card-head">
        <h3 class="compare-card-title">${escapeHtml(label)}</h3>
        <span class="mono muted-inline">Fehler</span>
      </div>
      <div class="compare-error-box">${escapeHtml(errMsg)}</div>
    `;

    if (
      entry.error?.code === "model_not_ready" &&
      modelObj &&
      modelObj.kind === "local" &&
      modelObj.status === "offline" &&
      typeof onActivateModel === "function"
    ) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn--ghost btn--sm";
      btn.textContent = `${label} jetzt aktivieren`;
      btn.addEventListener("click", () => onActivateModel(modelObj.id));
      col.appendChild(btn);
    }
    return col;
  }

  const res = entry.response || {};
  const summaryHtml = res.search_summary
    ? `<div class="search-summary">${escapeHtml(res.search_summary)}</div>`
    : "";

  col.className = "compare-card";
  col.innerHTML = `
    <div class="compare-card-head">
      <h3 class="compare-card-title">${escapeHtml(label)}</h3>
      <span class="mono muted-inline">${escapeHtml(formatSecondsDe(res.seconds))}</span>
    </div>
    <div class="md-body">${renderSafeMarkdown(res.answer || "")}</div>
    <div class="answer-meta">
      ${summaryHtml}
      ${renderFilterChips(res.filter)}
      ${renderQuickSourceLinks(res.sources)}
      ${renderSourcesSection(res.sources)}
    </div>
  `;

  const bodyEl = col.querySelector(".md-body");
  if (bodyEl) attachCollapsibleIfLong(bodyEl);

  return col;
}
