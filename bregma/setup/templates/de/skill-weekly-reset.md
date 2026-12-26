---
name: weekly-reset
description: Auf die Woche zurückblicken und wählen, was in der nächsten zählt. Für Wochenrückblick, Wochenplanung, "worauf soll ich mich diese Woche konzentrieren", die drei wichtigsten Dinge, und für einen wöchentlichen Statustext für andere.
---

# Wochenstart

Etwa fünfzehn Minuten. Das Ergebnis: drei Ergebnisse für die Woche, und was nicht passieren wird.

1. **Zurückblicken.** Die Datei der letzten Woche in `{{folder:notes}}/`, `bregma summary --week`, `bregma task list --status done --days 7`. Zu jedem Ergebnis der letzten Woche eine Zeile: was sich bewegt hat, oder "keine Änderung".
2. **Vorausblicken.** `bregma task list --focus week`, `--due overdue` und `--focus waiting`. Nenn, was einen festen Termin hat, was zu lange wartet und was seit Wochen unberührt ist.
3. **Schlag drei Ergebnisse vor.** Ergebnisse, keine Tätigkeiten: "die Pilotliste ist abgestimmt", nicht "am Piloten arbeiten". Je eine Zeile, warum. Bei einem vierten frag, welches es ersetzt.
4. **Schlag vor, was diese Woche nicht passiert.** Verlockendes, das keinem der drei dient.
5. Der Mensch entscheidet. Dann speichere `{{folder:notes}}/YYYY-Www-week.md` mit der letzten Woche, den dreien, "nicht diese Woche" und festen Terminen.
6. **Aufgaben** ändern sich nur nach einem Ja. Zeig sie erst mit `--dry-run`: Prioritäten, die nicht mehr passen, verrutschte Termine, Aufgaben zum Verwerfen. Ein Ergebnis ohne Aufgabe bekommt eine.

## Ein Status für andere

Nur auf Wunsch, aus demselben Material. Jede Zeile sagt etwas, das diese Woche passiert ist, und was es zeigt: eine erledigte Aufgabe, eine Entscheidung, eine Notiz. Ohne Beleg heißt es "keine Änderung", oder es entfällt. Risiken und Bitten stehen getrennt. Lass weg, was privat ist oder eine Person betrifft. Du schreibst ihn, der Mensch verschickt ihn.

## Regeln

1. Nie mehr als drei.
2. Erfinde keinen Fortschritt, keinen Termin und keinen Grund.
3. Eine ausgelassene Woche ist keine Schuld: Beginne mit der aktuellen.
