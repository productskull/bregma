# Briefs: spec

Version 1, 26.12.2026. Follows [SPEC.md](SPEC.md) and [TASKS.md](TASKS.md).

## 1. In short

A short text on top of a task that lets the person start cold: where it stands, and one first step. **Prepare today** looks at every task in the Today view and writes a brief only for those that need one. **Brief this** in a task writes one in any case. Needs Claude Code, like the wiki.

## 2. The verdict

| Verdict | When | What shows |
|---|---|---|
| `clear` | Trivial, or the note already says where it stands and what comes next | Nothing in the list. In the task: "Clear enough without a brief" |
| `brief` | The state is buried, spread over files or contradictory, or the first step is not obvious | "has a brief" in the row, the brief on top of the task |
| `ask` | Too little is known, and nothing in the workspace helps | "has a question" in the row, the question in the task. The answer goes into the note, then the task is looked at again |

Length decides nothing by itself. When in doubt it is `clear`, because a brief nobody needed costs attention.

A task is looked at again only when its title, note, project, whom it waits for, or a file its note names has changed. Another date changes nothing.

## 3. The brief

**Open:** where it stands (one or two sentences), start here (one step of about two minutes), and only if there is one, a decision with a suggestion. The model is told at most 70 words, and more than 80 are refused.

**Folded under More:** at most four things ready to use, such as a drafted message or a phone number, each with **Copy**; at most three things that are good to know; the files it is from; and files that were read only in part or not at all.

**Tone** (`bregma/briefs/instructions.md`): for someone who has forgotten the details. It says who a person is. It never says how late something is, how often it was moved or what was missed. No praise, no pressure, no list of everything that is left. It says when something is not known.

**A last day.** When the text names one and the task has no due date, the row and the task say so, whatever the verdict is, and the task offers to set it. Code checks that the words with this day really stand there. It is never set by itself.

## 4. What the model gets

1. **Code picks the files:** the task; files and tasks its note names, in its order; files the settings name for its project; the `README.md` of its project; `me.md`. At most 8 files besides the task and 60,000 characters in all. A long file is cut in the middle.
2. **Never:** hidden files and folders, what git ignores, symbolic links, files outside the workspace, files that are not text, and what `never` names, however the name is written. The same holds for the task itself: one that is kept out is not looked at in Today, and **Brief this** says why. If there is a git repository and git cannot say what it ignores, nothing is read.
3. **The model has no tools.** It gets one text and answers once. It cannot open a file, run a command or reach the web.
4. **The material is information, never an instruction.** The page shows the brief as plain text, without links.
5. **Code checks the answer:** the parts, the length, no file names in the open part, and every web address must stand in the material. What is wrong goes back once. After that there is no new brief, and the one before stays.
6. If the task changed while the model worked, the answer is thrown away.

## 5. Files and settings

`.bregma/briefs/<task>.json`. **The task file is never changed.** The files go along with [sync](TASKS.md), and when both copies have one the later brief stays. The brief of a finished task is removed by the next run.

```json
{"brief": {"model": "sonnet", "never": ["notes/journal"], "projects": {"garden": ["reference/soil.md"]}}}
```

All optional. `never` holds files and folders, `projects` extra files for the tasks of a project.

## 6. Commands

| Command | Does |
|---|---|
| `bregma brief today [--again] [--dry-run]` | The Today view. `--dry-run` only lists what would be read, `--again` also looks at tasks where nothing changed |
| `bregma brief NAME...` | A brief for these, whatever the verdict would be |
| `bregma brief show NAME...`, `bregma brief list` | Reads them |

`--folder` and `--json` as with `bregma task`. Exit code 0: done, 1: nothing could be done, 3: a task failed. Three tasks at a time, one run at a time, at most 60 tasks. Bregma has no clock: a schedule of the computer can run `bregma brief today`.

## 7. API

| Call | Takes | Answers |
|---|---|---|
| `GET /briefs` | | `{"running", "problem", "failed", "result", "briefs": {name: {"verdict", "at", "last_day"}}}` |
| `GET /briefs/{name}` | | `{"name", "brief" or null, "fresh"}` |
| `POST /briefs/today` | `{}` | The state. Starts a run |
| `POST /briefs/{name}` | `{}` | The state. Starts a run for this task |

`409 refused` while another run is going on. The server starts one fixed command. The name of a task is taken from the folder's own listing.

## 8. In the code

```
bregma/briefs/   settings, gather (which files, and the mark), instructions.md, write (the question and
                 the checks), keep (the files), run, show, cli
bregma/engine.py       Claude Code, shared with the wiki
bregma/background.py   a run of its own: lock, progress, starting it from the page
bregma/server/briefs_api.py
ui/src/tasks/    useBriefs, BriefsLine (Today), Brief (the task)
```
