# Tasks: spec

Version 1, 25.12.2026. **Not built yet.** Follows [SPEC.md](SPEC.md); section 10 lists what changes there when this is built.

## 1. In short

One page for all tasks. Views sit on the page as chips, never in the menu. A view is a saved set of filters, grouping, layout and visible fields, and every one of them can be changed. Two layouts: **List** and **Board**. Tasks stay plain files.

## 2. What a task is

A `*.md` file with a `---` block, as in SPEC.md section 5. Names in the files are mapped in the settings.

| Field | Values | Meaning |
|---|---|---|
| `title` | text | |
| `status` | `open`, `in-progress`, `waiting`, `done`, `dropped` | How far it is. Shown as To do, In progress, Waiting, Done, Dropped |
| `priority` | `untriaged`, `critical`, `prioritized`, empty | How much it matters. Empty is shown as Backlog |
| `due` | date | The only date. Never invented |
| `project`, `assignee`, `waiting_on` | text | One project. Several people are separated by commas |

An unknown status counts as To do and an unknown priority as Backlog. Both show their own word in the details and are not changed until the person changes them.

## 3. Priority and dates

The aim: capture everything, see little, and let long-term work surface when its time comes.

- **The stored priority is the person's choice.** Nothing changes it by itself.
- **A date lifts a task while it is close.** A Backlog task due within 7 days, or overdue, is shown as Prioritized with the reason: "due Mon 28.12". This is worked out when it is shown and never written.
- When the date moves further out, the task sinks back by itself.
- Moving a lifted task to Backlog would do nothing, so the page offers what helps: a later date, or no date.
- Critical is only ever set by a person.
- Untriaged tasks are never lifted. In Triage, those with a close date come first and the chip says so: "Triage 12, 2 due".

## 4. Coming in: Untriaged

Whatever adds tasks automatically gives them `priority: untriaged` and a date only if its source names one. They show in Triage and in no other view. Triaging means choosing Critical, Prioritized or Backlog, putting it on Waiting, or dropping it. A task the person adds is never untriaged.

## 5. The page

```
Tasks                                        [ Add a task...        ]
[Triage 12] [Today 5] [This week 14] [Waiting 7] [All 93] [House 18] [+]
[Search] [+ Filter] [Project: House x]   Group: Priority   List | Board   Show
                                               Changed: Save | Save as new | Reset
--------------------------------------------------------------------
Critical 1
  Send the permit                      In progress   due today
Prioritized 4
  ...
```

- **Menu:** one entry, Tasks.
- **Chips:** the views in the person's order, with counts. Too many for the width scroll sideways.
- **Filter line:** the filters in use, each with a cross. Group, layout and Show (which fields a row has) are on the same line.
- **Changed** shows only when the view on screen differs from the saved one.
- **Details** open beside the list from 1,100 px, over it below that. Esc closes. The address holds view, unsaved filters and the open task, so Back works and a link leads to the same place.

### Views

| View | Holds | Starts as |
|---|---|---|
| Triage | Untriaged | List, close dates first, then newest |
| Today | Critical, in progress, due today or overdue | List by priority |
| This week | Critical, Prioritized (chosen or lifted), in progress, waiting with a date up to Sunday | Board, lanes by priority |
| Waiting | Status Waiting | List by date |
| All | Every open task that is triaged | List by priority |

These five are ordinary views that come with the app: change, rename, move or remove them. "Restore the first views" brings back missing ones and touches no others. At most 30 views.

**Filters:** text, focus (Today, This week), status, priority, project, person, waiting on, due (overdue, today, 7 days, later, none). Several values of one filter mean *or*, different filters mean *and*. Projects and people are the values found in the files; there is no list to maintain.

**Group** (list) and **lanes** (board): priority, status (list only), project, person, due, none.
**Sort inside a group:** my order (default), date, title.

### List

A row has the title, then the fields chosen in Show. On hover and focus: **Done** and **More**. In Triage: **Prioritize**, **Backlog**, **Drop** and **More**, always visible.

### Board

Columns To do, In progress, Waiting, Done. Done holds what was finished in the last 7 days. Lanes fold. A column in a lane shows 20 cards and says how many more there are. In Triage there is no board, because everything there is in one column.

### Dragging

| Drop | Changes |
|---|---|
| Between two tasks | The order |
| Another group or lane | That field: priority, project, person. In groups by date, dropping is off |
| Another column | The status. Waiting asks for whom and when to look again; both can stay empty |

Everything dragging does is also in More, for keyboard and touch: Priority, Status, Project, Person, Date, Move up, Move down, To the top.

### Order

One order for all tasks, kept as a list of file names in `.bregma/order.json`. A group shows its part of it. Tasks without a place follow after those with one, by date, then title. Dropping a task among those without a place gives a place to the ones above it in that group too, so what is seen stays as it is. It is not a field in the task files, because one drag would then rewrite many of them.

### Details

Title, all fields, and the note. The note is shown as formatted text and edited as plain text. Ticking a checkbox changes that one line. Below: file name, **Copy path** and **Copy for an agent** (path, title and fields as text).

### Adding

Type a title, Enter. The task gets what the view on screen filters by: in a House view it gets the project House. In Triage and Today it goes to Prioritized, elsewhere to Backlog unless the view says otherwise. A date is added in the details. The file name is made from the title.

### Keys

`/` search, `n` new task, up and down, Enter details, `d` done, Esc back. No others for now.

### Narrow screens

The list as it is. The board shows one column at a time with the four names as tabs. Dragging is replaced by More.

## 6. Finishing, dropping, undoing

- **Done** sets the status and `completed`, and moves the file to the archive folder (`archive` in the tasks folder, can be mapped). **Dropped** does the same with its own status. Nothing is ever deleted.
- If the archive already holds a file of that name, the new one gets `-2`.
- Every change shows a line with **Undo** for 10 seconds. Undo puts the exact file back, if nobody has changed it since.

## 7. Writing files

1. Only the lines of the changed fields change. All other bytes, unknown fields and the note stay as they are.
2. A new field goes at the end of the block. An emptied field stays with an empty value.
3. A value is quoted only where YAML needs it. A value never holds a line break.
4. Each change carries the hash of the file it was made on. If the file has changed since, nothing is written, the page shows the new content and says so.
5. Written as in SPEC.md section 7: temporary file, flush, swap, under the lock.
6. A file whose block has no end can be read but not changed.

## 8. API

| Address | Does |
|---|---|
| `GET /tasks` | All open tasks and those finished in the last 7 days: `name`, `version`, fields, `shown_priority`, `lifted_by`. No notes. With the order |
| `GET /tasks/{name}` | One task with its note |
| `POST /tasks` | Adds one |
| `PATCH /tasks/{name}` | Changes fields or the note. Takes `version`. Answers the task and an `undo` id |
| `POST /tasks/{name}/check` | Ticks one checkbox: line, text and new state |
| `POST /undo/{id}` | Puts the file back |
| `PUT /tasks/order` | Moves one task: its name, the names before and after it |
| `GET`, `PUT /views` | The views, with a version |

`{name}` is a file name without a path, checked against the folder's own listing. Filtering, grouping and counting happen in the browser: a few hundred tasks are sent once and refreshed as in SPEC.md section 5. The Home card uses the same numbers as the page.

## 9. Keeping two copies in step

For a workspace that is a git repository with a remote. Off until `"sync": {"git": true}` is set in the settings.

- **When:** on opening, on **Sync now**, and two minutes after the last change.
- **What:** commit only the task files and `.bregma/` files that the app changed, by name. Fetch, merge, push. Other uncommitted work in the folder is never staged, stashed or reset.
- **When it cannot:** if the merge is refused or two changes meet in one file, the merge is taken back, nothing is lost, and the page names the files.
- The page shows "Synced 5 minutes ago", or what is wrong. No prompt for a password can appear; after 20 seconds without an answer it gives up until next time.

## 10. What changes in SPEC.md

- Section 7, rule 8: writes go to `.bregma/`, the tasks folder and its archive folder. Names from a request are only used after checking them against the folder's listing.
- Section 7, rule 11: with sync on, the app talks to the workspace's own git remote, through the git program, and to nothing else.
- Section 7, rule 10: the note is rendered without raw HTML and without loading pictures from the web. Links open in a new tab, `http` and `https` only.
- Two kinds of new runtime package: Markdown rendering (`react-markdown` with `remark-gfm`) and dragging (a maintained library that works by keyboard and under the CSP). Both are checked against the CSP before they are added.

## 11. Steps

| Step | Holds | Usable for |
|---|---|---|
| 1 | List, views, filters, details, reading only | Looking |
| 2 | Changing, adding, finishing, undo, order and dragging in the list | Daily use on one computer |
| 3 | Board with lanes | |
| 4 | Sync | Daily use with a second computer |

Steps 1 to 3 are built and tested on a copy of a workspace. Real files are written only after the person has tried it.

## 12. Done when

1. Changing one field of any file in a real workspace copy changes only that line, for every file in it.
2. A task is found, changed and finished with the keyboard alone.
3. A change made in an editor shows within 30 seconds and is never overwritten.
4. 1,000 tasks load in under a second and filter without a visible delay.
5. The page was looked at in light and dark, at 1280 and 375 px, with 0, 5 and 100 tasks in a view.

## 13. Not now

Editing several at once, repeating tasks, sub-tasks as own tasks, reminders, time tracking, views shared between people, automatic rules.
