# Theaterbot: API-Vertrag (Version 0.4, 04.12.2026)

Dieser Vertrag ist die einzige Wahrheit zwischen Backend und Frontend. Beide Seiten halten sich daran. Änderungen nur über diese Datei.

## 1. Rollen und Regeln

| Wer | Zuständig für | Arbeitet in |
|---|---|---|
| Claude (mit Andy) | Backend: Modelle, Filter, Index, Tests, API | `src/`, `api/`, `scripts/`, `tests/`, `data/` |
| Gemini (Neon, mit Andy) | Frontend: Oberfläche, Darstellung | `frontend/` |
| Andy | Entscheidungen, Abnahme | alles |

- Niemand bearbeitet die Ordner der anderen Seite. Das Frontend liest keine Dateien aus `data/` und spricht ausschließlich über diese API.
- Wünsche an den Vertrag trägt das Frontend unten unter "Offene Wünsche" ein. Das Backend entscheidet zusammen mit Andy. Änderungen an Version 0.x sind nur ergänzend (neue Felder, neue Endpunkte). Ein Bruch ändert die Hauptversion und braucht Andys Zustimmung.
- Das Backend hat einen Mock-Modus mit festen Antworten (`THEATERBOT_MOCK=1`). Standard ist die echte Pipeline; fehlen die Termindaten in `data/`, startet die App mit einer Meldung im Demo-Modus. Beispiele stehen in `docs/mock_responses.json`.

## 2. Start

Eine Adresse, ein Befehl, nur auf dem eigenen Rechner:

```bash
python -m uvicorn api.app:app --host 127.0.0.1 --port 8000
```

Das Backend liefert den Inhalt von `frontend/` unter `http://127.0.0.1:8000/` mit aus (`frontend/index.html` als Startseite). Die API liegt unter `/api/...`. Damit gibt es keine Browser-Sperren (CORS). Das Frontend braucht keinen Build-Schritt (einfaches HTML, CSS, JavaScript).

Ohne Angabe startet das echte Backend (Pipeline C3, Index, Modelle; `/api/health` meldet `"mock": false`). Der Mock-Modus mit festen Antworten (`"mock": true`) startet so:

```bash
THEATERBOT_MOCK=1 python -m uvicorn api.app:app --host 127.0.0.1 --port 8000
```

Der Start der echten Pipeline dauert etwa 20 bis 40 Sekunden (Index und Embedding-Modell werden geladen), beim allerersten Start länger, weil der Index gebaut wird. "Heute" des Bots ist der Tag des Datenstands (`THEATERBOT_TODAY=real` nimmt das echte Datum).

Lokale Modelle: `POST /api/models/{id}/activate` startet `llama-server` selbst (Log in `logs/llama_server.log`). Läuft auf Port 8080 schon ein Server, den die App nicht gestartet hat, steht in `error`, dass er im Terminal beendet werden muss.

Der API-Schlüssel für Claude Haiku bleibt im Backend (`.env`). Das Frontend bekommt ihn nie.

## 3. Feste Wortlisten (exakt so geschrieben)

Häuser (`house`): `Allee Theater / Hamburger Kammeroper (Hamburg)`, `Altonaer Theater (Hamburg)`, `Deutsches Schauspielhaus (Hamburg)`, `Ernst Deutsch Theater (Hamburg)`, `Hamburger Kammerspiele (Hamburg)`, `Kampnagel (Hamburg)`, `Komödie Winterhuder Fährhaus (Hamburg)`, `Lichthof Theater (Hamburg)`, `Ohnsorg-Theater (Hamburg)`, `Staatsoper Hamburg`, `Thalia Theater (Hamburg)`, `monsun.theater (Hamburg)`

Kartenstatus (`status`): `Karten verfügbar`, `nur noch Restkarten`, `ausverkauft`, `keine Angabe`. Wichtig: "keine Angabe" heißt unbekannt, nicht ausverkauft und nicht verfügbar. Die Oberfläche zeigt das neutral ("Status unbekannt").

Art (`kind`): `Vorstellung`, `Führung`, `sonst. Ver`, `Premiere`, `Schulvorstellung`, `VSt Gasp`, `Voraufführung`, `Premierenfeier`

Datum immer `YYYY-MM-DD`, Uhrzeit immer `HH:MM`, beides oder `null`.

## 4. Endpunkte

### GET /api/health

```json
{
  "status": "ok",
  "mock": false,
  "data_snapshot": "2026-11-30",
  "reference_date": "2026-11-30",
  "documents": 2511,
  "events": 2089,
  "houses": ["Thalia Theater (Hamburg)", "..."],
  "history": {"enabled": false, "snapshots": 1, "first_snapshot": "2026-11-30"}
}
```

`data_snapshot` ist der Tag des Datenabrufs, `reference_date` das "heute" des Bots. Beides gehört sichtbar in die Kopfzeile ("Datenstand: 30.11.2026").

### GET /api/models

```json
{
  "models": [
    {"id": "haiku", "label": "Claude Haiku 5.5", "kind": "cloud", "status": "ready", "open_weights": false, "detail": null, "note": "Referenzmodell über die Anthropic-API", "error": null},
    {"id": "apertus", "label": "Apertus 8B", "kind": "local", "status": "ready", "open_weights": true, "detail": "Apertus-8B-Instruct-2509 (Q4_K_M)", "note": "Schweizer, vollständig offenes Modell", "error": null},
    {"id": "eurollm", "label": "EuroLLM 9B", "kind": "local", "status": "offline", "open_weights": true, "detail": null, "note": null, "error": null}
  ]
}
```

`status`: `ready` (antwortet), `loading` (wird gestartet), `offline` (nicht erreichbar oder nicht geladen). Lokal ist immer nur ein Modell gleichzeitig `ready`. `error` ist Text oder `null`: Er ist gesetzt, wenn das Starten eines lokalen Modells gescheitert ist (zum Beispiel zu wenig Arbeitsspeicher). Dann steht `status` auf `offline`, und die Oberfläche zeigt `error` an.

### POST /api/models/{id}/activate

Startet ein lokales Modell (stoppt das bisher geladene). Antwort sofort `202`:

```json
{"id": "eurollm", "status": "loading"}
```

Danach `GET /api/models` alle 2 Sekunden abfragen, bis `ready` (dauert etwa 30 bis 60 Sekunden). Für `haiku` kommt `400` (`code: "not_switchable"`). Das Frontend bricht das Warten nach 180 Sekunden mit einer Meldung ab.

### POST /api/chat

Anfrage:

```json
{"message": "Was läuft heute im Thalia Theater?", "model": "haiku", "session_id": null}
```

`message`: 1 bis 1000 Zeichen. `session_id`: `null` startet ein neues Gespräch, mit einer vorhandenen ID geht es im selben Gespräch weiter (das Backend merkt sich den Verlauf).

Antwort `200`:

```json
{
  "session_id": "s_3f9a",
  "model": "haiku",
  "answer": "Heute ist Montag, der 30.11.2026. ...",
  "seconds": 4.7,
  "data_snapshot": "2026-11-30",
  "filter": {
    "source": "llm",
    "needs_events": true,
    "date_from": "2026-11-30", "date_to": "2026-11-30",
    "house": "Thalia Theater (Hamburg)", "production": null,
    "status": null, "kind": null, "on_tour": null, "limit": null
  },
  "sources": [
    {
      "kind": "termin",
      "house": "Thalia Theater (Hamburg)", "production": "No Body",
      "date": "2026-11-30", "time": "19:00", "venue": "Gaußstrasse Bühne",
      "status": "keine Angabe", "event_type": "Vorstellung",
      "score": null, "url": "https://tickets.thalia-theater.de/de/buyingflow/tickets/16336/43922/",
      "snippet": "Termin im Thalia Theater (Hamburg): No Body ..."
    }
  ]
}
```

- `answer` ist Text mit einfachem Markdown (`**fett**`, Aufzählungen, Zeilenumbrüche). Das Frontend rendert das sicher: kein rohes HTML einfügen, Text immer escapen.
- Neu in 0.2: `filter.answered_by` ist `"python"` (Fakten direkt aus den Daten geschrieben) oder `"model"` (das Sprachmodell hat formuliert). Das Frontend soll es als kleines Kennzeichen zeigen. Bei `/api/compare` und `/api/chat` ist `sources` auf 30 Einträge begrenzt.
- Neu in 0.3: Folgeangebot bei leerer Suche. `offer` ist `null` oder `{"id": "offer_7a2c", "label": "Andere Uhrzeiten zeigen (6 Termine)"}`. Es kommt nur, wenn eine Suche keinen Termin ergab, eine gelockerte Suche aber mindestens 4 Termine hätte. Bei 1 bis 3 Treffern zeigt der Bot die Alternative direkt im `answer`, dann ist `offer` `null`. Der `answer` enthält dann zusätzlich eine Rückfrage ("Soll ich ... ?"). Es gibt höchstens ein Angebot pro Antwort. Es gilt nur für den nächsten Zug: schickt der Nutzer etwas anderes als die Annahme, verfällt es.
- Neu in 0.3, Anfrage von `POST /api/chat`: optionales Feld `"offer_id": "offer_7a2c"`. Das Frontend schickt es beim Klick auf den Angebotsknopf zusammen mit `session_id`. Das Backend wertet **nur die `offer_id`** aus, nie den Text in `message` (dort kann der Knopftext stehen). Passt die ID nicht zum offenen Angebot, wird sie ignoriert und `message` normal beantwortet. Tippt der Nutzer stattdessen "ja", "gerne", "bitte" o. ä. (ganze Eingabe höchstens 4 Wörter, aus einer engen Liste), gilt das auch als Annahme. "Ja, aber ..." oder eine neue Frage ist keine Annahme. "Nein", "lieber nicht" beantwortet der Bot kurz und verwirft das Angebot.
- Neu in 0.3: `POST /api/compare` hat keine Sitzung und liefert nie ein `offer` und keine Rückfrage. Direkt gezeigte Alternativen bei 1 bis 3 Treffern stehen dort trotzdem im Text.
- Neu in 0.4: Die Antwort von `/api/chat` und jedes Eintrags in `/api/compare` enthält `waited_s` (Sekunden, die die Anfrage auf eine andere gewartet hat). `seconds` misst nur die Rechenzeit. Ist `waited_s` größer als 5, soll das Frontend es anzeigen ("wartete 170 s auf ein anderes Modell").
- Neu in 0.2: `search_summary` ist ein lesbarer Satz zur Suche ("Gesucht: Thalia Theater · heute, 01.12.2026. 3 Termine gefunden, die Liste ist vollständig.") oder `null`. Das Frontend zeigt ihn statt des internen Hinweises. `sources` enthält keine `hinweis`-Einträge mehr.
- `filter` kann `null` sein (reine Ähnlichkeitssuche). `filter.source`: `"llm"` oder `"rules"` (kommt mit Variante C). Zeige den Filter als kleine Info-Chips ("Haus: …", "Zeitraum: …").
- `sources[].kind`: `termin`, `produktion` oder `hinweis` (interner Auswahlhinweis des Bots, standardmäßig eingeklappt anzeigen). Felder, die es nicht gibt, sind `null`. `url` ist "best effort".
- `score` ist nur bei Treffern aus der Ähnlichkeitssuche gesetzt, sonst `null`.

### POST /api/compare

Eine Frage, mehrere Modelle, nacheinander ausgeführt. Kein Gesprächsverlauf.

```json
{"message": "Wann spielt das Schauspielhaus Hamlet?", "models": ["haiku", "apertus"]}
```

Antwort `200` (ein Eintrag pro Modell, in der Reihenfolge der Anfrage):

```json
{
  "message": "Wann spielt das Schauspielhaus Hamlet?",
  "results": [
    {"model": "haiku", "ok": true, "response": { "...wie bei /api/chat, ohne session_id..." }},
    {"model": "eurollm", "ok": false, "error": {"code": "model_not_ready", "message": "EuroLLM ist nicht geladen."}}
  ]
}
```

Die Gesamtzeit ist die Summe der Einzelzeiten (kann über zwei Minuten dauern).

### DELETE /api/sessions/{session_id}

Beendet ein Gespräch ("Neues Gespräch"). Antwort `204`, auch wenn die ID unbekannt ist.

### GET /api/events (Version 0.2, schon in der Attrappe vorhanden)

Terminübersicht ohne Sprachmodell, direkt aus den Daten. Parameter (alle optional): `date`, `date_from`, `date_to`, `house`, `status`, `kind`, `limit` (Standard 100, höchstens 500), `include_past` (Standard `false`, wirkt erst mit Archivdatenbank).

```json
{"count": 5, "truncated": false, "data_snapshot": "2026-11-30",
 "events": [{"event_id": "...", "house": "Ohnsorg-Theater (Hamburg)", "production": "Altes Land",
             "date": "2026-12-05", "time": "19:00", "weekday": "Samstag", "venue": "Ohnsorg Studio",
             "status": "keine Angabe", "kind": "Vorstellung", "is_on_tour": false, "url": null}]}
```

## 5. Fehler

Jeder Fehler hat dieselbe Form, mit passendem HTTP-Status:

```json
{"error": {"code": "model_not_ready", "message": "Lesbarer deutscher Text für die Anzeige."}}
```

Codes: `invalid_request` (400), `not_switchable` (400), `model_not_ready` (409), `model_failed` (502, das Modell hat nicht geantwortet), `timeout` (504), `model_timeout` (504, ein lokales Modell hat das Zeitlimit von 150 s überschritten; der Modellserver wurde beendet, das Modell muss neu aktiviert werden), `busy` (503, eine andere Anfrage lief länger als 120 s, später erneut versuchen), `internal` (500). Die Oberfläche zeigt `message` an.

## 6. Zeitverhalten (wichtig für die Oberfläche)

- Typische Zeiten: Antworten, die Python direkt aus den Daten schreibt (Terminlisten, Steckbriefe), kommen in 1 bis 10 Sekunden, auch mit lokalen Modellen. Nur freie Inhaltsfragen brauchen das Sprachmodell und können mit lokalen Modellen deutlich länger dauern.
- Das Frontend zeigt einen ruhigen Ladezustand (drehendes Zeichen, laufende Sekunden, Abbrechen-Knopf) und nennt **keine** Wartezeit-Schätzung. Erst nach 45 Sekunden darf ein freundlicher Hinweis ("Das dauert etwas länger, das Modell arbeitet noch") erscheinen. Zeitlimit der Anfrage: 300 Sekunden.
- `POST /api/chat/stream` (Server-Sent Events mit Statusmeldungen wie "Filter wird erstellt", "Termine werden gesucht", "Antwort wird geschrieben") ist für Version 0.2 reserviert. Das Frontend soll sich nicht darauf verlassen.

## 7. Datenschicht (für das Frontend unsichtbar)

- Heute liest das Backend die Dokumente aus `data/*/*.jsonl` (Stand 30.11.2026, nur Zukunft). Der Zugriff läuft über eine einzige Schnittstelle (`EventStore`), damit der Speicher später austauschbar ist.
- Geplant: Der Heimserver "georgie" ruft täglich alle Häuser ab, baut die Dokumente, legt Schnappschüsse ab und schreibt eine SQLite-Datei (`events.sqlite`) mit Tabellen für Schnappschüsse, Termine (mit `first_seen`, `last_seen`) und Statusverlauf. Es gibt genau einen Schreiber (georgie). Der Mac liest eine synchronisierte Kopie, nur lesend. Kein Netzwerkzugriff auf die Datei.
- Termine werden nie gelöscht. Dadurch können später auch vergangene Termine beantwortet werden. Für das Frontend ändert sich nur: `health.history` zeigt Archivinfos, und `GET /api/events` kann mit `include_past=true` rückwärts schauen. Bis dahin sagt der Bot ehrlich, dass sein Datenstand am 30.11.2026 beginnt.

## 8. Nicht Teil von Version 0.1

Anmeldung und Benutzerverwaltung, öffentlicher Betrieb (nur lokal, später eventuell als Bildschirmfreigabe im Videocall), Streaming, Speichern von Gesprächen über einen Neustart hinaus.

## 9. Offene Wünsche (das Frontend trägt hier ein)

(noch leer)
