"""Holt von allen anderen Häusern die Rohseiten bzw. API-Antworten (nur lesen, nur lokal).

Aufruf (aus dem Projektordner, .venv aktiv):
    python scripts/probe_houses.py

Jede Antwort landet unverändert in data/raw/<haus>/. Am Ende steht eine Tabelle
mit Status und Größe. Es wird nichts ausgewertet: erst ansehen, dann Parser bauen.
"""
import json
import ssl
import time
import urllib.error
import urllib.request
from pathlib import Path

import certifi

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
CONTEXT = ssl.create_default_context(cafile=certifi.where())
HEADERS = {"User-Agent": "Mozilla/5.0 (Kursprojekt RAG, privat, lokal)", "Accept": "*/*"}
PAUSE = 1.0
LOG = []


def request(url, method="GET", data=None, extra=None):
    headers = {**HEADERS, **(extra or {})}
    req = urllib.request.Request(url, headers=headers, method=method, data=data)
    try:
        with urllib.request.urlopen(req, timeout=40, context=CONTEXT) as response:
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers), error.read()
    except Exception as error:
        return None, {"error": str(error)}, b""


def save(house, name, url, status, headers, body):
    folder = RAW / house
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(body)
    LOG.append((house, name, status, len(body), headers.get("Content-Type", headers.get("error", ""))[:40], url))
    print(f"{house:14} {name:34} {status} {len(body):>9} B")
    time.sleep(PAUSE)


def get(house, name, url, **kwargs):
    status, headers, body = request(url, **kwargs)
    save(house, name, url, status, headers, body)
    return status, headers, body


def wp_paged(house, prefix, url, max_pages=25):
    page = 1
    while page <= max_pages:
        sep = "&" if "?" in url else "?"
        status, headers, body = get(house, f"{prefix}_{page:02d}.json", f"{url}{sep}page={page}")
        total = int(headers.get("X-WP-TotalPages", headers.get("x-wp-totalpages", "1")) or 1)
        if status != 200 or page >= total:
            break
        page += 1


def main():
    # Ohnsorg: WordPress REST, Stücke und Termine
    base = "https://www.ohnsorg.de/wp-json/wp/v2"
    wp_paged("ohnsorg", "events", f"{base}/ohnsorg_events?per_page=100")
    wp_paged("ohnsorg", "dates", f"{base}/ohnsorg_dates?per_page=100")
    get("ohnsorg", "spielplan.html", "https://www.ohnsorg.de/spielplan/")

    # Lichthof: The Events Calendar
    get("lichthof", "events_01.json",
        "https://www.lichthof-theater.de/wp-json/tribe/events/v1/events?per_page=50&start_date=2026-11-30")
    get("lichthof", "programm.html", "https://www.lichthof-theater.de/programm/")

    # Kampnagel: Kalenderseite und CSRF-Antwort (die Kalender-API braucht noch den Aufbau des Aufrufs)
    get("kampnagel", "kalender.html", "https://kampnagel.de/kalender")
    get("kampnagel", "csrf.json", "https://kampnagel.de/api/csrf", method="POST", data=b"")

    # Staatsoper, monsun, Kammerspiele
    get("staatsoper", "kalender.html", "https://www.die-hamburgische-staatsoper.de/de/kalender")
    get("monsun", "spielplan.html", "https://monsun.theater/spielplan")
    get("kammerspiele", "programm.html", "https://hamburger-kammerspiele.de/programm/")

    # Schauspielhaus: Monatswechsel
    get("schauspielhaus", "spielplan.html", "https://schauspielhaus.de/spielplan")
    get("schauspielhaus", "monat_2026-12.html", "https://schauspielhaus.de/spielplan?schedule%5B0%5D=month%3A2026-12")

    # Allee Theater / Kammeroper
    get("allee", "spielplan_kammeroper.html", "https://alleetheater.de/kammeroper/spielplan-uebersicht-kammeroper/")
    get("allee", "spielplan_kinder.html", "https://alleetheater.de/kindertheater/spielplan-uebersicht-theater-fuer-kinder/")
    wp_paged("allee", "events", "https://alleetheater.de/wp-json/wp/v2/allee_events?per_page=100")

    # Ernst Deutsch Theater, Komödie, Altonaer Theater
    get("ernstdeutsch", "spielplan.html", "https://www.ernst-deutsch-theater.de/spielplan")
    get("komoedie", "spielplan.html", "https://komoedie-hamburg.de/spielplan")
    get("komoedie", "spielplan_seite2.html", "https://komoedie-hamburg.de/spielplan?page=2")
    get("altonaer", "spielplan.html", "https://www.altonaer-theater.de/theater/spielplan/")

    RAW.mkdir(parents=True, exist_ok=True)
    (RAW / "_probe_log.json").write_text(json.dumps(LOG, ensure_ascii=False, indent=1), encoding="utf-8")
    bad = [row for row in LOG if row[2] != 200]
    print(f"\nFertig: {len(LOG)} Abrufe, davon {len(bad)} ohne Status 200.")
    for row in bad:
        print("  nicht 200:", row[0], row[1], row[2], row[5])


if __name__ == "__main__":
    main()
