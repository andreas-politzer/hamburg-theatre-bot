"""Legt den aktuellen Datenstand (Rohdaten + gebaute jsonl) als Schnappschuss ab.

Aufruf (aus dem Projektordner):
    python3 scripts/archive_snapshot.py

Ergebnis: archive/snapshot_<Datum des Abrufs>.tar.gz. Bestehende Archive werden
nie ueberschrieben. Das Datum kommt aus data/raw/_probe_log.json (wie snapshot_label()).
Die Archive bleiben lokal (archive/ steht in .gitignore).
"""
import tarfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ARCHIVE = ROOT / "archive"


def main() -> None:
    log = DATA / "raw" / "_probe_log.json"
    if not log.exists():
        raise SystemExit("data/raw/_probe_log.json fehlt: erst abrufen, dann archivieren.")
    stamp = datetime.fromtimestamp(log.stat().st_mtime).strftime("%Y-%m-%d")
    ARCHIVE.mkdir(exist_ok=True)
    target = ARCHIVE / f"snapshot_{stamp}.tar.gz"
    if target.exists():
        raise SystemExit(f"{target.name} existiert schon, nichts ueberschrieben.")
    with tarfile.open(target, "w:gz") as tar:
        for item in sorted(DATA.iterdir()):
            tar.add(item, arcname=f"data/{item.name}")
    size_mb = target.stat().st_size / 1_000_000
    print(f"Gespeichert: {target} ({size_mb:.1f} MB)")


if __name__ == "__main__":
    main()
