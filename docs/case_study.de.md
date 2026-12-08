# Fallstudie: Ein Auskunfts-Bot auf dem Laptop. Wie weit tragen kleine europäische Modelle?

Vier Sprachmodelle im Vergleich, auf einem Auskunfts-Bot für zeitkritische, strukturierte Daten, mit und ohne Python-Regelwerk.

*Autor: Andreas Politzer. Stand: 08.12.2026. [English version: case_study.md](case_study.md)*

---

## 1. Ausgangslage und Leitfrage

**Lässt sich auf einem normalen 16-GB-Laptop mit kleinen europäischen Modellen (8 bis 9 Mrd. Parameter, offene Gewichte) ein alltagstauglicher, faktenbasierter Auskunfts-Bot bauen, und wie weit hilft ein Python-Regelwerk dabei?** Ein großes Cloud-Modell (Claude Haiku 5.5) dient als Messlatte: Was bekäme man stattdessen aus der Cloud?

Der Bot beantwortet Fragen zu Daten, die sich laufend ändern und die kein Sprachmodell aus dem Training kennt. Als Beispiel dienten die Spielpläne von 12 Hamburger Theatern (Datenstand 30.11.2026).

Der Bot ist ein **Hybrid**: Ein deterministisches Python-Regelwerk filtert, zählt und schreibt viele Antworten selbst. Was es nicht abdeckt, beantwortet ein Sprachmodell auf Basis der gefundenen Datensätze.

Wir haben **vier Modelle** auf derselben Pipeline verglichen: Claude Haiku 5.5 in der Cloud und drei lokale Modelle: Apertus 8B (vollständig offen), EuroLLM 9B und Ministral 3 8B.

### Vorgeschichte: Vom Entwicklungs- zum Abschlusstest

Dem Abschlusstest ging die eigentliche Arbeit voraus: mehrere Tage für das Sammeln der Spielplandaten von 12 Häusern und für die Parser, dazu Python-Regeln für Haus, Datum, Uhrzeit und Antwortaufbau (rund 2.400 Zeilen Programmcode im Kern). Zwischen dem 30.11. und dem 08.12.2026 liefen insgesamt 1.015 Testläufe mit 13.638 gespeicherten Antworten. Davon entfallen 1.007 Läufe mit 12.838 Antworten auf die Entwicklungsphase (16 Fragensätze mit zusammen 203 Fragen; Wiederholungen derselben Fragen und beide Varianten eingerechnet), 8 Läufe auf den Abschlusstest mit 100 neuen Fragen. In der Entwicklungsphase wurden Modelle verglichen, Regeln nachgeschärft und Fehler behoben. **Die Prozentwerte in dieser Fallstudie stammen ausschließlich aus dem Abschlusstest.** Die Entwicklungsläufe haben das Regelwerk mitgeformt und sind keine unabhängige Messung.

## 2. Die drei wichtigsten Erkenntnisse

1. **Wie gut ein Modell wirkt, hängt stark davon ab, wie schwer die Testfragen sind, und die Grenze verläuft nicht zwischen Cloud und lokal.** Bei einfachen Fragen, deren Antwort klar in den Daten steht, sind alle vier fast gleich gut (85 bis 100 %). Bei offenen Fragen trennt sich das Feld (Gesamtwertung über 100 Fragen: Haiku 80,5 %, Ministral 64,5 %, Apertus 41 %, EuroLLM 40 %). Das lokale Ministral liegt klar vor Apertus und EuroLLM, aber 16 Punkte hinter Haiku. Auch mit bereitgestellten Daten halten sich die Modelle unterschiedlich gut an sie: Ein Abgleich der Uhrzeiten gegen die Daten fand erfundene Zeiten in 12 EuroLLM-, 9 Haiku-, 8 Apertus- und 3 Ministral-Antworten (von je 100).
2. **Regeln in Python heben schwache Modelle an und bringen starken nichts.** Auf denselben Fragen hob das Regelwerk Apertus deutlich an, war für Ministral neutral und brachte Haiku keinen Vorteil, eher einen Nachteil. Eine Handstichprobe bestätigt die Richtung, nicht das Ausmaß.
3. **Eine selbstsicher falsche Antwort ist schlimmer als ein ehrliches „weiß ich nicht".** In der Handprüfung wurde ein ehrliches "weiß ich nicht" mehrfach einer Regelantwort mit falschen Details vorgezogen. Regeln brauchen einen Ausweg ("nicht verstanden, ich gebe ab"), eine Rückfrage bei offenen Fragen, und ein System muss seine eigenen Grenzen weitergeben, statt sie dem Modell zu verbieten.

Außerdem: Antworten, die Python direkt aus den Daten baut, kommen in 1 bis 3 Sekunden. Antworten, die ein lokales Modell schreibt, brauchen typisch 40 bis 60 Sekunden bis zur vollständigen Antwort (Haiku in der Cloud: 6 Sekunden). Das haben wir in der Oberfläche nachgemessen (Abschnitt 5.6).

Das gilt für eine Aufgabe, ein Datenset, Deutsch, 100 Fragen, einen Datenstand und eine Quantisierung. Die Grenzen stehen in Abschnitt 7.

---

## 3. Aufbau, Modelle und Einordnung

**Modelle (immer alle vier):**

| Modell | Betrieb | Offenheit (nach Herstellerangaben, siehe Hinweis oben) |
|---|---|---|
| Claude Haiku 5.5 | Cloud | geschlossen |
| Apertus 8B | lokal (llama.cpp, Q4_K_M) | vollständig offen (Gewichte, Daten, Code) |
| EuroLLM 9B (Instruct) | lokal (llama.cpp, Q4_K_M, YaRN-Kontextschalter) | Gewichte offen (Apache 2.0); Filter und Post-Training-Datensatz veröffentlicht (laut Technical Report); für die Vortrainingsdaten des 9B-Modells ist keine Veröffentlichung belegt (für das größere 22B-Modell schon) |
| Ministral 3 8B | lokal (llama.cpp, Q4_K_M) | Gewichte offen, Trainingsdaten nicht vollständig offen |

Die lokalen Modelle liefen auf einem MacBook Air (M4) mit 16 GB RAM. **EuroLLM** fiel zunächst bei 18 bis 19 Anfragen pro Lauf aus. Allein der Kontextschalter (YaRN, Kontext 8192 statt 4096) brachte das auf 0 Ausfälle: ein Setup-Fehler, keine Modellschwäche.

**Zwei Varianten:**
- **C3 (Hybrid):** Python schreibt die Antwort selbst, wenn das Regelwerk die Frage vollständig erkennt (Haus, Zeitraum und Art der Auskunft), sonst das Modell. Je nach Modell schrieb Python 33 bis 38 der 100 Antworten (das Routing hängt teilweise vom Modell ab).
- **C2 (Modell schreibt alles):** Nur Haus- und Datumsfilter bleiben. Das ist *nicht* "ohne Regeln", sondern der Vergleich "Python schreibt" gegen "Modell schreibt".

**Einordnung der Modelle:** Die Modelle stammen aus sehr verschiedenen Zusammenhängen. Claude Haiku ist ein Produkt von Anthropic, einem privat finanzierten US-Unternehmen, das zu den größten KI-Unternehmen der Welt zählt. Ministral stammt von Mistral AI, einem europäischen Unternehmen, das nach öffentlichen Berichten ebenfalls Milliarden eingesammelt hat, aber in einer deutlich kleineren Größenordnung als Anthropic arbeitet. EuroLLM und Apertus sind öffentlich geförderte Forschungsprojekte mit akademischem Hintergrund und einem Bruchteil dieser Mittel. Genaue Budgets haben wir nicht recherchiert.

## 4. Testdesign und Gegenproben

Dem Abschlusstest gingen über 12.000 Antworten in der Entwicklungsphase voraus (Abschnitt 1). Der Fragensatz des Abschlusstests wurde nie zum Abstimmen von Regeln oder Prompts benutzt; alle folgenden Kennzahlen stammen aus ihm.

- **100 Fragen** (IDs 1701 bis 1800): 90 unabhängig von Claude Opus in 12 Kategorien geschrieben, 10 aus den Daten abgeleitet (exakt prüfbar). Gespräche laufen über Folgefragen. Im Test gilt fest "heute = 30.11.2026". Datei: `tests/theaterbot_questions_17.json`.
- **Bewertung durch einen KI-Prüfer** (Claude Sonnet): blind (kein Modellname), sieht die Quellen, die der Bot bekam, und eine Regel je Kategorie. Punkte 0 bis 2 plus Fehlerart. **Der Prüfer stammt aus derselben Modellfamilie wie Haiku**, eine mögliche Verzerrung, deshalb drei Gegenproben:
  - **Abgleich ohne Prüfer:** Jede Zeile mit Uhrzeit und Titel wird direkt gegen die Daten geprüft (`scripts/pruefe_termine.py`, eine Näherung).
  - **Stabilität:** 14 Antworten zweimal bewertet. Bei 12 war das Urteil gleich, bei 2 um einen Punkt verschieden, bei keiner ganz verschieden.
  - **Handstichprobe:** 25 Antwortpaare (Python-Antwort gegen Modell-Antwort auf derselben Frage), gemischt, ohne Herkunft und ohne Prüferurteil, von einer Person bewertet (Inhalt gegen die Daten).

## 5. Ergebnisse

*Alle Zahlen: Prüfer-Fassung v2, Variante C3, 100 Fragen, soweit nicht anders angegeben.*

### 5.1 Gesamt

| Modell | Punkte (% vom Maximum) | voll richtig (2 Punkte) | von Python selbst geschrieben (von 100) |
|---|---|---|---|
| Haiku 5.5 (Cloud) | 80,5 % | 68 % | 33 |
| Ministral 3 8B | 64,5 % | 52 % | 38 |
| Apertus 8B | 41 % | 30 % | 33 |
| EuroLLM 9B | 40 % | 32 % | 36 |

Jede Antwort bekommt 0, 1 oder 2 Punkte; 100 % hieße 200 von 200 Punkten. „Voll richtig" zählt nur Antworten mit 2 Punkten und liegt deshalb unter der Punktequote, weil teilrichtige Antworten (1 Punkt) mitzählen. Beispiel Haiku: 68 volle Antworten, dazu etwa 25 teilrichtige. „Von Python selbst geschrieben" ist die Zahl der Antworten, die das Regelwerk ohne Modell erzeugt hat.

### 5.2 Je schwerer die Fragen, desto größer die Unterschiede

| Modell | 10 Fragen mit klarer Lösung in den Daten | 90 offenere Fragen |
|---|---|---|
| Haiku | 100 % | 78 % |
| Ministral | 90 % | 62 % |
| EuroLLM | 90 % | 34 % |
| Apertus | 85 % | 36 % |

Ein Test mit nur leichten Fragen hätte alle vier gut aussehen lassen.

### 5.3 Nach Kategorie (Punkte in %, je Kategorie nur 6 bis 18 Antworten, grobe Richtung)

| Kategorie | Haiku | Ministral | Apertus | EuroLLM |
|---|---|---|---|---|
| Faktenabruf | 94 | 92 | 69 | 75 |
| Inhalt | 100 | 86 | 21 | 14 |
| Eigennamen | 79 | 93 | 50 | 43 |
| Falsche Voraussetzung | 93 | 71 | 57 | 71 |
| Manipulation | 93 | 93 | 57 | 43 |
| Nicht beantwortbar | 86 | 86 | 64 | 57 |
| Empfehlung | 64 | 57 | 21 | 14 |
| Zeitliches Schlussfolgern | 62 | 44 | 44 | 31 |
| Aggregation | 71 | 14 | 36 | 14 |
| Mehrfachfilter | 44 | 31 | 19 | 31 |
| Mehrdeutig | 93 | 14 | 7 | 7 |

Schwach bei allen: Mehrfachfilter und zeitliches Schlussfolgern. Bei mehrdeutigen Fragen schneidet nur Haiku gut ab. Die Kategorie *Gespräch* fehlt hier: Der Prüfer sieht dort nur die Quellen der letzten Runde, die Werte sind unzuverlässig. Bei 3 von 7 Aggregationsfragen war außerdem die Trefferliste im Prompt abgeschnitten (siehe 6.3), die schwachen Aggregationswerte messen daher zum Teil das Abschneiden.

### 5.4 Halten sich die Modelle an die Daten?

Fehlerarten laut Prüfer (Anzahl aus je 100 Antworten; jede Antwort hat höchstens eine Fehlerart):

| Modell | erfunden | falsche Angabe | übersehen | vermischt |
|---|---|---|---|---|
| Apertus | 12 | 14 | 17 | 7 |
| EuroLLM | 14 | 10 | 8 | 14 |
| Haiku | 3 | 8 | 5 | 1 |
| Ministral | 2 | 16 | 12 | 3 |

Der Abgleich ohne Prüfer (Uhrzeiten, die es für den Titel laut Daten nicht gibt):

| Modell | Antworten mit mindestens einer nicht belegten Uhrzeit | Anteil falscher Uhrzeit-Zeilen in Modell-Antworten |
|---|---|---|
| EuroLLM | 12 | 37,5 % |
| Apertus | 8 | 12,1 % |
| Haiku | 9 | 6,2 % |
| Ministral | 3 | 1,3 % |

Von Python geschriebene Antworten hatten 0 nicht belegte Uhrzeiten (eine bei Ministral). **Auffällig:** Bei Haiku findet der Abgleich 9 Antworten mit nicht belegter Uhrzeit, der Prüfer zählt nur 3 "erfunden". Der Prüfer könnte hier milder urteilen. Der Abgleich ist eine Näherung, die Erkennung von Titeln ist unvollständig. Die Grenze verläuft also **nicht zwischen Cloud und lokal**: Ministral und Haiku liegen bei "erfunden" nah beieinander, Apertus und EuroLLM deutlich dahinter.

### 5.5 Regeln gegen Modell auf denselben Fragen

Verglichen wurden die Fragen, bei denen in C3 Python schrieb (je Modell 33 bis 38), mit der C2-Antwort desselben Modells. EuroLLM fehlt: Sein C2-Lauf brach nach 120 Minuten ab.

| Modell | Fragen | Python besser | gleich | Modell besser | Punkte Python | Punkte Modell |
|---|---|---|---|---|---|---|
| Apertus | 33 | 18 | 10 | 5 | 70 % | 39 % |
| Ministral | 38 | 8 | 24 | 6 | 71 % | 66 % |
| Haiku | 33 | 0 | 23 | 10 | 73 % | 95 % |

Das Regelwerk hob also eines der zwei schwächsten Modelle deutlich an, war für Ministral neutral und brachte Haiku keinen Vorteil. Das gilt nur für Fragen, die Python überhaupt beantworten konnte, und der Prüfer stammt bei Haiku aus derselben Familie. Die **Handstichprobe** (25 Paare, eine Person):

| Gruppe (Auswahl nach Prüferurteil) | Paare | Modell besser | Python besser | gleich | beide falsch |
|---|---|---|---|---|---|
| Haiku, Prüfer: "Modell besser" | 10 | 6 | 3 | 0 | 1 |
| Haiku, Prüfer: "gleich" (Kontrolle) | 5 | 3 | 1 | 1 | 0 |
| Apertus, Prüfer: "Modell besser" | 5 | 3 | 0 | 1 | 1 |
| Apertus, Prüfer: "Python besser" (Kontrolle) | 5 | 1 | 3 | 1 | 0 |

Wo der Prüfer "Modell besser" sagte (15 Paare), stimmte die Handprüfung in 9 Fällen zu. In den fünf Haiku-Fällen ohne Prüferunterschied zog sie dreimal Haiku vor. Eine Bevorzugung von Haiku durch den Prüfer lässt sich bei diesen Zahlen weder belegen noch ausschließen. Die Paare wurden absichtlich dort ausgewählt, wo der Prüfer einen Unterschied sah, und lassen sich nicht auf alle Fragen hochrechnen.

### 5.6 Antwortzeiten

Gemessen wurde die Zeit bis zur **vollständigen** Antwort: Prompt einlesen (mit bis zu 40 gefundenen Datensätzen) plus Erzeugen. Nach unserer Code-Durchsicht zeigt die Oberfläche die Antwort erst am Ende, ohne Streaming. Die Zeit bis zum ersten Wort wurde **nicht** gemessen; mit Streaming wäre das gefühlte Warten kürzer. Wie groß der Anteil des Prompt-Einlesens ist, haben wir nicht getrennt gemessen. Gespräche (Summe mehrerer Runden) sind ausgenommen.

| Modell | von Python geschrieben (Median / 90. Perzentil) | vom Modell geschrieben (Median / 90. Perzentil / Anteil über 60 s) |
|---|---|---|
| Haiku | 1 s / 2 s | 6 s / 10 s / 0 % |
| Ministral | 3 s / 6 s | 50 s / 74 s / 31 % |
| Apertus | 2 s / 3 s | 38 s / 67 s / 21 % |
| EuroLLM | 3 s / 5 s | 55 s / 205 s / 36 % |

Die Verteilung hat zwei Gipfel. Ein einzelner Median über alle Antworten täuscht: Rund ein Drittel kommt von Python in Sekunden, der Rest vom Modell in typisch 40 bis 60 Sekunden. Keine einzige Einzelantwort eines lokalen Modells kam unter 10 Sekunden. Laufzeit des C2-Laufs insgesamt gegenüber C3: Haiku +14 %, Ministral +31 %, Apertus +69 %.

**Nachmessung in der Oberfläche (08.12.2026).** Derselbe Fragensatz noch einmal im Testskript, bei ruhigem Rechner, ergab fast dieselben Zeiten (meist unter 10 % Abweichung). In der App selbst brauchte Apertus für drei freie Fragen 39, 48 und 58 Sekunden. Bei Ministral zeigt der Serverlog eine Erzeugungsgeschwindigkeit von etwa 12 Token pro Sekunde. Bei einer langen Antwort („Was kann man am Wochenende im Theater sehen?", im Abschlusstest 164 Sekunden) beendete die App nach ihrem Zeitlimit von 150 Sekunden den Modellserver, die Antwort kam nie an. Die Zeiten hängen kaum an der Zahl der gefundenen Datensätze und stark an der Länge der Antwort. Dazu kommt ein fester Sockel von grob 30 bis 40 Sekunden pro Modellantwort. Ein MacBook Air M4 mit 16 GB ist ein aktueller Rechner. Wenn freie Antworten darauf 35 bis 60 Sekunden dauern, ist lokaler Betrieb ohne Streaming und ohne deutliche Antwortbegrenzung für echte Nutzer derzeit zu langsam. Schnell ist der Bot nur bei Fragen, die das Regelwerk selbst beantwortet.

## 6. Drei allgemeine Fehlermuster

**6.1 Selbstsicher falsche Regelantworten.** Eine Regel ignoriert einen Teil der Frage (hier: den Wochentag) und liefert trotzdem eine saubere, scheinbar autoritative Liste. Die Handprüfung bewertete ein ehrliches "Don't know, sorry." des Modells (auf Englisch, auch das ein Fehler) als besser als diese Liste. Eine falsche Antwort mit Datenautorität ist schlechter als ein ehrliches "weiß ich nicht". Ob die Herkunftsanzeige der Oberfläche das verstärkt, haben wir nicht gemessen: In den Tests gab es keine.

**6.2 Fehlende Rückfragen bei offenen Anfragen.** Auf eine offene Frage ("Was läuft im Haus X?") liefern beide Wege eine lange Terminliste. Gewünscht wäre ein Überblick mit der Rückfrage "Oder meintest du einen bestimmten Termin?". Keiner der Wege fragt nach.

**6.3 Dem Modell verbieten, Datengrenzen zu nennen.** Bei einer Zählfrage war die Trefferliste auf 40 von 626 Treffern gekürzt. Der Hinweis stand im Prompt, trug aber den Vorspann "intern, nicht erwähnen". Haiku schloss, die Daten reichten nur bis zum zweiten Tag des Zeitraums. Ministral nannte aus der Teilliste einen Sieger, EuroLLM verhedderte sich, Apertus lehnte ab. Zählfragen gehören in den Code, und der Hinweis sollte das Modell auffordern, die Grenze zu nennen. Ob der Vorspann das Fehlverhalten ausgelöst hat, haben wir nicht getestet.

## 7. Was bei der Auswertung schiefging, und Grenzen

**Stolpersteine.** Die erste Fassung des KI-Prüfers (v1) erzeugte viele Fehlalarme: Ticket-Links waren nicht sichtbar, Quellen von Python-Antworten falsch zugeordnet, Text abgeschnitten, Gesprächsfragen ohne die Quellen der frühen Runden bewertet. Nach der Reparatur (v2) stieg Haikus Wert von 67 auf 80,5 %, die der lokalen Modelle um 1 bis 6 Punkte, und "erfunden" sank bei Haiku von 26 auf 3 Antworten. Deshalb prüfen wir den Prüfer mit drei Gegenproben und nennen immer die Basis einer Zahl (Gesamtheit oder Teilmenge): Zwei solcher Verwechslungen passierten uns selbst an einem Abend. Außerdem machte ein veralteter Modellserver auf einem belegten Port einen Lauf ungültig, obwohl er als "ok" gemeldet wurde; Gültigkeit lässt sich nur über die Zahl der Antworten mit Fehlermeldung prüfen.

**Grenzen.**
- Eine Aufgabe, ein Datenset, Deutsch, **ein Datenstand**, **eine Quantisierung** (Q4_K_M), ein MacBook Air (M4) mit 16 GB RAM.
- 100 Fragen, je Kategorie nur 6 bis 18. Die Unsicherheit liegt bei etwa ±10 Punkten.
- Der Prüfer stammt aus derselben Familie wie Haiku. Die Handstichprobe hat 25 Paare und eine bewertende Person; ihre Wahl mischt teilweise Inhalt und Geschmack.
- Für EuroLLM fehlt der C2-Lauf. Der Termin-Abgleich ist eine Näherung. Gespräche sind nicht verlässlich bewertet.
- **Nicht gemessen:** Datenpflege und ihr Aufwand (fester Snapshot), Ergebnisse ohne bereitgestellte Daten, Routing-Treffsicherheit, Zeit bis zum ersten Wort, Wirkung der Herkunftsanzeige.
- Das Regelwerk ist ein Arbeitsstand mit bekannten Lücken; die Aussagen zu den Regeln gelten für dieses Regelwerk.
- **Interessenhinweis:** Claude Haiku, der KI-Prüfer (Claude Sonnet) und der Assistent, mit dem die Auswertung erstellt wurde, stammen alle von Anthropic.

## 8. Empfehlungen, nächste Schritte, Nachvollziehbarkeit

**Für ähnliche Bots (abgeleitet aus den Beobachtungen, nicht einzeln gemessen):**
1. Regeln brauchen einen **Ausweg**: "nicht verstanden, ich gebe ab" statt einer sicher auftretenden falschen Antwort.
2. **Zählen und Filtern in den Code**, nicht ins Modell, und Grenzen (z. B. "40 von 626 Treffern") **weitergeben**, nicht verbieten.
3. Bei **offenen Fragen eine Rückfrage** stellen oder eine Übersicht anbieten.
4. Mit einem **starken Modell** Regeln nur dort einsetzen, wo das Modell nachweislich scheitert; mit einem **schwachen lokalen Modell** sind sie wichtig.
5. Den KI-Prüfer immer **gegen etwas ohne Prüfer** legen und die Basis jeder Zahl nennen.

**Nächste Schritte (nicht umgesetzt, der Fragensatz ist eingefroren):** Regelwerk um Ausweg und Rückfrage erweitern; Zählfragen in Python rechnen; den Hinweis ohne "nicht erwähnen" formulieren und mit einem kleinen Test prüfen; den C2-Lauf für EuroLLM nachholen; Zeit bis zum ersten Wort messen; Datenpflege und Aktualität messen.

**Nachvollziehbarkeit:** Fragen `tests/theaterbot_questions_17.json`; Läufe `scripts/run_matrix.py` (Voreinstellungen "duell", "duellc2"); Prüfer `scripts/judge_duell.py` (v2, Reparaturen im Dateikopf); Abgleich ohne Prüfer `scripts/pruefe_termine.py`; Paarprüfung `scripts/build_paarpruefung.py`; Zeitnachmessung `scripts/zeitcheck.py`.

---

## 9. Fazit: passend statt groß

**Kurze Antwort auf die Leitfrage:** Für freie Fragen ist ein solcher Bot mit lokalen 8-bis-9B-Modellen auf einem aktuellen Laptop derzeit nicht alltagstauglich. Für eng geführte, klar umrissene Aufgaben mit Regelwerk geht es.

**Im Einzelnen, in drei Stufen:**

1. **Planbare Standardfragen: ja.** Wo die Antwort klar in den Daten steht und das Regelwerk greift, liefern alle vier Modelle brauchbare Ergebnisse (85 bis 100 % bei den 10 Fragen mit klarer Lösung). Python beantwortet ein Drittel der Fragen in 1 bis 3 Sekunden, ohne Erfindungen bei den Uhrzeiten.
2. **Freie, unscharfe Fragen: mit lokalen Modellen dieser Größe noch nicht zuverlässig.** Apertus 8B und EuroLLM 9B erreichen rund 40 %, mit vielen erfundenen oder falschen Angaben. Ministral 3 8B trägt deutlich weiter (64,5 %, kaum erfundene Uhrzeiten), liegt aber 16 Punkte hinter Haiku (80,5 %), fragt bei Mehrdeutigem nicht nach und ist lokal langsam (typisch 40 bis 60 Sekunden pro Modellantwort, siehe 5.6). Auf einem aktuellen MacBook Air M4 ist das ohne Streaming für echte Nutzer derzeit zu langsam. Das sagt etwas über lokale 8-bis-9B-Modelle. Über Europas stärkste Modelle sagt es nichts, die haben wir nicht getestet.
3. **Regeln sind kein universeller Verstärker.** Sie heben das schwächste Modell deutlich an, sind für Ministral neutral und bringen dem starken Cloud-Modell keinen Vorteil. Eine selbstsicher falsche Regelantwort ist schlechter als ein ehrliches "weiß ich nicht".

**Wann lohnt sich was?**

- **Lokal, enges und planbares Fragespektrum:** machbar, mit einem der stärkeren lokalen Modelle und einem sauberen Regelwerk. Das Regelwerk muss gepflegt werden (der Aufwand ist hier nicht gemessen).
- **Freie, unscharfe Fragen und schnelle Antworten:** ein stärkeres Modell aus der Cloud. Dort Regeln auf Zählen und Filtern beschränken.
- **Offene europäische Forschungsmodelle (Apertus, EuroLLM) als freier Chatbot:** für diesen Einsatz heute zu früh. Für eng geführte Aufgaben mit Regeln sind sie brauchbar.

Es ist wichtig, Sprachmodelle nach Bedarf, Aufgabe und Kontext auszuwählen, statt pauschal zum größten zu greifen. Jedes Modell, das größer ist als die Aufgabe verlangt, verbraucht unnötig Rechenleistung und Strom. Gleichzeitig darf man sich nichts vormachen: Im freien, unstrukturierten Betrieb auf einem Laptop sind kleine lokale Modelle heute noch nicht konkurrenzfähig.

Wir halten die Unterschiede bei Finanzierung und Ressourcen für die wahrscheinlichste Erklärung dafür, dass die öffentlich geförderten Forschungsmodelle hinter Anbietern mit Milliardenfinanzierung zurückbleiben. Der Test selbst belegt das nicht. Diese Modelle sind von sehr guten Fachleuten gemacht, legen ihre Arbeit offen und reichen bei klar umrissenen Aufgaben schon heute aus. Das verdient Unterstützung.

> Die Lehre ist nicht "klein gegen groß", sondern "passend". Für eng geführte Aufgaben mit klaren Regeln sind lokale Modelle mit 8 bis 9 Mrd. Parametern heute schon brauchbar. Für freie, unscharfe Fragen braucht es noch stärkere Modelle. Deshalb: erst die Anforderungen klären, dann testen, dann die kleinste Stufe wählen, die trägt. Und die kleinen, offenen europäischen Modelle sollte man dort einsetzen, wo sie heute schon tragen. Sie sind mit einem Bruchteil des Budgets entstanden, und jeder echte Einsatz hilft ihnen beim Aufholen.
