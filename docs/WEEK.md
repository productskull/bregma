# The week and goals: spec

Version 1, 26.12.2026. Follows [SPEC.md](SPEC.md) and [SETUP.md](SETUP.md).

## 1. In short

One chain in plain files: **goals** for the quarter, **outcomes** for the week, **tasks**, and the Today view. An agent helps to write the first two, the person decides, and Home shows how the week stands. There are no reminders, scores or points.

| What | Where | Skill |
|---|---|---|
| At most five goals for the quarter | `goals.md` | `goals`, about half an hour |
| Three outcomes for the week, and what will not happen | `notes/YYYY-Www-week.md` | `weekly-reset`, about fifteen minutes |
| What stays today and what moves to another day | The `scheduled` day of the tasks | `plan-day`, about five minutes |

All three run when the person asks for them.

## 2. The file of a week

Named after the ISO week the outcomes are for: `2030-W10-week.md`. Bregma reads the part under a heading **Outcomes** or **Ergebnisse** and nothing else:

```
## Outcomes

- [ ] The offer for the pond is decided (goal: A pond that holds water)
  - pond-offer.md
```

- An outcome is a checkbox at the top level. `(goal: ...)` or `(Ziel: ...)` at its end names the goal. The names of task files below it are its tasks. Both can be missing.
- At most ten are shown. The skill allows three.
- `goals.md` is for people and agents. Bregma does not read what is in it.

## 3. On Home

The card **This week**: each outcome with its checkbox, how far its tasks are, and the goal. The tasks unfold, each a link.

**How far** is stated, not judged: "no tasks yet", "not started", "started", "1 of 3 tasks done". A finished task counts wherever it was finished. A dropped one no longer counts. The streak in the Tasks card stays what it is: the streak says that something was closed, the outcomes say whether it was what mattered.

**Only the person ticks an outcome,** because finished tasks do not make an outcome true.

The card is there when the workspace has `goals.md` or the file of any week. Without a file for this week it says so in one line.

## 4. Writing

Ticking changes the mark of that one checkbox and no other byte. The request carries the version of the file, the line and its text. If the file has changed, or the line is no outcome, nothing is written. The path is made from the date and the folder in the settings, never from the request. A symbolic link is not followed.

## 5. Command and API

`bregma week [folder] [--last] [--json]`: the outcomes of this week, or of the one before.

| Call | Takes | Answers |
|---|---|---|
| `GET /week` | | `{"week", "used", "file", "version", "outcomes": [{"line", "raw", "text", "goal", "done", "tasks": [{"name", "title", "status"}], "gone"}]}` |
| `POST /week/check` | `{"version", "line", "raw", "done"}` | The same. `409 changed` when the file is another by now |

`gone` counts task files that are named but not found.

## 6. In the code

```
bregma/week/               plan (reading, ticking), cli
bregma/server/week_api.py
ui/src/cards/WeekCard.tsx
bregma/setup/templates/    goals.md, skill-goals.md, skill-weekly-reset.md, skill-plan-day.md
```
