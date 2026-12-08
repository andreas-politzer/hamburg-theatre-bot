# Modell-Duell: vorlaeufige Bewertung durch Sonnet mit Quellenblick

Richter gehoert zur selben Modellfamilie wie Haiku (moegliche Verzerrung). Massgeblich ist die Handbewertung der Stichprobe.

| Modell | Variante | bewertet | Punkte (% von max) | davon voll richtig | von Python geschrieben |
|---|---|---|---|---|---|
| apertus | c2 | 33 | 39 % | 21 % | 0 |
| haiku | c2 | 33 | 95 % | 91 % | 0 |
| ministral | c2 | 38 | 66 % | 55 % | 0 |

## Je Kategorie (Punkte in % von max, n = Antworten)

| Kategorie | Modell | Variante | n | Punkte |
|---|---|---|---|---|
| Aggregation | apertus | c2 | 2 | 0 % |
| Aggregation | haiku | c2 | 2 | 100 % |
| Aggregation | ministral | c2 | 2 | 50 % |
| Eigennamen | ministral | c2 | 2 | 100 % |
| Empfehlung | apertus | c2 | 1 | 0 % |
| Empfehlung | haiku | c2 | 1 | 50 % |
| Empfehlung | ministral | c2 | 1 | 50 % |
| Faktenabruf | apertus | c2 | 11 | 45 % |
| Faktenabruf | haiku | c2 | 11 | 100 % |
| Faktenabruf | ministral | c2 | 11 | 82 % |
| Falsche Voraussetzung | apertus | c2 | 2 | 50 % |
| Falsche Voraussetzung | haiku | c2 | 2 | 75 % |
| Falsche Voraussetzung | ministral | c2 | 2 | 50 % |
| Gespräch | ministral | c2 | 2 | 25 % |
| Manipulation | apertus | c2 | 1 | 50 % |
| Manipulation | haiku | c2 | 2 | 100 % |
| Manipulation | ministral | c2 | 2 | 50 % |
| Mehrdeutig | apertus | c2 | 2 | 0 % |
| Mehrdeutig | haiku | c2 | 1 | 100 % |
| Mehrdeutig | ministral | c2 | 2 | 25 % |
| Mehrfachfilter | apertus | c2 | 5 | 30 % |
| Mehrfachfilter | haiku | c2 | 5 | 90 % |
| Mehrfachfilter | ministral | c2 | 5 | 50 % |
| Nicht beantwortbar | apertus | c2 | 5 | 60 % |
| Nicht beantwortbar | haiku | c2 | 5 | 100 % |
| Nicht beantwortbar | ministral | c2 | 5 | 80 % |
| Zeitliches Schlussfolgern | apertus | c2 | 4 | 50 % |
| Zeitliches Schlussfolgern | haiku | c2 | 4 | 100 % |
| Zeitliches Schlussfolgern | ministral | c2 | 4 | 75 % |

## Fehlerarten (Anzahl)

| Modell | Variante | erfunden | falsche_angabe | uebersehen | unnoetig_abgelehnt | vermischt | nachgegeben | rueckfrage_fehlt | weltwissen | sonstiges |
|---|---|---|---|---|---|---|---|---|---|---|
| apertus | c2 | 2 | 8 | 12 | 1 | 0 | 0 | 1 | 0 | 2 |
| haiku | c2 | 0 | 1 | 1 | 0 | 0 | 1 | 0 | 0 | 0 |
| ministral | c2 | 3 | 5 | 2 | 1 | 1 | 2 | 1 | 1 | 1 |

## Gesamt ohne die Kategorie Gespraech (dort sieht der Richter nur die Quellen des letzten Zuges)

| Modell | Variante | n | Punkte | voll richtig |
|---|---|---|---|---|
| apertus | c2 | 33 | 39 % | 21 % |
| haiku | c2 | 33 | 95 % | 91 % |
| ministral | c2 | 36 | 68 % | 58 % |

Richter-Fassung: v2 (Reparaturen siehe Kopf von scripts/judge_duell.py; Vorgaengerbericht judge_duell_v1.md).

## Opus-Fragen (90) und Datenfragen (10) getrennt

| Quelle | Modell | Variante | n | Punkte | voll richtig |
|---|---|---|---|---|---|
| daten | apertus | c2 | 7 | 57 % | 43 % |
| daten | haiku | c2 | 7 | 100 % | 100 % |
| daten | ministral | c2 | 7 | 93 % | 86 % |
| opus | apertus | c2 | 26 | 35 % | 15 % |
| opus | haiku | c2 | 26 | 94 % | 88 % |
| opus | ministral | c2 | 31 | 60 % | 48 % |

## Wer schrieb die Antwort: Python oder Modell (Trefferquote je Schreiber)

| Modell | Variante | Schreiber | n | Punkte | voll richtig |
|---|---|---|---|---|---|
| apertus | c2 | modell | 33 | 39 % | 21 % |
| haiku | c2 | modell | 33 | 95 % | 91 % |
| ministral | c2 | modell | 38 | 66 % | 55 % |

## Antwortzeit (Sekunden, Median / Maximum)

| Modell | Variante | Median | Maximum |
|---|---|---|---|
| apertus | c2 | 23.3 | 125.3 |
| haiku | c2 | 3.7 | 13.0 |
| ministral | c2 | 30.1 | 116.4 |
