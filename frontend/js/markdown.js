/**
 * Sicheres Minimal-Markdown-Rendering für Antworttexte des Theaterbots.
 * Escape-First: Rohes HTML wird immer vollständig escaped.
 * Unterstützt: **fett**, Links ([Text](https://...) und nackte https://-URLs),
 * nummerierte Listen, Aufzählungen, Markdown-Tabellen (| ... |) und Absätze.
 */

export function escapeHtml(text) {
  return String(text ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function isSafeUrl(url) {
  return /^https?:\/\/[^\s<>"']+$/i.test(url);
}

function formatInline(escapedLine) {
  // 1. Markdown-Links [Label](https://...) durch Platzhalter schützen
  const placeholders = [];
  let work = escapedLine.replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, (_, label, url) => {
    if (!isSafeUrl(url)) return label;
    const idx = placeholders.length;
    placeholders.push(
      `<a class="md-link" href="${url}" target="_blank" rel="noopener noreferrer">${label} ↗</a>`
    );
    return `@@LINK_${idx}@@`;
  });

  // 2. Nackte URLs (https://...) klickbar machen
  work = work.replace(/(^|[\s(])(https?:\/\/[^\s)<>"']+)/g, (match, prefix, rawUrl) => {
    // Satzzeichen am Ende nicht in die URL ziehen
    let url = rawUrl;
    let trailing = "";
    while (/[.,;:!?]$/.test(url)) {
      trailing = url.slice(-1) + trailing;
      url = url.slice(0, -1);
    }
    if (!isSafeUrl(url)) return match;
    let label = url;
    try {
      label = new URL(url).hostname.replace(/^www\./, "");
    } catch {
      label = url;
    }
    const idx = placeholders.length;
    placeholders.push(
      `<a class="md-link" href="${url}" target="_blank" rel="noopener noreferrer">${escapeHtml(label)} ↗</a>`
    );
    return `${prefix}@@LINK_${idx}@@${trailing}`;
  });

  // 3. Fett (**...**)
  work = work.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");

  // 4. Platzhalter zurücksetzen
  work = work.replace(/@@LINK_(\d+)@@/g, (_, idx) => placeholders[Number(idx)] || "");
  return work;
}

function parseTableRow(line) {
  let inner = line.trim();
  if (inner.startsWith("|")) inner = inner.slice(1);
  if (inner.endsWith("|")) inner = inner.slice(0, -1);
  return inner.split("|").map((cell) => cell.trim());
}

function isTableSeparator(line) {
  const cells = parseTableRow(line);
  return cells.length >= 2 && cells.every((c) => /^:?-{3,}:?$/.test(c));
}

function isPotentialTableRow(line) {
  const trimmed = line.trim();
  return trimmed.includes("|") && parseTableRow(trimmed).length >= 2;
}

export function renderSafeMarkdown(rawText) {
  const escaped = escapeHtml(rawText).replace(/\r\n/g, "\n");
  const lines = escaped.split("\n");
  const htmlParts = [];

  let i = 0;
  while (i < lines.length) {
    const trimmed = lines[i].trim();

    if (!trimmed) {
      i += 1;
      continue;
    }

    // Markdown-Tabelle: Header-Zeile + Trennzeile (|---|---|) + Datenzeilen
    if (
      i + 1 < lines.length &&
      isPotentialTableRow(lines[i]) &&
      isTableSeparator(lines[i + 1])
    ) {
      const headers = parseTableRow(lines[i]);
      i += 2;
      const bodyRows = [];
      while (i < lines.length && lines[i].trim() !== "" && isPotentialTableRow(lines[i])) {
        bodyRows.push(parseTableRow(lines[i]));
        i += 1;
      }

      const thead = `<thead><tr>${headers
        .map((h) => `<th>${formatInline(h)}</th>`)
        .join("")}</tr></thead>`;
      const tbody = `<tbody>${bodyRows
        .map(
          (row) =>
            `<tr>${headers
              .map((_, colIdx) => `<td>${formatInline(row[colIdx] || "")}</td>`)
              .join("")}</tr>`
        )
        .join("")}</tbody>`;
      htmlParts.push(`<div class="md-table-wrap"><table class="md-table">${thead}${tbody}</table></div>`);
      continue;
    }

    // Nummerierte Liste
    if (/^\d+\.\s+/.test(trimmed)) {
      const items = [];
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        const content = lines[i].trim().replace(/^\d+\.\s+/, "");
        items.push(`<li>${formatInline(content)}</li>`);
        i += 1;
      }
      htmlParts.push(`<ol>${items.join("")}</ol>`);
      continue;
    }

    // Unnummerierte Liste (-, *, •)
    if (/^[-*•]\s+/.test(trimmed)) {
      const items = [];
      while (i < lines.length && /^[-*•]\s+/.test(lines[i].trim())) {
        const content = lines[i].trim().replace(/^[-*•]\s+/, "");
        items.push(`<li>${formatInline(content)}</li>`);
        i += 1;
      }
      htmlParts.push(`<ul>${items.join("")}</ul>`);
      continue;
    }

    // Normaler Absatz
    const paraLines = [];
    while (
      i < lines.length &&
      lines[i].trim() !== "" &&
      !/^\d+\.\s+/.test(lines[i].trim()) &&
      !/^[-*•]\s+/.test(lines[i].trim()) &&
      !(
        i + 1 < lines.length &&
        isPotentialTableRow(lines[i]) &&
        isTableSeparator(lines[i + 1])
      )
    ) {
      paraLines.push(formatInline(lines[i].trim()));
      i += 1;
    }
    htmlParts.push(`<p>${paraLines.join("<br>")}</p>`);
  }

  return htmlParts.join("");
}
