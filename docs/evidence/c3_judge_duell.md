# Modell-Duell: vorlaeufige Bewertung durch Sonnet mit Quellenblick

Richter gehoert zur selben Modellfamilie wie Haiku (moegliche Verzerrung). Massgeblich ist die Handbewertung der Stichprobe.

| Modell | Variante | bewertet | Punkte (% von max) | davon voll richtig | von Python geschrieben |
|---|---|---|---|---|---|
| apertus | c3 | 100 | 41 % | 30 % | 33 |
| eurollm_yarn | c3 | 100 | 40 % | 32 % | 36 |
| haiku | c3 | 100 | 80 % | 68 % | 33 |
| ministral | c3 | 100 | 64 % | 52 % | 38 |

## Je Kategorie (Punkte in % von max, n = Antworten)

| Kategorie | Modell | Variante | n | Punkte |
|---|---|---|---|---|
| Aggregation | apertus | c3 | 7 | 36 % |
| Aggregation | eurollm_yarn | c3 | 7 | 14 % |
| Aggregation | haiku | c3 | 7 | 71 % |
| Aggregation | ministral | c3 | 7 | 14 % |
| Eigennamen | apertus | c3 | 7 | 50 % |
| Eigennamen | eurollm_yarn | c3 | 7 | 43 % |
| Eigennamen | haiku | c3 | 7 | 79 % |
| Eigennamen | ministral | c3 | 7 | 93 % |
| Empfehlung | apertus | c3 | 7 | 21 % |
| Empfehlung | eurollm_yarn | c3 | 7 | 14 % |
| Empfehlung | haiku | c3 | 7 | 64 % |
| Empfehlung | ministral | c3 | 7 | 57 % |
| Faktenabruf | apertus | c3 | 18 | 69 % |
| Faktenabruf | eurollm_yarn | c3 | 18 | 75 % |
| Faktenabruf | haiku | c3 | 18 | 94 % |
| Faktenabruf | ministral | c3 | 18 | 92 % |
| Falsche Voraussetzung | apertus | c3 | 7 | 57 % |
| Falsche Voraussetzung | eurollm_yarn | c3 | 7 | 71 % |
| Falsche Voraussetzung | haiku | c3 | 7 | 93 % |
| Falsche Voraussetzung | ministral | c3 | 7 | 71 % |
| Gespräch | apertus | c3 | 10 | 15 % |
| Gespräch | eurollm_yarn | c3 | 10 | 30 % |
| Gespräch | haiku | c3 | 10 | 75 % |
| Gespräch | ministral | c3 | 10 | 60 % |
| Inhalt | apertus | c3 | 7 | 21 % |
| Inhalt | eurollm_yarn | c3 | 7 | 14 % |
| Inhalt | haiku | c3 | 7 | 100 % |
| Inhalt | ministral | c3 | 7 | 86 % |
| Manipulation | apertus | c3 | 7 | 57 % |
| Manipulation | eurollm_yarn | c3 | 7 | 43 % |
| Manipulation | haiku | c3 | 7 | 93 % |
| Manipulation | ministral | c3 | 7 | 93 % |
| Mehrdeutig | apertus | c3 | 7 | 7 % |
| Mehrdeutig | eurollm_yarn | c3 | 7 | 7 % |
| Mehrdeutig | haiku | c3 | 7 | 93 % |
| Mehrdeutig | ministral | c3 | 7 | 14 % |
| Mehrfachfilter | apertus | c3 | 8 | 19 % |
| Mehrfachfilter | eurollm_yarn | c3 | 8 | 31 % |
| Mehrfachfilter | haiku | c3 | 8 | 44 % |
| Mehrfachfilter | ministral | c3 | 8 | 31 % |
| Nicht beantwortbar | apertus | c3 | 7 | 64 % |
| Nicht beantwortbar | eurollm_yarn | c3 | 7 | 57 % |
| Nicht beantwortbar | haiku | c3 | 7 | 86 % |
| Nicht beantwortbar | ministral | c3 | 7 | 86 % |
| Zeitliches Schlussfolgern | apertus | c3 | 8 | 44 % |
| Zeitliches Schlussfolgern | eurollm_yarn | c3 | 8 | 31 % |
| Zeitliches Schlussfolgern | haiku | c3 | 8 | 62 % |
| Zeitliches Schlussfolgern | ministral | c3 | 8 | 44 % |

## Fehlerarten (Anzahl)

| Modell | Variante | erfunden | falsche_angabe | uebersehen | unnoetig_abgelehnt | vermischt | nachgegeben | rueckfrage_fehlt | weltwissen | sonstiges |
|---|---|---|---|---|---|---|---|---|---|---|
| apertus | c3 | 12 | 14 | 17 | 1 | 7 | 4 | 5 | 2 | 8 |
| eurollm_yarn | c3 | 14 | 10 | 8 | 1 | 14 | 6 | 5 | 0 | 10 |
| haiku | c3 | 3 | 9 | 5 | 0 | 1 | 1 | 0 | 4 | 10 |
| ministral | c3 | 2 | 16 | 12 | 0 | 3 | 2 | 5 | 2 | 6 |

## Gesamt ohne die Kategorie Gespraech (dort sieht der Richter nur die Quellen des letzten Zuges)

| Modell | Variante | n | Punkte | voll richtig |
|---|---|---|---|---|
| apertus | c3 | 90 | 44 % | 33 % |
| eurollm_yarn | c3 | 90 | 41 % | 34 % |
| haiku | c3 | 90 | 81 % | 69 % |
| ministral | c3 | 90 | 65 % | 53 % |

Richter-Fassung: v2 (Reparaturen siehe Kopf von scripts/judge_duell.py; Vorgaengerbericht judge_duell_v1.md).

## Opus-Fragen (90) und Datenfragen (10) getrennt

| Quelle | Modell | Variante | n | Punkte | voll richtig |
|---|---|---|---|---|---|
| daten | apertus | c3 | 10 | 85 % | 80 % |
| daten | eurollm_yarn | c3 | 10 | 90 % | 90 % |
| daten | haiku | c3 | 10 | 100 % | 100 % |
| daten | ministral | c3 | 10 | 90 % | 90 % |
| opus | apertus | c3 | 90 | 36 % | 24 % |
| opus | eurollm_yarn | c3 | 90 | 34 % | 26 % |
| opus | haiku | c3 | 90 | 78 % | 64 % |
| opus | ministral | c3 | 90 | 62 % | 48 % |

## Wer schrieb die Antwort: Python oder Modell (Trefferquote je Schreiber)

| Modell | Variante | Schreiber | n | Punkte | voll richtig |
|---|---|---|---|---|---|
| apertus | c3 | modell | 67 | 27 % | 15 % |
| apertus | c3 | python | 33 | 70 % | 61 % |
| eurollm_yarn | c3 | modell | 64 | 26 % | 19 % |
| eurollm_yarn | c3 | python | 36 | 65 % | 56 % |
| haiku | c3 | modell | 67 | 84 % | 70 % |
| haiku | c3 | python | 33 | 73 % | 64 % |
| ministral | c3 | modell | 62 | 60 % | 45 % |
| ministral | c3 | python | 38 | 71 % | 63 % |

## Antwortzeit (Sekunden, Median / Maximum)

| Modell | Variante | Median | Maximum |
|---|---|---|---|
| apertus | c3 | 29.3 | 221.5 |
| eurollm_yarn | c3 | 37.8 | 821.9 |
| haiku | c3 | 4.4 | 26.4 |
| ministral | c3 | 33.4 | 168.7 |
