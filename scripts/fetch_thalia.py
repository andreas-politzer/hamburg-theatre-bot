"""Holt die Rohdaten der Thalia-Spielplan-API (nur Python-Standardbibliothek).

Aufruf (aus dem Projektordner, .venv aktiv):
    python scripts/fetch_thalia.py

Speichert jede API-Seite unverändert unter data/raw/thalia/ und schreibt
data/raw/thalia/_snapshot.json mit Abrufdatum und Seitenzahl.
"""
import json
import ssl
import time
import urllib.request
from datetime import date
from pathlib import Path

import certifi

BASE = "https://www.thalia-theater.de/de/api/events/"
OUT = Path(__file__).resolve().parent.parent / "data" / "raw" / "thalia"
SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
MAX_PAGES = 60
PAUSE_SECONDS = 1.0
HEADERS = {"User-Agent": "Mozilla/5.0 (Kursprojekt RAG, privat, lokal)", "Accept": "application/json"}


def fetch(url):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=30, context=SSL_CONTEXT) as response:
        return response.read().decode("utf-8")


def count_items(data):
    if isinstance(data, list):
        return len(data)
    if isinstance(data, dict):
        for key in ("results", "events", "items", "data"):
            if isinstance(data.get(key), list):
                return len(data[key])
    return 0


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()
    pages = 0
    events = 0
    for page in range(1, MAX_PAGES + 1):
        url = f"{BASE}?page={page}&date={today}&format=json"
        try:
            text = fetch(url)
        except Exception as error:  # Ende der Seiten (404) oder Fehler
            print(f"Seite {page}: Abbruch ({error})")
            break
        data = json.loads(text)
        n = count_items(data)
        if n == 0:
            print(f"Seite {page}: leer, fertig")
            break
        (OUT / f"events_page_{page:02d}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        pages += 1
        events += n
        print(f"Seite {page}: {n} Einträge")
        time.sleep(PAUSE_SECONDS)
    snapshot = {"snapshot_date": today, "pages": pages, "events": events, "source": BASE}
    (OUT / "_snapshot.json").write_text(json.dumps(snapshot, indent=1), encoding="utf-8")
    print("Fertig:", snapshot)


if __name__ == "__main__":
    main()
