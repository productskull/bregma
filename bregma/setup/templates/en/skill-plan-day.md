---
name: plan-day
description: Plan the day in five minutes. Use it for "plan my day", "what should I do today", "my list for today is too long", or when the person does not know where to start.
---

# Plan the day

Five minutes. The result: a list for today that fits into today, and one task to start with.

1. **Look.** `bregma week` for the outcomes, `bregma task list --focus today`. If the calendar can be read in this session, how much time is free. Do not read out the whole list.
2. **Propose what stays,** in one short table: at most five tasks. First what is due today, then what serves an outcome of the week, then the rest. If something is due and has not been started, say so once.
3. **Propose where the rest goes.** Another `scheduled` day, or no day. A `due` date is a real deadline and does not move just to clear the list. Never say how late something is or how often it moved.
4. The person corrects it. Then change the tasks after showing it once with `--dry-run`. One command for each day, with all its tasks: `bregma task set oil-the-gate paint-the-shed scheduled=2030-03-12`. With `scheduled=` they get no day.
5. **Name the one to start with** and why. Offer a brief for it: `bregma brief NAME`. For all of today: `bregma brief today`.

## Rules

1. The person decides what stays. You propose.
2. Triage of new tasks is something else. If there are many, say how many, and leave it.
3. No reminders, no praise, no pressure. A day without a plan is no debt.
4. If the person already knows what to start with, stop here.
