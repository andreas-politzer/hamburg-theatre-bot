"""Holt die Detaildaten aller Thalia-Produktionen, die in den Events vorkommen.

Voraussetzung: scripts/fetch_thalia.py ist gelaufen.
Aufruf (aus dem Projektordner, .venv aktiv):
    python scripts/fetch_thalia_productions.py
"""
import glob
import json
import ssl
import time
import urllib.request
from pathlib import Path

import certifi

ROOT = Path(__file__).resolve().parent.parent / "data" / "raw" / "thalia"
BASE = "https://www.thalia-theater.de/de/api/productions/{id}/?format=json"
SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
PAUSE_SECONDS = 1.0
HEADERS = {"User-Agent": "Mozilla/5.0 (Kursprojekt RAG, privat, lokal)", "Accept": "application/json"}


def fetch(url):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=30, context=SSL_CONTEXT) as response:
        return response.read().decode("utf-8")


def main():
    ids = set()
    for path in glob.glob(str(ROOT / "events_page_*.json")):
        for event in json.loads(Path(path).read_text(encoding="utf-8"))["results"]:
            if event.get("production_id"):
                ids.add(str(event["production_id"]))
    ids = sorted(ids, key=int)
    out_dir = ROOT / "productions"
    out_dir.mkdir(exist_ok=True)
    ok, failed = 0, []
    for production_id in ids:
        try:
            text = fetch(BASE.format(id=production_id))
            data = json.loads(text)
            (out_dir / f"{production_id}.json").write_text(
                json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8"
            )
            ok += 1
            print(f"{production_id}: ok")
        except Exception as error:
            failed.append(production_id)
            print(f"{production_id}: Fehler ({error})")
        time.sleep(PAUSE_SECONDS)
    print(f"Fertig: {ok} von {len(ids)} Produktionen, Fehler bei: {failed}")


if __name__ == "__main__":
    main()
