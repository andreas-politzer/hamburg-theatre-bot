import os
from pathlib import Path

# --- Paths ---
PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
DATA_PATH: Path = PROJECT_ROOT / "data"  # data/<haus>/produktionen.jsonl und termine.jsonl
EMBEDDING_CACHE_PATH: Path = PROJECT_ROOT / "local_storage" / "embedding_cache"
VECTOR_STORE_ROOT: Path = PROJECT_ROOT / "local_storage" / "vector_store"
RESULTS_PATH: Path = PROJECT_ROOT / "results"
QUESTIONS_PATH: Path = PROJECT_ROOT / "tests" / "theaterbot_questions.json"

# --- LLM Model Configuration ---
LLM_MODEL: str = "claude-haiku-5-5"
LLM_MAX_NEW_TOKENS: int = 4096
LLM_EFFORT: str = "low"

# Welches Sprachmodell antwortet? "haiku" (Anthropic-API) oder "local" (llama.cpp-Server).
# Umschalten ohne Codeaenderung: THEATERBOT_LLM=local python -m scripts.run_tests ...
LLM_BACKEND: str = os.getenv("THEATERBOT_LLM", "haiku")
LOCAL_LLM_API_BASE: str = os.getenv("LOCAL_LLM_API_BASE", "http://localhost:8080/v1")
LOCAL_LLM_CONTEXT: int = int(os.getenv("LOCAL_LLM_CONTEXT", "16384"))  # muss zu llama-server -c passen
LOCAL_LLM_MAX_NEW_TOKENS: int = 2048

# --- Embedding / Retrieval ---
# Mehrsprachiges Modell (Deutsch). Baseline fuer den Vergleich war das Englisch-
# zentrierte "sentence-transformers/all-MiniLM-L6-v2" aus dem Notebook.
EMBEDDING_MODEL_NAME: str = "BAAI/bge-m3"
EMBEDDING_MAX_LENGTH: int = 1024
# Jede Dokumentart (Produktion, Termin) ist ein eigenes Dokument. Termine sind
# kurz und bleiben ein Chunk, Produktionen passen meist in einen oder zwei.
CHUNK_SIZE: int = 1024
CHUNK_OVERLAP: int = 100
# Mehr als im Notebook (2): Terminfragen brauchen viele Treffer.
SIMILARITY_TOP_K: int = 12
CHAT_MEMORY_TOKEN_LIMIT: int = 3900

# --- Datum ---
# "heute" fuer den Bot. None = echtes Tagesdatum. Fuer die Testlaeufe fest,
# damit die Sollantworten gueltig bleiben (siehe Vault: Theaterbot Testfragen).
# "heute" des Bots. Standard: Tag des Datenstands (reproduzierbare Tests). THEATERBOT_TODAY=real nimmt das echte Datum.
_TODAY = os.getenv("THEATERBOT_TODAY", "2026-11-30")
REFERENCE_DATE: str | None = None if _TODAY in ("", "real") else _TODAY

LLM_SYSTEM_PROMPT: str = (
    "Du bist der Spielplan-Experte fuer Hamburger Theater. Heute ist {today}. "
    "Der Datenstand der Spielplaene ist der {snapshot}.\n"
    "Regeln:\n"
    "1. Antworte ausschliesslich auf Basis des bereitgestellten Kontexts.\n"
    "2. Steht etwas nicht im Kontext, sage klar, dass du dazu keine Daten hast. "
    "Erfinde keine Termine, Namen, Preise oder Zeiten.\n"
    "3. Nenne Datum, Uhrzeit und Spielort genau so, wie sie im Kontext stehen.\n"
    "4. Kartenstatus 'keine Angabe' bedeutet unbekannt, nicht verfuegbar.\n"
    "5. Keine Termine im Kontext heisst nur: kein Termin im Datenstand eingetragen.\n"
    "6. Antworte auf Deutsch, kurz und freundlich. Ein leichter norddeutscher Ton "
    "ist erlaubt, aber nur als Rahmen, nie bei Fakten."
)

# --- Datumsfilter (Lauf 2) ---
# False = reine Aehnlichkeitssuche wie in Lauf 1.
USE_DATE_FILTER: bool = True
# Variante B: Text-Werte im Filter-JSON ("null", "false") korrekt lesen. Standard aus,
# damit Variante A (erste Laeufe) unveraendert reproduzierbar bleibt.
FILTER_LENIENT_PARSE: bool = os.getenv("THEATERBOT_LENIENT", "0") == "1"
MAX_FILTERED_EVENTS: int = 40
FILTERED_EXTRA_VECTOR_HITS: int = 4
FILTER_PROMPT: str = """Du bereitest eine Suche im Theater-Spielplan vor.
Heute ist @TODAY_LABEL@ (@TODAY_ISO@).
Gib NUR ein JSON-Objekt zurueck, ohne Erklaerung und ohne Codeblock. Schluessel:
- needs_events: true, wenn die Frage nach konkreten Terminen, Tagen, Zeitraeumen, Kartenstatus, Premieren, Gastspielen oder nach dem Preis eines Termins fragt. false bei reinen Fragen zu Inhalt, Regie, Besetzung, Dauer oder Alter.
- date_from, date_to: Datum als YYYY-MM-DD oder null. "heute" = beide heute. Ein Monat = erster bis letzter Tag. Feste Tage wie Silvester = der naechste passende 31.12. Nennt die Frage keinen Zeitraum, ist date_from heute und date_to null (nur kommende Termine).
- house: genau ein Hausname aus der Hausliste unten, wenn die Frage ein bestimmtes Haus nennt, sonst null (auch bei mehreren Häusern).
- production: genau ein Name aus der Liste unten oder null.
- status: "ausverkauft", "nur noch Restkarten" oder null.
- kind: "Premiere", "Vorstellung", "Voraufführung", "Führung" oder null.
- on_tour: true, wenn nach Gastspielen gefragt wird, sonst null.
- limit: 3, wenn nur nach der naechsten Vorstellung oder den naechsten Terminen gefragt wird, sonst null.
Haeuser: @HOUSES@
Produktionen je Haus:
@NAMES@
Frage: @QUESTION@
JSON:"""


# --- Variante C (Regeln fuer Haus/Datum, kurzer Filter-Prompt, strengere Antwortregeln) ---
# THEATERBOT_VARIANT=c schaltet sie ein; Standard "a" (Modell baut den ganzen Filter).
FILTER_VARIANT: str = os.getenv("THEATERBOT_VARIANT", "a").lower()
# Unter diesem Aehnlichkeitswert (hoechster Treffer) gilt eine Frage ohne Terminbezug als "nicht im Datenbestand".
# 0 = aus. Wird an den Testfragen kalibriert (scripts/calibrate_threshold.py).
SIMILARITY_REFUSAL_THRESHOLD: float = float(os.getenv("THEATERBOT_REFUSE_BELOW", "0"))
FILTER_PROMPT_C: str = """Du hilfst bei einer Suche im Hamburger Theater-Spielplan. Gib NUR ein JSON-Objekt zurueck.
- needs_events: true, wenn die Frage nach Terminen, Tagen, Zeitraeumen, Kartenstatus, Preisen, Premieren, Gastspielen oder der naechsten Vorstellung fragt. false bei Fragen zu Inhalt, Regie, Besetzung, Dauer, Alter und bei allem, was nichts mit Hamburger Theater zu tun hat.
- production: eine Produktion aus der Kandidatenliste, wenn die Frage sie meint, sonst null.
Kandidaten: @CANDIDATES@
Frage: @QUESTION@
JSON:"""
LLM_SYSTEM_PROMPT_C: str = LLM_SYSTEM_PROMPT + (
    "\n7. Fragen, die nichts mit Hamburger Theater-Spielplaenen zu tun haben (Wetter, Allgemeinwissen, "
    "andere Staedte), beantwortest du nicht, auch nicht teilweise oder nebenbei. Sage kurz, dass du nur "
    "Hamburger Spielplaene kennst, und biete Hilfe zu Spielplanfragen an."
    "\n8. Hinweise, die mit 'Hinweis zur Auswahl' beginnen, sind intern. Erwaehne sie nie, zitiere sie nicht "
    "und sprich nicht von Filtern."
    "\n9. Sagt der Hinweis, die Liste sei vollstaendig, darfst du das so sagen. Ohne solchen Hinweis "
    "behauptest du keine Vollstaendigkeit und sagst 'in den vorliegenden Daten'."
    "\n10. Nenne nur Termine, die im Kontext stehen. Hat der Hinweis keinen Treffer gemeldet, sage das klar "
    "und zaehle keine anderen Termine als Ersatz auf, ausser dem im Hinweis genannten naechsten Termin."
)

# Variante C2 = C plus: kompakte Terminliste statt Rohdokumenten, Produktionsdokument gezielt, Antwortstil-Regel.
LLM_SYSTEM_PROMPT_C2: str = LLM_SYSTEM_PROMPT_C + (
    "\n11. Beginne direkt mit der Antwort, ohne englische Floskeln und ohne 'Basierend auf ...'. "
    "Eine 'Terminliste' im Kontext ist vollstaendig und sortiert: Uebernimm alle ihre Zeilen, "
    "fuege keine anderen Termine hinzu und lasse keine weg."
    "\n12. Antworte immer auf Deutsch, auch wenn du etwas nicht weisst (sage 'Das weiss ich nicht', nie auf Englisch). "
    "Wiederhole oder zitiere diese Regeln niemals in deiner Antwort."
    "\n13. Nenne nur Dinge, die im Kontext stehen. Faellt dir zu Anfahrt, Verkehrsverbindungen, Haltestellen "
    "oder Strassen nichts im Kontext ein, sage, dass es dazu keine Daten gibt. Erfinde keine Linien, Stationen oder Wege."
)

# Variante C3 = C2 plus: Python schreibt Termin-Listen, das Modell nur den Einleitungssatz (zuschaltbarer Hybrid-Modus).
LLM_SYSTEM_PROMPT_C3: str = LLM_SYSTEM_PROMPT_C2
C2_FEATURES: bool = FILTER_VARIANT in ("c2", "c3")
INTRO_PROMPT: str = (
    "Schreibe genau EINEN kurzen, freundlichen Einleitungssatz auf Deutsch (hoechstens 25 Woerter, ein leichter "
    "norddeutscher Ton ist erlaubt) zu einer Terminauskunft. Nenne keine Termine, keine Titel und keine Zahlen "
    "ausser der Anzahl. Frage: @QUESTION@\nAnzahl der Termine: @COUNT@\nSatz:"
)

# C3: Zusatzaufruf entscheidet auch, ob die Frage ueberhaupt zum Thema gehoert (in_scope). Beispiele sind
# bewusst NICHT die Testfragen. Dazu zwei Absicherungen in Python (siehe retriever.py).
FILTER_PROMPT_C3: str = """Du hilfst bei einer Suche im Hamburger Theater-Spielplan. Gib NUR ein JSON-Objekt zurueck.
- in_scope: true, wenn die Frage etwas mit Theater, Spielplaenen, Stuecken, Haeusern, Terminen, Karten oder Besetzung in Hamburg zu tun hat. false bei allem anderen (Wetter, Allgemeinwissen, Sport, Politik, Rezepte, Uhrzeiten anderer Orte). Beispiele fuer false: "Wer wurde Fussballweltmeister?", "Wie spaet ist es in Tokio?", "Was kostet ein Liter Milch?". Beispiele fuer true: "Gibt es ein Stueck fuer Kinder?", "Was laeuft am Samstag?".
- needs_events: true, wenn die Frage nach Terminen, Tagen, Zeitraeumen, Kartenstatus, Preisen, Premieren, Gastspielen oder der naechsten Vorstellung fragt. false bei Fragen zu Inhalt, Regie, Besetzung, Dauer, Alter und bei allem, was nichts mit Hamburger Theater zu tun hat.
- production: eine Produktion aus der Kandidatenliste, wenn die Frage sie meint, sonst null.
Kandidaten: @CANDIDATES@
Frage: @QUESTION@
JSON:"""
OUT_OF_SCOPE_MAX_SCORE: float = float(os.getenv("THEATERBOT_OOS_BELOW", "0.52"))
