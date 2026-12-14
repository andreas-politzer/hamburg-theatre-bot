"""
Automatisches Demo-Video für den Hamburger Theaterbot (LinkedIn, 1280x720, ohne Ton).
Stil: 80s Neon Hacker / Synthwave-Akzente, zügiges Pacing, Klick-Effekte, Zeitraffer-HUD.

Voraussetzungen:
  1. Echtes Backend läuft unter http://127.0.0.1:8000/ (THEATERBOT_MOCK=0)
  2. Claude Haiku und Apertus 8B stehen auf status="ready"
  3. Playwright + Chromium + ffmpeg installiert (Playwright: Gruppe `demo` in pyproject.toml,
     einmalig: uv sync --group demo && uv run --group demo playwright install chromium)

Aufruf:
  uv run --group demo python demo/record_demo.py --repo-url "github.com/andreas-politzer/hamburg-theatre-bot"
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
                "Bitte Apertus zuerst in der Oberfläche aktivieren."
            )

    print("Preflight OK: Echtes Backend aktiv, Haiku & Apertus sind bereit.")


OVERLAY_JS = """
(() => {
  if (document.getElementById('demo-hud')) return;
  const style = document.createElement('style');
  style.textContent = `
    /* Dezente 80s CRT-Scanlines */
    #demo-scanlines {
      position: fixed;
      inset: 0;
      pointer-events: none;
      z-index: 99990;
      background: repeating-linear-gradient(
        0deg,
        rgba(0, 0, 0, 0.14) 0px,
        rgba(0, 0, 0, 0.14) 1px,
        transparent 1px,
        transparent 3px
      );
      opacity: 0.45;
    }

    /* 80s Neon REC-HUD oben links */
    #demo-hud {
      position: fixed;
      top: 12px;
      left: 14px;
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 5px 12px;
      background: rgba(8, 8, 16, 0.85);
      border: 1px solid #00f0ff;
      box-shadow: 0 0 12px rgba(0, 240, 255, 0.45);
      color: #00f0ff;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      z-index: 99995;
      pointer-events: none;
    }
    #demo-hud .hud-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: #ff2a85;
      box-shadow: 0 0 10px #ff2a85;
      animation: demoBlink 0.9s infinite;
    }
    #demo-hud.is-ff {
      border-color: #ff2a85;
      color: #ff2a85;
      box-shadow: 0 0 18px rgba(255, 42, 133, 0.65);
    }
    @keyframes demoBlink {
      0%, 100% { opacity: 1; }
      50% { opacity: 0.2; }
    }

    /* Neon Klick-Ripple */
    .demo-ripple {
      position: fixed;
      width: 36px;
      height: 36px;
      margin-left: -18px;
      margin-top: -18px;
      border-radius: 50%;
      border: 3px solid #00f0ff;
      box-shadow: 0 0 16px #00f0ff, inset 0 0 10px #ff2a85;
      pointer-events: none;
      z-index: 99998;
      animation: demoRipple 0.45s ease-out forwards;
    }
    @keyframes demoRipple {
      0% { transform: scale(0.35); opacity: 1; }
      100% { transform: scale(2.1); opacity: 0; }
    }

    /* Knallige 80s-Neon-Untertitel */
    #demo-subtitle {
      position: fixed;
      left: 50%;
      bottom: 20px;
      transform: translateX(-50%);
      max-width: 90%;
      padding: 11px 22px;
      background: rgba(7, 7, 16, 0.92);
      color: #ffffff;
      border: 1px solid #00f0ff;
      border-left: 5px solid #ff2a85;
      box-shadow: 0 0 22px rgba(0, 240, 255, 0.32), 0 8px 28px rgba(0, 0, 0, 0.65);
      font-family: "Helvetica Neue", Helvetica, Arial, sans-serif;
      font-size: 20px;
      font-weight: 800;
      letter-spacing: 0.015em;
      text-align: center;
      z-index: 99999;
      opacity: 0;
      transition: opacity 0.16s ease;
      pointer-events: none;
    }
    #demo-subtitle.is-visible { opacity: 1; }

    /* 80s Synthwave-Grid Endcard */
    #demo-endcard {
      position: fixed;
      inset: 0;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 20px;
      background:
        radial-gradient(circle at 50% 35%, rgba(255, 42, 133, 0.28), transparent 55%),
        radial-gradient(circle at 50% 80%, rgba(0, 240, 255, 0.22), transparent 60%),
        linear-gradient(180deg, #070712 0%, #100820 100%);
      color: #ffffff;
      font-family: "Helvetica Neue", Helvetica, Arial, sans-serif;
      z-index: 100000;
      opacity: 0;
      pointer-events: none;
      transition: opacity 0.28s ease;
      overflow: hidden;
    }
    #demo-endcard::before {
      content: "";
      position: absolute;
      inset: 0;
      background-image:
        linear-gradient(rgba(0, 240, 255, 0.12) 1px, transparent 1px),
        linear-gradient(90deg, rgba(0, 240, 255, 0.12) 1px, transparent 1px);
      background-size: 42px 42px;
      pointer-events: none;
    }
    #demo-endcard.is-visible { opacity: 1; }
    #demo-endcard .ec-kicker {
      position: relative;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 14px;
      letter-spacing: 0.22em;
      text-transform: uppercase;
      color: #00f0ff;
      text-shadow: 0 0 12px rgba(0, 240, 255, 0.7);
      font-weight: 700;
    }
    #demo-endcard .ec-title {
      position: relative;
      font-size: 56px;
      font-weight: 900;
      letter-spacing: -0.03em;
      margin: 0;
      text-align: center;
      text-shadow: 0 0 24px rgba(255, 42, 133, 0.45);
    }
    #demo-endcard .ec-accent {
      color: #ff2a85;
      text-shadow: 0 0 18px rgba(255, 42, 133, 0.85);
    }
    #demo-endcard .ec-repo {
      position: relative;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 18px;
      font-weight: 700;
      padding: 10px 22px;
      border: 2px solid #00f0ff;
      box-shadow: 0 0 18px rgba(0, 240, 255, 0.45);
      background: rgba(7, 7, 18, 0.8);
      color: #ffffff;
    }
  `;
  document.head.appendChild(style);

  const scan = document.createElement('div');
  scan.id = 'demo-scanlines';
  document.body.appendChild(scan);

  const hud = document.createElement('div');
  hud.id = 'demo-hud';
  hud.innerHTML = '<span class="hud-dot"></span><span id="demo-hud-text">REC // HAMBURG 26-27 // LOCAL AI</span>';
  document.body.appendChild(hud);

  const sub = document.createElement('div');
  sub.id = 'demo-subtitle';
  document.body.appendChild(sub);
})();
"""


def set_hud(page, text: str, fast_forward: bool = False) -> None:
    page.evaluate(
        """([txt, ff]) => {
          const hud = document.getElementById('demo-hud');
          const label = document.getElementById('demo-hud-text');
          if (!hud || !label) return;
          label.textContent = txt;
          hud.classList.toggle('is-ff', Boolean(ff));
        }""",
        [text, fast_forward],
    )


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


def click_with_ripple(page, selector: str) -> None:
    loc = page.locator(selector).first
    box = loc.bounding_box()
    if box:
        cx = box["x"] + box["width"] / 2
        cy = box["y"] + box["height"] / 2
        page.evaluate(
            """([x, y]) => {
              const r = document.createElement('div');
              r.className = 'demo-ripple';
              r.style.left = x + 'px';
              r.style.top = y + 'px';
              document.body.appendChild(r);
              setTimeout(() => r.remove(), 500);
            }""",
            [cx, cy],
        )
    loc.click()


def show_endcard(page, repo_url: str) -> None:
    set_subtitle(page, None)
    page.evaluate(
        """(repo) => {
          const card = document.createElement('div');
          card.id = 'demo-endcard';
          card.innerHTML = `
            <div class="ec-kicker">HAMBURG THEATRE BOT // EUROPEAN LOCAL AI</div>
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
    # Wartezeit bei Apertus knackig auf ~1.8 s Zeitraffer zusammenschneiden
    if wait_dur > 3.0:
        speed = wait_dur / 1.8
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
            "Playwright fehlt. Installiere es mit:\n"
            "  uv sync --group demo && uv run --group demo playwright install chromium"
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

        page.add_init_script(f"localStorage.setItem('theaterbot_theme', '{theme}');")

        t_rec_start = time.monotonic()
        page.goto(BASE_URL, wait_until="networkidle")
        page.evaluate(OVERLAY_JS)
        page.wait_for_timeout(300)

        # a) Termine-Ansicht (~2.5 s, mit kurzem dynamischem Scroll)
        print("Szene 1: Termine-Ansicht...")
        click_with_ripple(page, 'button[data-view="events"]')
        page.wait_for_selector("#events-list .ticket-card", timeout=15_000)
        set_subtitle(page, "Live schedules of 12 Hamburg theatres — direct filter, zero LLM.")
        page.wait_for_timeout(1200)
        page.evaluate("window.scrollTo({ top: 240, behavior: 'smooth' })")
        page.wait_for_timeout(1100)
        page.evaluate("window.scrollTo({ top: 0, behavior: 'smooth' })")
        page.wait_for_timeout(300)

        # b) Dropdown "12 Bühnen" (~1.6 s)
        print("Szene 2: 12 Bühnen Dropdown...")
        set_subtitle(page, "12 public Hamburg theatre calendars — linked directly to the venues.")
        click_with_ripple(page, "#houses-summary")
        page.wait_for_timeout(1300)
        click_with_ripple(page, "#houses-summary")
        page.wait_for_timeout(250)

        # c) Chat: Schnelle Python-Antwort (~3.8 s)
        print("Szene 3: Chat (Thalia Theater heute)...")
        click_with_ripple(page, 'button[data-view="chat"]')
        page.wait_for_timeout(250)
        set_subtitle(page, "Asking in German: 'What is playing at Thalia Theater today?'")
        click_with_ripple(page, "#chat-input")
        page.type("#chat-input", "Was läuft heute im Thalia Theater?", delay=16)
        click_with_ripple(page, "#send-btn")
        page.wait_for_selector("#chat-messages .msg--assistant", timeout=60_000)
        set_subtitle(page, "Answered directly from the data in Python — with ticket links from the schedule.")
        page.wait_for_timeout(2700)

        # d) Vergleichsmodus: Bahn-Frage an Haiku & Apertus (~8.5 s im fertigen Schnitt)
        print("Szene 4: Vergleichsmodus (Haiku vs. Apertus 8B)...")
        click_with_ripple(page, 'button[data-view="compare"]')
        page.wait_for_timeout(250)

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
        click_with_ripple(page, "#compare-input")
        page.type("#compare-input", "Wie komme ich mit der Bahn zum Thalia Theater?", delay=15)
        page.wait_for_timeout(250)

        wait_start = time.monotonic() - t_rec_start
        set_hud(page, "FAST FORWARD // LOCAL 8B ON 16 GB MACBOOK AIR", fast_forward=True)
        click_with_ripple(page, "#compare-submit-btn")
        set_subtitle(page, "Running locally on a 16 GB MacBook Air (fast-forward)…")
        page.wait_for_function(
            "() => document.querySelectorAll('#compare-results .compare-card').length >= 2",
            timeout=290_000,
        )
        wait_end = time.monotonic() - t_rec_start
        set_hud(page, "REC // RESULT // CLOUD VS. EUROPEAN LOCAL AI", fast_forward=False)

        # Vergleichsspalten sauber ins Bild scrollen
        page.evaluate(
            "document.getElementById('compare-results')?.scrollIntoView({ behavior: 'smooth', block: 'center' })"
        )

        # Echte Antworten kurz im Terminal ausgeben, damit der Untertitel sofort gegenprüfbar ist
        card_texts = page.eval_on_selector_all(
            "#compare-results .compare-card",
            "els => els.map(e => e.innerText.trim())",
        )
        print("\n--- Aufgenommene Vergleichsantworten (bitte gegen Untertitel prüfen) ---")
        for idx, txt in enumerate(card_texts, 1):
            print(f"[Spalte {idx}] {txt[:260].replace(chr(10), ' ')}")
        print("-----------------------------------------------------------------------\n")

        set_subtitle(page, "Haiku: not in the data.   |   Apertus 8B: invents a train station.")
        page.wait_for_timeout(5200)

        # e) 80s Neon Endbild (~2.8 s)
        print("Szene 5: Endbild...")
        show_endcard(page, repo_url)
        page.wait_for_timeout(2800)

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
    parser.add_argument("--theme", choices=["light", "dark"], default="dark", help="Start-Theme (Standard: dark)")
    args = parser.parse_args()

    preflight_check()
    record(args.repo_url, args.theme)


if __name__ == "__main__":
    main()
