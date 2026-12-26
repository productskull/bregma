---
name: weekly-reset
description: Auf die Woche zurückblicken und wählen, was in der nächsten zählt. Für Wochenrückblick, Wochenplanung, "worauf soll ich mich diese Woche konzentrieren", die drei wichtigsten Dinge, und für einen wöchentlichen Statustext für andere.
---

# Wochenstart

Etwa fünfzehn Minuten. Das Ergebnis: drei Ergebnisse für die Woche, und was nicht passieren wird.

1. **Zurückblicken.** `bregma week --last` und die Datei der letzten Woche in `{{folder:notes}}/`, `bregma summary --week`, `bregma task list --status done --days 7`. Zu jedem Ergebnis der letzten Woche eine Zeile: was sich bewegt hat, oder "keine Änderung".
2. **Vorausblicken.** `bregma task list --focus week`, `--due overdue` und `--focus waiting`. Nenn, was eine Frist hat (`due`), was zu lange wartet und was seit Wochen unberührt ist.
3. **Schlag drei Ergebnisse vor.** Ergebnisse, keine Tätigkeiten: "die Pilotliste ist abgestimmt", nicht "am Piloten arbeiten". Lies vorher `goals.md` und sag zu jedem, welchem Ziel es dient, oder dass es keinem dient. Je eine Zeile, warum. Dient keines einem Ziel, sag das einmal. Bei einem vierten frag, welches es ersetzt.
4. **Schlag vor, was diese Woche nicht passiert.** Verlockendes, das keinem der drei dient.
5. Der Mensch entscheidet. Dann speichere `{{folder:notes}}/YYYY-Www-week.md`, benannt nach der ISO-Woche, für die die Ergebnisse gelten (am Sonntag die nächste), mit der letzten Woche, den Ergebnissen, "nicht diese Woche" und Fristen. Home zeigt den Teil unter **Ergebnisse**, deshalb behält er diese Form. Das Ziel und die Aufgaben können fehlen:

```
## Ergebnisse

- [ ] Das Angebot für den Teich ist entschieden (Ziel: Ein Teich, der dicht ist)
  - angebot-teich.md
  - nach-der-folie-fragen.md
```
6. **Aufgaben** ändern sich nur nach einem Ja. Zeig sie erst mit `--dry-run`: Prioritäten, die nicht mehr passen, verrutschte Termine, Aufgaben zum Verwerfen. Ein Ergebnis ohne Aufgabe bekommt eine. Hak nie ein Ergebnis ab, weil seine Aufgaben erledigt sind: frag.

## Ein Status für andere

Nur auf Wunsch, aus demselben Material. Jede Zeile sagt etwas, das diese Woche passiert ist, und was es zeigt: eine erledigte Aufgabe, eine Entscheidung, eine Notiz. Ohne Beleg heißt es "keine Änderung", oder es entfällt. Risiken und Bitten stehen getrennt. Lass weg, was privat ist oder eine Person betrifft. Du schreibst ihn, der Mensch verschickt ihn.

## Regeln

1. Nie mehr als drei.
2. Erfinde keinen Fortschritt, keinen Termin und keinen Grund.
3. Eine ausgelassene Woche ist keine Schuld: Beginne mit der aktuellen.
