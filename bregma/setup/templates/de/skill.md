---
name: bregma
description: Aufgaben und Wissen dieses Arbeitsbereichs. Für Aufgaben, To-dos, Fristen, Erinnerungen, Sichten neuer Aufgaben, "was steht an", "was ist fällig", eine Aufgabe erledigen oder ändern, und für die Tagesübersicht.
---

# Bregma

Nimm `bregma task`, um Aufgaben zu lesen und zu ändern. Es antwortet als Text oder mit `--json` als JSON. Eine Datei in `{{folder:tasks}}/` änderst du nur dann von Hand, wenn kein Befehl es kann, und sagst dann, was gefehlt hat.

| Zweck | Befehl |
|---|---|
| Was ansteht | `bregma task list --focus today`, oder `week`, `triage`, `waiting` |
| Filtern | `bregma task list --project NAME --due overdue`, auch `--status`, `--priority`, `--person`, `--count` |
| Suchen | `bregma task find WÖRTER`, mit `--archive` auch in erledigten |
| Lesen | `bregma task show NAME`, `bregma task history NAME` |
| Wissen, wo eine Aufgabe steht | `bregma brief show NAME`, eine kurze Übersicht. `bregma brief NAME` macht eine |
| Neu | `bregma task add "TITEL" --project NAME --scheduled JJJJ-MM-TT --due JJJJ-MM-TT --note -` |
| Felder ändern | `bregma task set NAME... status=waiting waiting_on=Robin` |
| Aufgaben für eine Weile gruppieren | `bregma task tag groom/WORT NAME...`, `untag`, `tags`. Siehe "Gruppen für eine Sitzung" |
| Eine Ansicht für den Menschen | `bregma task view "NAME" --tag TAG --tag TAG`, auch mit den Filtern von `list`. `views`, `--replace`, `--remove` |
| Notiz ändern | `bregma task note NAME "TEXT"`, `bregma task edit NAME --old "TEXT" --new "TEXT"`, `bregma task check NAME "TEXT"` |
| Schließen oder zurückholen | `bregma task done NAME...`, `drop NAME... --why "TEXT"`, `reopen NAME` |
| Zusammenlegen | `bregma task merge NAME --into NAME` |
| Zurücknehmen | `bregma task undo ID`, mit der Nummer, die jede Änderung ausgibt |
| Wissen, was der Mensch offen hat: "diese hier", "die zweite", "die Liste da" | `bregma now` |
| Wissen, was er geändert hat: "ich habe etwas geändert" | `bregma changes`, `--since 30m`, `--by page` |
| Dem Menschen zeigen | `bregma task link NAME` |
| Die Ergebnisse der Woche | `bregma week`, `--last` für die Woche davor |
| Der Tag in Kürze | `bregma summary` |

- `list` und `show` geben `NAME@VERSION` aus. Gib das beim Ändern so zurück: Hat jemand die Aufgabe inzwischen geändert, wird nichts geschrieben und du siehst den jetzigen Stand (Exit-Code 4). Lies sie dann neu, bevor du weitermachst.
- `-` liest langen Text von der Standardeingabe.
- Sagt der Mensch "diese" oder "die aktuelle", ruf erst `bregma now` auf, bevor du fragst, welche. Steht dort, dass eine Notiz gerade bearbeitet wird, lass die Aufgabe in Ruhe, bis sie gespeichert ist.

## Regeln

1. Erst suchen, auch mit `--archive`, dann anlegen.
2. Eine Aufgabe, um die der Mensch bittet, bekommt, was er sagt. Ohne Priorität: `--priority backlog`.
3. Eine Aufgabe, auf die du selbst kommst, bleibt `untriaged`. Das ist die Vorgabe.
4. `scheduled` ist der Tag, an dem die Person daran arbeiten oder wieder hinsehen will, `due` der Tag, an dem es fertig sein muss. In `due` kommt nur eine echte Frist. Nie ein Datum erfinden. Nie `critical` setzen, ohne dass es jemand sagt.
5. Über neue Aufgaben entscheidet der Mensch: vorschlagen, dann ändern, was er bestätigt.
6. Mehrere Aufgaben auf einmal: erst die Liste mit `--dry-run` zeigen.
7. Zum Ordnen, für das Board oder viele neue Aufgaben auf die Seite Tasks verweisen.
8. `bregma summary --send` nur, wenn jemand darum bittet.

## Gruppen für eine Sitzung

Zum Aufräumen der Aufgaben, oder wenn der Mensch einige zusammen ansehen will:

1. Zuerst `bregma task tags`. Sind noch `groom/`-Tags vom letzten Mal da, frag, ob sie weg können.
2. Schlag zwei bis fünf Gruppen mit ihren Aufgaben vor und sag warum. Nach einem Ja für jede: `bregma task tag groom/WORT NAME...`. Immer `groom/` vor dem Wort: bleibende Tags gehören dem Menschen.
3. `bregma task view "Aufräumen" --tag groom/EINS --tag groom/ZWEI`, eine Ansicht für alle Gruppen. Gib dem Menschen den Link. Er kann Aufgaben zwischen den Gruppen ziehen.
4. Geht sie zusammen durch. `bregma now` und `bregma task list --tag groom/EINS` sagen, wie es steht. Ein Tag entscheidet nichts: Priorität, Datum oder Status änderst du nur, wenn er es bestätigt.
5. Ist er fertig oder geht das Gespräch weiter, räum auf: `bregma task clear-tag groom --dry-run`, nach einem Ja ohne. Das nimmt die Tags von allen Aufgaben, auch von erledigten, und entfernt die Ansicht. Beende nie eine Sitzung, in der noch Gruppen stehen, ohne es zu sagen.
[[wiki]]
[[wiki]]## Wissen
[[wiki]]
[[wiki]]Fang bei `{{folder:wiki}}/index.md` an. Wie man eine Antwort findet und prüft, steht in `AGENTS.md`. Was sich zu behalten lohnt, kommt mit `bregma wiki add` in den Eingang. Schreib nie in `{{folder:wiki}}/`.
