"""
Automatisches Demo-Video für den Hamburger Theaterbot (LinkedIn, 1280x720, ohne Ton).

Voraussetzungen:
  1. Echtes Backend läuft unter http://127.0.0.1:8000/ (THEATERBOT_MOCK=0)
  2. Claude Haiku und Apertus 8B stehen auf status="ready" (Apertus vorher in der UI aktivieren)
  3. Playwright + Chromium installiert (und optional ffmpeg für automatischen Zeitraffer + MP4-Export)

Aufruf:
  .venv/bin/python demo/record_demo.py --repo-url "github.com/andreas-politzer/..."
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

BASE_URL = "http://127.0.0.1:8000"
OUT_DIR = Path(__file__).resolve().parent / "out"


def fetch_json(path: str) -> dict:
    with urllib.request.urlopen(f"{BASE_URL}{path}", timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def preflight_check() -> None:
    try:
        health = fetch_json("/api/health")
        models_data = fetch_json("/api/models")
    except Exception as exc:
        sys.exit(f"Fehler: Backend unter {BASE_URL} nicht erreichbar ({exc}).")

    if health.get("mock"):
        sys.exit("Fehler: Backend läuft noch im Mock-Modus. Bitte mit THEATERBOT_MOCK=0 starten.")

    models = {m["id"]: m for m in models_data.get("models", [])}
    for req_id in ("haiku", "apertus"):
        m = models.get(req_id)
        if not m or m.get("status") != "ready":
            status = m.get("status") if m else "unbekannt"
            sys.exit(
                f"Fehler: Modell '{req_id}' ist nicht bereit (Status: {status}). "
                "Bitte Apertus zuerst in der Oberfläche aktivieren und warten, bis es 'bereit' ist."
            )

    print("Preflight OK: Echtes Backend aktiv, Haiku & Apertus sind bereit.")


SUBTITLE_JS = """
(() => {
  if (document.getElementById('demo-subtitle')) return;
  const style = document.createElement('style');
  style.textContent = `
    #demo-subtitle {
      position: fixed;
      left: 50%;
      bottom: 22px;
      transform: translateX(-50%);
      max-width: 88%;
      padding: 10px 20px;
      background: rgba(10, 11, 16, 0.88);
      color: #ffffff;
      border: 1px solid rgba(255, 255, 255, 0.25);
      border-left: 4px solid #ff5a26;
      border-radius: 6px;
      font-family: "Helvetica Neue", Helvetica, Arial, sans-serif;
      font-size: 20px;
      font-weight: 700;
      letter-spacing: 0.01em;
      text-align: center;
      z-index: 99999;
      box-shadow: 0 8px 28px rgba(0, 0, 0, 0.45);
      opacity: 0;
      transition: opacity 0.2s ease;
      pointer-events: none;
    }
    #demo-subtitle.is-visible { opacity: 1; }
    #demo-endcard {
      position: fixed;
      inset: 0;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 18px;
      background: rgba(9, 10, 15, 0.88);
      backdrop-filter: blur(14px);
      -webkit-backdrop-filter: blur(14px);
      color: #f6f5f2;
      font-family: "Helvetica Neue", Helvetica, Arial, sans-serif;
      z-index: 100000;
      opacity: 0;
      pointer-events: none;
      transition: opacity 0.35s ease;
    }
    #demo-endcard.is-visible { opacity: 1; }
    #demo-endcard .ec-kicker {
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 14px;
      letter-spacing: 0.18em;
      text-transform: uppercase;
      color: #d27aff;
      font-weight: 700;
    }
    #demo-endcard .ec-title {
      font-size: 52px;
      font-weight: 900;
      letter-spacing: -0.03em;
      margin: 0;
      text-align: center;
    }
    #demo-endcard .ec-accent { color: #ff5a26; }
    #demo-endcard .ec-repo {
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 18px;
      padding: 8px 18px;
      border: 1px solid rgba(255, 255, 255, 0.28);
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.08);
      color: #ffffff;
    }
  `;
  document.head.appendChild(style);
  const sub = document.createElement('div');
  sub.id = 'demo-subtitle';
  document.body.appendChild(sub);
})();
"""


def set_subtitle(page, text: str | None) -> None:
    page.evaluate(
        """(txt) => {
          const el = document.getElementById('demo-subtitle');
          if (!el) return;
          if (!txt) {
            el.classList.remove('is-visible');
            return;
          }
          el.textContent = txt;
          el.classList.add('is-visible');
        }""",
        text,
    )


def show_endcard(page, repo_url: str) -> None:
    set_subtitle(page, None)
    page.evaluate(
        """(repo) => {
          const card = document.createElement('div');
          card.id = 'demo-endcard';
          card.innerHTML = `
            <div class="ec-kicker">HAMBURG THEATERBOT // EUROPEAN LOCAL AI</div>
            <h1 class="ec-title">Use it. <span class="ec-accent">Test it.</span> Build with it.</h1>
            ${repo ? `<div class="ec-repo"></div>` : ''}
          `;
          if (repo) {
            card.querySelector('.ec-repo').textContent = repo;
          }
          document.body.appendChild(card);
          requestAnimationFrame(() => card.classList.add('is-visible'));
        }""",
        repo_url,
    )


def build_final_mp4(raw_webm: Path, out_mp4: Path, wait_start: float, wait_end: float) -> bool:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        print("Hinweis: ffmpeg nicht gefunden — Rohvideo liegt als WebM vor:", raw_webm)
        return False

    wait_dur = max(0.0, wait_end - wait_start)
    # Wenn die Wartezeit bei Apertus > 4 s war, beschleunigen wir exakt dieses Segment auf ~2.5 s
    if wait_dur > 4.0:
        speed = wait_dur / 2.5
        filter_complex = (
            f"[0:v]trim=start=0:end={wait_start:.2f},setpts=PTS-STARTPTS[v0];"
            f"[0:v]trim=start={wait_start:.2f}:end={wait_end:.2f},setpts=(PTS-STARTPTS)/{speed:.2f}[v1];"
            f"[0:v]trim=start={wait_end:.2f},setpts=PTS-STARTPTS[v2];"
            f"[v0][v1][v2]concat=n=3:v=1:a=0[vout]"
        )
        cmd = [
            ffmpeg, "-y", "-i", str(raw_webm),
            "-filter_complex", filter_complex,
            "-map", "[vout]",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-an", str(out_mp4),
        ]
    else:
        cmd = [
            ffmpeg, "-y", "-i", str(raw_webm),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-an", str(out_mp4),
        ]

    print("Rendere finales LinkedIn-MP4 mit ffmpeg (Zeitraffer für Wartezeit)...")
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print("ffmpeg-Fehler:", res.stderr[-500:])
        return False
    return True


def record(repo_url: str, theme: str) -> None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit(
            "Playwright fehlt in .venv. Installiere es mit:\n"
            "  uv pip install --python .venv/bin/python playwright && .venv/bin/playwright install chromium"
        )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    t_rec_start = 0.0
    wait_start = 0.0
    wait_end = 0.0
    raw_video_path: Path | None = None

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1280, "height": 720},
            record_video_dir=str(OUT_DIR),
            record_video_size={"width": 1280, "height": 720},
        )
        page = context.new_page()

        # Gewünschtes Theme vorab setzen
        page.add_init_script(f"localStorage.setItem('theaterbot_theme', '{theme}');")

        t_rec_start = time.monotonic()
        page.goto(BASE_URL, wait_until="networkidle")
        page.evaluate(SUBTITLE_JS)
        page.wait_for_timeout(400)

        # a) Termine-Ansicht (~3 s)
        print("Szene 1: Termine-Ansicht...")
        page.click('button[data-view="events"]')
        page.wait_for_selector("#events-list .ticket-card", timeout=15_000)
        set_subtitle(page, "Live schedules of 12 Hamburg theatres — direct filter, zero LLM.")
        page.wait_for_timeout(3000)

        # b) Dropdown "12 Bühnen" (~2 s)
        print("Szene 2: 12 Bühnen Dropdown...")
        set_subtitle(page, "12 public Hamburg theatre calendars — linked directly to the venues.")
        page.click("#houses-summary")
        page.wait_for_timeout(1600)
        page.click("#houses-summary")
        page.wait_for_timeout(400)

        # c) Chat: Schnelle Python-Antwort (~4 s)
        print("Szene 3: Chat (Thalia Theater heute)...")
        page.click('button[data-view="chat"]')
        page.wait_for_timeout(300)
        set_subtitle(page, "Asking in German: 'What is playing at Thalia Theater today?'")
        page.click("#chat-input")
        page.type("#chat-input", "Was läuft heute im Thalia Theater?", delay=28)
        page.click("#send-btn")
        page.wait_for_selector("#chat-messages .msg--assistant", timeout=60_000)
        set_subtitle(page, "Answered directly from the data in Python — with verified ticket links.")
        page.wait_for_timeout(3400)

        # d) Vergleichsmodus: Bahn-Frage an Haiku & Apertus (~10 s im fertigen Schnitt)
        print("Szene 4: Vergleichsmodus (Haiku vs. Apertus 8B)...")
        page.click('button[data-view="compare"]')
        page.wait_for_timeout(300)

        # Sicherstellen, dass genau haiku und apertus angehakt sind
        for model_id, should_check in (("haiku", True), ("apertus", True), ("eurollm", False)):
            cb = page.locator(f'#compare-model-checks input[value="{model_id}"]')
            if cb.count() > 0:
                if should_check:
                    cb.check()
                else:
                    cb.uncheck()

        set_subtitle(
            page,
            "Claude Haiku (cloud) vs. Apertus 8B (local): 'How do I take the train to Thalia Theater?'",
        )
        page.click("#compare-input")
        page.type("#compare-input", "Wie komme ich mit der Bahn zum Thalia Theater?", delay=24)
        page.wait_for_timeout(400)

        wait_start = time.monotonic() - t_rec_start
        page.click("#compare-submit-btn")
        set_subtitle(page, "Running locally on a 16 GB MacBook Air (sped up)…")
        page.wait_for_selector("#compare-results .compare-card", timeout=290_000)
        # Warten, bis beide Spalten im DOM sind
        page.wait_for_function(
            "() => document.querySelectorAll('#compare-results .compare-card').length >= 2",
            timeout=290_000,
        )
        wait_end = time.monotonic() - t_rec_start

        set_subtitle(page, "Haiku: not in the data.   |   Apertus 8B: invents a train line.")
        page.wait_for_timeout(6500)

        # e) Endbild (~3 s)
        print("Szene 5: Endbild...")
        show_endcard(page, repo_url)
        page.wait_for_timeout(3200)

        video = page.video
        context.close()
        browser.close()
        if video:
            raw_video_path = Path(video.path())

    if not raw_video_path or not raw_video_path.exists():
        sys.exit("Fehler: Video-Datei wurde nicht erzeugt.")

    final_mp4 = OUT_DIR / "theaterbot_demo.mp4"
    ok = build_final_mp4(raw_video_path, final_mp4, wait_start, wait_end)
    if ok:
        print(f"Fertig! LinkedIn-Video gespeichert unter: {final_mp4}")
    else:
        print(f"Rohvideo gespeichert unter: {raw_video_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Nimmt das LinkedIn-Demo-Video des Theaterbots auf.")
    parser.add_argument("--repo-url", default="", help="GitHub-Link für das Endbild (optional)")
    parser.add_argument("--theme", choices=["light", "dark"], default="light", help="Start-Theme (Standard: light)")
    args = parser.parse_args()

    preflight_check()
    record(args.repo_url, args.theme)


if __name__ == "__main__":
    main()
