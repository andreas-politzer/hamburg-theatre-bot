"""Zweiter Abruf: Monatsseiten, Detailseiten und Skripte für die restlichen Häuser (nur lesen, lokal).

Voraussetzung: scripts/probe_houses.py ist gelaufen.
Aufruf (aus dem Projektordner, .venv aktiv):
    python scripts/probe_houses_2.py
"""
import html
import re

from scripts.probe_houses import RAW, get, request, save, LOG  # gleiche Helfer wie die erste Probe
import json


def read(path):
    return (RAW / path).read_text(encoding="utf-8", errors="replace")


def main():
    # Schauspielhaus: weitere Monate
    for month in ["2027-01", "2027-02", "2027-03", "2027-04", "2027-05", "2027-06", "2027-07"]:
        get("schauspielhaus", f"monat_{month}.html",
            f"https://schauspielhaus.de/spielplan?schedule%5B0%5D=month%3A{month}")

    # Ernst Deutsch: Monatslinks mit cHash aus der Seite
    page = read("ernstdeutsch/spielplan.html")
    seen = set()
    for link in re.findall(r'href="(/spielplan\?[^"]*cHash[^"]*)"', page):
        link = html.unescape(link)
        m = re.search(r"month%5D=(\d+).*year%5D=(\d+)", link)
        if not m or link in seen:
            continue
        seen.add(link)
        get("ernstdeutsch", f"monat_{m[2]}-{int(m[1]):02d}.html", "https://www.ernst-deutsch-theater.de" + link)

    # Kammerspiele: alle Stückseiten
    page = read("kammerspiele/programm.html")
    for url in sorted(set(re.findall(r'href="(https://hamburger-kammerspiele\.de/programm/[^"#?/]+/)"', page))):
        get("kammerspiele", "stueck_" + url.rstrip("/").split("/")[-1] + ".html", url)

    # Komödie: weitere Listenseiten und alle Stückseiten der Seiten 1 und 2
    for n in (3, 4, 5):
        get("komoedie", f"spielplan_seite{n}.html", f"https://komoedie-hamburg.de/spielplan?page={n}")
    links = set()
    for name in ("spielplan.html", "spielplan_seite2.html", "spielplan_seite3.html"):
        links |= set(re.findall(r'<a href="(/(?:komoedien|komoedie-extra|familientheater)/[^"#?]+)"', read("komoedie/" + name)))
    for link in sorted(links):
        get("komoedie", "stueck_" + link.strip("/").replace("/", "_") + ".html", "https://komoedie-hamburg.de" + link)

    # Kampnagel: das Hauptskript, um den Aufruf der Kalender-API abzulesen
    get("kampnagel", "main.js", "https://kampnagel.de/assets/javascripts/08e05c6f2218024373ff.main.js")

    (RAW / "_probe_log_2.json").write_text(json.dumps(LOG, ensure_ascii=False, indent=1), encoding="utf-8")
    bad = [row for row in LOG if row[2] != 200]
    print(f"\nFertig: {len(LOG)} Abrufe, davon {len(bad)} ohne Status 200.")
    for row in bad:
        print("  nicht 200:", row[0], row[1], row[2], row[5])


if __name__ == "__main__":
    main()
