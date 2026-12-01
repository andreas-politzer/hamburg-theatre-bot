/**
 * Leichtgewichtiges Draggable-Modul für Glas-Kacheln.
 * Nutzt bewusst `position: relative` + `left`/`top` statt `transform`,
 * damit `backdrop-filter` (Glassmorphism-Blur) nicht durch Stacking-Context-Konflikte ausfällt.
 */

const draggedBoxes = new Set();

export function initDraggable(onStateChange = null) {
  const handles = document.querySelectorAll("[data-drag-handle]");

  handles.forEach((handle) => {
    const box = handle.closest("[data-drag-box]");
    if (!box || box.dataset.dragBound === "1") return;
    box.dataset.dragBound = "1";

    let startX = 0;
    let startY = 0;
    let origLeft = 0;
    let origTop = 0;
    let dragging = false;

    handle.addEventListener("pointerdown", (e) => {
      // Interaktive Elemente im Griff nicht abfangen
      if (e.target.closest("button, a, input, select, textarea, summary, details")) return;
      if (e.button !== 0) return;

      dragging = true;
      startX = e.clientX;
      startY = e.clientY;
      origLeft = parseFloat(box.dataset.dragLeft || "0");
      origTop = parseFloat(box.dataset.dragTop || "0");

      box.classList.add("is-dragging");
      handle.setPointerCapture(e.pointerId);
      e.preventDefault();
    });

    handle.addEventListener("pointermove", (e) => {
      if (!dragging) return;
      const dx = e.clientX - startX;
      const dy = e.clientY - startY;
      const nextLeft = origLeft + dx;
      const nextTop = origTop + dy;

      box.style.position = "relative";
      box.style.left = `${nextLeft}px`;
      box.style.top = `${nextTop}px`;
      box.dataset.dragLeft = String(nextLeft);
      box.dataset.dragTop = String(nextTop);

      if (Math.abs(nextLeft) > 2 || Math.abs(nextTop) > 2) {
        draggedBoxes.add(box);
        if (typeof onStateChange === "function") onStateChange(draggedBoxes.size > 0);
      }
    });

    const endDrag = (e) => {
      if (!dragging) return;
      dragging = false;
      box.classList.remove("is-dragging");
      if (handle.hasPointerCapture(e.pointerId)) {
        handle.releasePointerCapture(e.pointerId);
      }
    };

    handle.addEventListener("pointerup", endDrag);
    handle.addEventListener("pointercancel", endDrag);
  });
}

export function resetAllDragged(onStateChange = null) {
  document.querySelectorAll("[data-drag-box]").forEach((box) => {
    box.style.left = "";
    box.style.top = "";
    box.dataset.dragLeft = "0";
    box.dataset.dragTop = "0";
  });
  draggedBoxes.clear();
  if (typeof onStateChange === "function") onStateChange(false);
}
