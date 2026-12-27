---
name: bregma
description: Tasks and knowledge of this workspace. Use it for tasks, to-dos, deadlines, reminders, triage, "what is next", "what is due", finishing or changing a task, and for the daily summary.
---

# Bregma

Use `bregma task` for every read and change of a task. It answers as text, or as JSON with `--json`. Edit a file in `{{folder:tasks}}/` by hand only when no command can do it, and tell the person what was missing.

| To | Run |
|---|---|
| See what is due | `bregma task list --focus today`, or `week`, `triage`, `waiting` |
| Filter | `bregma task list --project NAME --due overdue`, also `--status`, `--priority`, `--person`, `--count` |
| Search | `bregma task find WORDS`, with `--archive` for finished ones |
| Read | `bregma task show NAME`, `bregma task history NAME` |
| Know where a task stands | `bregma brief show NAME`, a short brief. `bregma brief NAME` makes one |
| Add | `bregma task add "TITLE" --project NAME --scheduled YYYY-MM-DD --due YYYY-MM-DD --note -` |
| Change fields | `bregma task set NAME... status=waiting waiting_on=Robin` |
| Group tasks for a while | `bregma task tag groom/WORD NAME...`, `untag`, `tags`. See "Groups for a session" |
| Make a view for the person | `bregma task view "NAME" --tag TAG --tag TAG`, also with the filters of `list`. `views`, `--replace`, `--remove` |
| Change the note | `bregma task note NAME "TEXT"`, `bregma task edit NAME --old "TEXT" --new "TEXT"`, `bregma task check NAME "TEXT"` |
| Close or bring back | `bregma task done NAME...`, `drop NAME... --why "TEXT"`, `reopen NAME` |
| Join two | `bregma task merge NAME --into NAME` |
| Take back | `bregma task undo ID`, with the id every change prints |
| Know what the person has open: "this one", "the second", "the list here" | `bregma now` |
| Know what they changed: "I made some changes" | `bregma changes`, `--since 30m`, `--by page` |
| Show the person | `bregma task link NAME` |
| The outcomes of the week | `bregma week`, `--last` for the week before |
| The day in short | `bregma summary` |

- `list` and `show` print `NAME@VERSION`. Give it back like this when you change the task: if someone changed it meanwhile, nothing is written and you see the task as it is now (exit code 4). Read it again before you go on.
- `-` reads long text from standard input.
- When the person says "this" or "the current one", run `bregma now` before you ask which. If it says that a note is being edited, leave that task alone until it is saved.

## Rules

1. Search before you add, also with `--archive`.
2. A task the person asks for gets what they say. Without a priority: `--priority backlog`.
3. A task you think of yourself stays `untriaged`, which is the default.
4. `scheduled` is the day the person wants to work on it or look at it again, `due` the day it must be done. Put a date into `due` only for a real deadline. Never invent one. Never set `critical` without being told.
5. Triage is the person's decision: suggest, then change what they confirm.
6. Several tasks at once: show the list with `--dry-run` first.
7. For ordering, the board or a long triage, send the person to the page Tasks.
8. Never run `bregma summary --send` without being asked.

## Groups for a session

For grooming, or whenever the person wants to look at some tasks together:

1. `bregma task tags` first. If `groom/` tags are left from last time, ask whether to clear them.
2. Suggest two to five groups with their tasks, and say why. After a yes: `bregma task tag groom/WORD NAME...` for each. Always `groom/` before the word: lasting tags are the person's own.
3. `bregma task view "Grooming" --tag groom/ONE --tag groom/TWO`, one view for all groups. Give the person the link. They can drag tasks between the groups.
4. Go through it together. `bregma now` and `bregma task list --tag groom/ONE` say how it stands. A tag decides nothing: change priority, date or status only when they confirm.
5. When they are done, or the talk moves on, clear it: `bregma task clear-tag groom --dry-run`, then without it after a yes. That takes the tags off all tasks, finished ones too, and removes the view. Never leave a session with groups still there without saying so.
[[wiki]]
[[wiki]]## Knowledge
[[wiki]]
[[wiki]]Start at `{{folder:wiki}}/index.md`. How to find and check an answer is in `AGENTS.md`. Put something worth keeping into the inbox with `bregma wiki add`. Never write in `{{folder:wiki}}/`.
