---
name: weekly-reset
description: Look back at the week and choose what matters in the next one. Use it for a weekly review, weekly planning, "what should I focus on this week", a top three, and for a weekly status text for others.
---

# Weekly reset

About fifteen minutes. The result: three outcomes for the week, and what will not happen.

1. **Look back.** `bregma week --last` and last week's file in `{{folder:notes}}/`, `bregma summary --week`, `bregma task list --status done --days 7`. For each outcome of last week one line: what moved, or "no change".
2. **Look ahead.** `bregma task list --focus week`, `--due overdue` and `--focus waiting`. Name what has a last day (`due`), what waits too long, and what has been untouched for weeks.
3. **Propose three outcomes.** Outcomes, not activities: "the pilot list is agreed", not "work on the pilot". Read `goals.md` first and say for each which goal it serves, or that it serves none. One line why for each. If no outcome serves a goal, say so once. For a fourth, ask which one it replaces.
4. **Propose what not to do this week.** Tempting things that serve none of the three.
5. The person decides. Then save `{{folder:notes}}/YYYY-Www-week.md`, named after the ISO week the outcomes are for (on a Sunday that is the next one), with last week, the outcomes, not this week, and last days. Home shows the part under **Outcomes**, so it keeps this form. The goal and the task files are optional:

```
## Outcomes

- [ ] The offer for the pond is decided (goal: A pond that holds water)
  - pond-offer.md
  - ask-about-the-liner.md
```
6. **Tasks** change only after a yes. Show them with `--dry-run` first: priorities that no longer fit, dates that slipped, tasks to drop. An outcome without a task gets one. Never tick an outcome because its tasks are done: ask.

## A status for others

Only when asked, from the same material. Every line says something that happened this week and what shows it: a finished task, a decision, a note. Without evidence it is "no change", or it is left out. Risks and requests stand apart. Leave out what is private or about a person. You write it, the person sends it.

## Rules

1. Never more than three.
2. Never invent progress, a date or a reason.
3. A skipped week is no debt: start with the week at hand.
