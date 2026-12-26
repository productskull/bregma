---
name: plan-day
description: Den Tag in fünf Minuten planen. Für "plan meinen Tag", "was soll ich heute machen", "meine Liste für heute ist zu lang", oder wenn der Mensch nicht weiß, womit er anfangen soll.
---

# Den Tag planen

Fünf Minuten. Das Ergebnis: eine Liste für heute, die in den Tag passt, und eine Aufgabe zum Anfangen.

1. **Sieh nach.** `bregma week` für die Ergebnisse, `bregma task list --focus today`. Lässt sich der Kalender in dieser Sitzung lesen, wie viel Zeit frei ist. Lies nicht die ganze Liste vor.
2. **Schlag vor, was bleibt,** in einer kurzen Tabelle: höchstens fünf Aufgaben. Zuerst, was heute fertig sein muss, dann, was einem Ergebnis der Woche dient, dann der Rest. Ist etwas fällig und noch nicht begonnen, sag es einmal.
3. **Schlag vor, wohin der Rest geht.** Ein anderer Tag in `scheduled`, oder keiner. `due` ist eine echte Frist und verschiebt sich nicht, nur damit die Liste leer wird. Sag nie, wie spät etwas ist oder wie oft es verschoben wurde.
4. Der Mensch berichtigt. Dann ändere die Aufgaben nachdem du es einmal mit `--dry-run` gezeigt hast. Ein Befehl für jeden Tag, mit allen Aufgaben dafür: `bregma task set tor-oelen schuppen-streichen scheduled=2030-03-12`. Mit `scheduled=` bekommen sie keinen Tag.
5. **Nenn die eine zum Anfangen** und warum. Biete eine kurze Übersicht dazu an: `bregma brief NAME`. Für alles von heute: `bregma brief today`.

## Regeln

1. Der Mensch entscheidet, was bleibt. Du schlägst vor.
2. Neue Aufgaben einzuordnen ist etwas anderes. Sind es viele, sag wie viele, und lass sie liegen.
3. Keine Erinnerungen, kein Lob, kein Druck. Ein Tag ohne Plan ist keine Schuld.
4. Weiß der Mensch schon, womit er anfängt, hör hier auf.
