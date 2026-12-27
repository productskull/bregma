# Tasks: spec

Version 1, 25.12.2026. **Steps 1 to 3 are built (0.3.0), step 4 since 0.4.0** (section 11). Follows [SPEC.md](SPEC.md); section 10 lists what changes there when this is built.

## 1. In short

One page for all tasks. Views sit on the page as chips, never in the menu. A view is a saved set of filters, grouping, layout and visible fields, and every one of them can be changed. Two layouts: **List** and **Board**. Tasks stay plain files.

## 2. What a task is

A `*.md` file with a `---` block, as in SPEC.md section 5. Names in the files are mapped in the settings.

| Field | Values | Meaning |
|---|---|---|
| `title` | text | |
| `status` | `open`, `in-progress`, `waiting`, `done`, `dropped` | How far it is. Shown as To do, In progress, Waiting, Done, Dropped |
| `priority` | `untriaged`, `critical`, `prioritized`, empty or `backlog` | How much it matters. Empty is shown as Backlog |
| `scheduled` | date | The day to work on it, or to look at it again |
| `due` | date | The day it must be done. Only a real deadline, never invented |
| `project`, `assignee`, `waiting_on` | text | One project. Several people are separated by commas |
| `tags` | list, `[groom/calls, garden]` | Any number of words that put tasks together. Small letters, hyphens for spaces, no `#`. A list below the key, as Obsidian writes it, and `a, b` are read too |

**A workspace with one date.** Where the settings give another field the word `scheduled`, such as `"fields": {"due": "scheduled"}` from before there were two dates, the files hold one date and it works as it did: one field **Date**, which is `due`. `two_dates` is false then. Taking that line out of the settings makes the old dates plans and leaves `due` empty. All computers that share the workspace need 0.15.0 or newer first, because an older one would then find no dates.

**Where another field has the word `tags`** in the settings, that stays so and the workspace has no tags until they get a word of their own.

An unknown status counts as To do and an unknown priority as Backlog. Both show their own word in the details and are not changed until the person changes them.

## 3. Priority and dates

The aim: capture everything, see little, and let long-term work surface when its time comes.

- **The stored priority is the person's choice.** Nothing changes it by itself.
- **Two dates, two meanings.** `scheduled` is a plan. When it has passed, the task stays in Today and says "planned for Tue 01.12.", without a warning. `due` is a promise: only it can be overdue. What comes first of the two is the day a task **comes up**; Today, This week, sorting, groups by date and lifting go by it. A plan after the last day is allowed and named.
- **A date lifts a task while it is close.** A Backlog task that comes up in 7 days or less, or has, is shown as Prioritized with the reason: "due Mon 28.12". This is worked out when it is shown and never written.
- When the date moves further out, the task sinks back by itself.
- **No date is not the same as far away.** It can mean as soon as possible. A task the person prioritized stays prioritized without a date, until they change it. It shows in This week and not in Today: what must happen today is Critical, in progress or has a date.
- Moving a lifted task to Backlog would do nothing, so the page offers what helps: a later date, or no date.
- Critical is only ever set by a person.
- Untriaged tasks are never lifted. In Triage, those with a close date come first and the chip says so: "Triage 12, 2 due".

## 4. Coming in: Untriaged

Whatever adds tasks automatically gives them `priority: untriaged` and a date only if its source names one. They show in Triage and in no other view. Triaging means choosing Critical, Prioritized or Backlog, putting it on Waiting, or dropping it. A task the person adds is never untriaged.

## 5. The page

```
Tasks                                        [ Add a task...        ]
[Triage 12] [Today 5] [This week 14] [Waiting 7] [All 93] [House 18] [+]
[Search] [filter] [Project: House x]   [group] Priority   [sort] My order   [list | board] [fields]
                                               Changed: Save | Save as new | Reset
--------------------------------------------------------------------
Critical 1
  Send the permit                      In progress   due today
Prioritized 4
  ...
```

- **Menu:** one entry, Tasks.
- **Chips:** the views in the person's order, with counts. Too many for the width scroll sideways.
- **Filter line:** the filters in use, each with a cross. Group, sort, layout and the fields on a task are on the same line. They are icons, and group and sort keep their value beside it.
- **Changed** shows only when the view on screen differs from the saved one.
- **Details** open beside the list from 1,100 px, over it below that. Esc closes. The address holds view, unsaved filters and the open task, so Back works and a link leads to the same place.

### Views

| View | Holds | Starts as |
|---|---|---|
| Triage | Untriaged | List, close dates first, then newest |
| Today | Critical, in progress, scheduled for today or earlier, due today or overdue | List by priority |
| This week | Critical, Prioritized (chosen or lifted), in progress, waiting with a date up to Sunday | Board, lanes by priority |
| Waiting | Status Waiting | List by date |
| All | Every open task that is triaged | List by priority |

These five are ordinary views that come with the app: change, rename, move or remove them. "Restore the first views" brings back missing ones and touches no others. At most 30 views.

**Filters:** text, focus (Today, This week), status, priority, project, person, waiting on, tag, due (overdue, today, 7 days, later, none; only the last day). Several values of one filter mean *or*, different filters mean *and*. Projects and people are the values found in the files; there is no list to maintain. Tags are those of open tasks, so one leaves the list with its last open task. A filter by tag also shows untriaged tasks: someone put the tag there.

**Group** (list) and **lanes** (board): priority, status (list only), project, person, tag, due, none. By tag, a view that filters by tags has only those as groups, in the order of the filter.
**Sort inside a group:** my order (default), date, title.

### List

A row has the title, then the fields chosen for it. On hover and focus, and always on touch: **Done** and **More**, as icons. In Triage: **Prioritize**, **Backlog**, **Drop** and **More**, always visible.

### Board

Columns To do, In progress, Waiting, Done. Done holds what was finished in the last 7 days. Lanes fold. A column in a lane shows 20 cards and says how many more there are. In Triage there is no board, because everything there is in one column. A card has **Done** and **More** in its lower corner, like a row.

### Dragging

| Drop | Changes |
|---|---|
| Between two tasks | The order |
| Another group or lane | That field: priority, project, person, tag (the other tags stay). In groups by date, dropping is off |
| Another column | The status. Waiting asks for whom and when to look again (`scheduled`); both can stay empty |

A copy of the task follows the pointer, the task itself stays dimmed in its place until it is dropped.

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
- Setting a finished task to an open status moves it back.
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

Under `/api/v1`, with the rules of SPEC.md section 6. Every `POST`, `PATCH` and `PUT` needs the token. `{name}` is a file name without a path, checked against the folder's own listing.

**A task**

```json
{
  "name": "pay-the-invoice.md", "version": "<hash of the file>", "editable": true,
  "title": "Pay the invoice",
  "status": "open", "status_raw": null,
  "priority": "backlog", "priority_raw": null,
  "shown_priority": "prioritized", "lifted_by": "due",
  "scheduled": null, "scheduled_raw": null, "due": "2026-12-28", "due_raw": null,
  "project": "greenhouse", "assignee": ["robin"], "waiting_on": "", "tags": ["groom/calls"],
  "completed": null, "checks": {"done": 1, "total": 3}, "place": 4
}
```

- `priority` and `shown_priority`: `untriaged`, `critical`, `prioritized`, `backlog`. In a file, backlog is an empty value; a file that says `backlog` is read the same.
- `status_raw`, `priority_raw`, `due_raw` hold the file's own words when they are not understood, otherwise `null`.
- `lifted_by` is `"due"` or `"scheduled"` when that date lifted it, otherwise `null`. `place` is the position in the order, or `null`.
- `editable` is false for a block without an end.

| Call | Takes | Answers |
|---|---|---|
| `GET /tasks` | | `{"today", "folder": {"path", "exists"}, "two_dates", "tasks": [open], "finished": [done in the last 7 days], "bad_dates", "unreadable"}` |
| `GET /tasks/{name}` | | The task with `"note"` and `"other": [{"key", "value"}]` for fields the app does not use |
| `POST /tasks` | `{"title", ...fields, "note"}`, only `title` is required | 201 `{"task", "undo"}` |
| `PATCH /tasks/{name}` | `{"version", "set": {field: value or null}, "note"}`, `set` or `note` or both | `{"task", "undo"}` |
| `POST /tasks/{name}/check` | `{"version", "line", "text", "checked"}`: the line's number in the note from 0, and its text | `{"task", "undo"}` with the note |
| `POST /undo/{id}` | | `{"task"}`, or `{"task": null}` when it undid an addition |
| `PUT /tasks/order` | `{"name", "above": [names], "before": name or null}` | `{"order": [names]}` |
| `GET /views` | | `{"version", "views": [...], "defaults": [...]}` |
| `PUT /views` | `{"version", "views"}` | `{"version", "views"}` |

- Setting `status` to `done` or `dropped` moves the file to the archive (section 6). The task in the answer then has its archive file's name. Setting a finished task that is still shown back to `open` moves it back.
- `above` is what the person sees above the drop point in that group, from the top. Those without a place get one, in that order; then the task goes right after the last of them. With `above` empty it goes right before `before`.
- `409 changed` also carries `"task"` with the file as it is now, or `null` when it is gone. `410 gone` when an undo has expired (10 minutes) or the file was changed since.
- `GET /tasks/summary` (SPEC.md section 6) stays and counts from the same code. It gains `"untriaged"`; untriaged tasks are left out of all its other numbers.

**A view**

```json
{
  "id": "house", "name": "House",
  "filters": {"text": "", "focus": null, "status": [], "priority": [], "project": ["house"], "person": [], "waiting_on": [], "tag": [], "due": []},
  "layout": "list", "group": "priority", "lanes": "none", "sort": "order",
  "show": ["due", "project", "waiting_on", "tag"]
}
```

- `id`: `^[a-z0-9-]{1,40}$`, unique. `name`: 1 to 40 characters.
- `focus`: `null`, `today`, `week`, `triage`. `due`: `overdue`, `today`, `7days`, `later`, `none`. An empty text in a list means "has none".
- `layout`: `list`, `board`. `group`: `none`, `priority`, `status`, `project`, `person`, `due`, `tag`. `lanes`: `none`, `priority`, `project`, `person`, `tag`. `sort`: `order`, `due`, `title`, `newest` (by file name).
- `show`: any of `status`, `priority`, `due`, `project`, `person`, `waiting_on`, `tag`, `checks`.
- Priority filters and groups use `shown_priority`. Unless `priority`, `focus` or a `tag` asks for them, untriaged tasks are left out.
- An app from before there were tags cannot read views that have them and shows the first five. Update every computer that shares the workspace.
- The page looks for changed views every 30 seconds and when it gets the focus, so a view made by an agent appears by itself.
- Stored in `.bregma/views.json`. Without that file the five first views are served as `views` too.

Filtering, grouping and counting happen in the browser: a few hundred tasks are sent once and refreshed as in SPEC.md section 5. The Home card uses the same numbers as the page.

**For other code in the app.** The package `bregma/tasks/` is the only place that reads or writes task files:

```python
store = TaskStore(root, settings, today=None)   # settings from workspace.load(root)
store.open() -> list[Task]; store.finished(days) -> list[Task]; store.get(name) -> Task (with .note)
store.create(fields: dict, note: str = "", name: str | None = None) -> Task
store.change(name, version, set: dict | None = None, note: str | None = None) -> Task
store.append_note(name, text) -> Task           # reads, adds at the end, writes, under the lock
```

It raises `Changed`, `Missing`, `Invalid` and `NotEditable`. `create` with a `name` that exists, also in the archive, raises `Changed`.

## 9. Keeping two copies in step

For a workspace that is the top folder of a git repository whose branch has a remote one. Off until `"sync": {"git": true}` is set in `workspace.json`. Needs git 2.38 or newer.

**When.** On opening the Tasks page, on coming back to the window, on **Sync now**, and two minutes after the last change made in the app. Coming back does nothing within a minute of the last sync. After a failure the automatic ones wait 10 minutes, so a locked password manager does not ask again and again; **Sync now** always tries.

**What is sent.** Every change in the tasks folder, its archive folder and `.bregma/`, whoever made it: the app, an editor or an agent. Those files are committed by name. Nothing else in the folder is committed, staged, stashed or reset. Commits already made by hand on the branch go along with the push.

**The whole folder** goes along with `"sync": {"git": true, "everything": true}`: notes, wiki, sources and all else that `.gitignore` does not name. This is for a workspace whose git remote is its backup. A file over 50 MB stops the sync before anything is committed and is named, because some services refuse it for good. Files that are no tasks meet as git merges them. The wiki may run on one computer only, because each remembers the pages it wrote last. Do not put a repository into a folder that another program syncs, such as a cloud drive: both would change the inside of `.git`.

**How two copies meet.** The merge is worked out beside the folder and lands in one step, only when it is complete. Until then no file is touched.

| Both sides changed | Result |
|---|---|
| Different fields of a task | Both changes |
| One finished the task, the other changed a field | Finished, in the archive, with the change |
| The note, in different places | Both changes |
| The same field to different values, or the same place in the note | **A question** |
| One removed the file, the other changed it | The changed file stays |
| Each added a different task under one file name | Both stay, this computer's gets `-2` |
| The order | This computer's, with the other's new tasks put in |
| Views, settings | Both changes; for the same view or setting this computer's |
| Any other file | As git merges it. If git cannot, nothing is merged and the page names the files |

**Questions.** While one is open nothing is merged or sent, so both versions stay as they are, each on its side. The page shows the field with both values: **This computer** or **The other copy**, for the note also **Keep both**. An answer counts only for exactly the two values that were shown. `completed` is never asked about: it follows the status.

**When it cannot.** Another file with uncommitted changes that the other copy changed too, a merge or rebase under way, no branch on the remote, no answer, a refused sign-in: nothing is lost, nothing is half done, and the page says which it is and names the files. No password prompt from git or ssh can appear; the network gets 20 seconds.

**From the terminal.** `bregma sync [folder]` runs one sync now, for changes made by a command or an agent. Exit code 0: both copies are the same, 1: a problem, 3: a question is open. It never answers a question.

**The page** has one quiet line: how long ago, and **Sync now** as an icon that turns while it runs. "Syncing" and "Not synced" are written out. It only stands out when something is wrong or a question is open. With sync off there is no line.

| Call | Takes | Answers |
|---|---|---|
| `GET /sync` | | The state |
| `POST /sync` | `{"asked": true}` for Sync now, `false` for opening and coming back | The state, at once; the work goes on behind it |
| `POST /sync/answers` | `{"answers": [{"id", "take"}]}`, `take`: `here`, `there`, `both` (note only) | The state; syncs again |

```json
{
  "on": true, "running": false, "last": "2026-12-25T18:00:00+01:00",
  "problem": {"code": "blocked", "message": "A sentence for the person.", "files": ["notes/beds.md"]},
  "questions": [{"id": "...", "name": "rake.md", "title": "Rake", "field": "due", "here": "2026-12-28", "there": "2027-01-04", "both": false}]
}
```

`last` is the last time everything was in step since the app started, or `null`. `problem` is `null` or has one of the codes `setup`, `busy`, `offline`, `refused`, `blocked`, `conflict`, `failed`. `field` is a name from section 2, `note`, `file` (the whole file, when it is not a readable task) or the file's own word for a field the app does not use.

Known limits: a change made less than two minutes before the app is stopped goes out when it is next opened. A task file renamed by hand on one side and changed on the other shows up twice.

## 10. What changes in SPEC.md

- Section 7, rule 8: writes go to `.bregma/`, the tasks folder and its archive folder. Names from a request are only used after checking them against the folder's listing.
- Section 7, rule 11: with sync on, the app talks to the workspace's own git remote, through the git program, and to nothing else.
- Section 7, rule 10: the note is rendered without raw HTML and without loading pictures from the web. Links open in a new tab, `http` and `https` only.
- Section 6: `POST` and `PATCH` as in section 8 here, and the calls of section 9.
- Two kinds of new runtime package: Markdown rendering (`react-markdown` with `remark-gfm`) and dragging (a maintained library that works by keyboard and under the CSP). Both are checked against the CSP before they are added.

## 11. Steps

| Step | Holds | Usable for | State |
|---|---|---|---|
| 1 | List, views, filters, details, reading only | Looking | Built |
| 2 | Changing, adding, finishing, undo, order and dragging in the list | Daily use on one computer | Built |
| 3 | Board with lanes | | Built |
| 4 | Sync | Daily use with a second computer | Built |

Known limits of steps 1 to 3:
- Only files directly in the tasks folder are shown, not subfolders such as a "later" folder.
- A task finished without a `completed` date does not appear under Done.
- Date fields show the browser's date format.
- Dragging by touch is untested. More does the same.
- If another program also writes `priority` by date, a choice made here can be undone by it. Switch that off there first, or at least for tasks without a date.

## 12. Done when

1. Changing one field of any file in a real workspace copy changes only that line, for every file in it.
2. A task is found, changed and finished with the keyboard alone.
3. A change made in an editor shows within 30 seconds and is never overwritten.
4. 1,000 tasks load in under a second and filter without a visible delay.
5. The page was looked at in light and dark, at 1280 and 375 px, with 0, 5 and 100 tasks in a view.

## 13. Not now

Editing several at once, repeating tasks, sub-tasks as own tasks, reminders, time tracking, views shared between people, automatic rules.

## 14. Commands

`bregma task` does what the page does with a task, and searches. It is what agents use instead of writing files by hand, and goes through `TaskStore` like the page: same lock, same checks, same archive. A running Bregma shows the changes by itself.

| Command | Does |
|---|---|
| `list` | Open tasks by date. `--focus today`, `week`, `triage` or `waiting`, `--status`, `--priority`, `--project`, `--person`, `--due overdue`, `today`, `7days`, `later` or `none`, `--tag`, `--count`. `add` and `set` take `scheduled` and `due`. An option given twice means or. The same rules as the page's filters |
| `find WORDS [--archive]` | Tasks that hold every word in the title, a field, the file name or the note, with the lines |
| `show NAME...` | Fields, note and version |
| `history NAME` | What changed when, from git, also across the move to the archive |
| `add TITLE` | A new task, `untriaged` unless `--priority` says otherwise. `--name` gives a fixed file name. Names open tasks with a similar title |
| `set NAME... FIELD=VALUE...` | Changes fields. `FIELD=` empties one |
| `tag TAG NAME...`, `untag TAG NAME...` | Puts a tag on tasks or takes it off. Other tags stay |
| `tags` | The tags of open tasks and views, with how many tasks and which views |
| `view NAME --tag TAG...` | Makes a view on the Tasks page, with the filters of `list` and `--group`, `--lanes`, `--layout`, `--sort`. Several tags are its groups. `--replace` changes one, `--remove` takes it away. Prints its address when Bregma runs |
| `views` | The views and their filters |
| `clear-tag TAG...` | Ends a group: takes the tag and all below it (`groom` also `groom/calls`) off every task, finished ones too, and removes the views that were only for it. `undo` brings the tags back, not the views |
| `edit NAME --old TEXT --new TEXT` | Replaces a passage of the note that is in it exactly once |
| `note NAME TEXT` | Adds to the note, with the day |
| `check NAME TEXT [--off]` | Ticks the one checkbox with that text |
| `done NAME...`, `drop NAME... [--why TEXT]`, `reopen NAME...` | Archive and back |
| `merge NAME --into NAME` | Adds the note to the other task and archives this one as dropped. Nothing is deleted |
| `undo ID` | Takes a change back within 7 days, if nobody has changed the file since |
| `link NAME` | The address of the task, when Bregma runs |

- **Groups for a while.** For a grooming session an agent tags tasks as `groom/WORD`, makes one view with these tags and gives the person its address. They look, drag tasks between the groups and decide. At the end `clear-tag groom` removes the tags and the view, after `--dry-run` and a yes. The part before `/` keeps such tags apart from lasting ones and lets one command clear them all.
- **Names.** The file name, with or without `.md`. `NAME@VERSION`, as `list` and `show` print it, refuses the change when the file is another version by now, and shows it as it is.
- **Several tasks** are checked and written one by one. One that fails does not stop the others. `--dry-run` on `add`, `set`, `tag`, `untag`, `clear-tag`, `done`, `drop` and `reopen` only shows what would change.
- **Folder.** `--folder`, else the workspace the current folder is in, else the last one opened.
- `--json` on every command. Long text comes from standard input with `-`.
- **Exit code:** 0 done, 1 something failed, 2 wrong use, 4 a file had changed meanwhile.
