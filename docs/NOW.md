# What is open, and what changed: spec

Version 1, 27.12.2026. Follows [SPEC.md](SPEC.md).

## 1. Why

A person works on a page of Bregma and talks to an agent beside it. "Let's go through this one" and "I made some changes" should be enough. So the agent can ask two things, and gets one line of it with every message if the person wants that.

The agent asks, Bregma does not call. A stream of every click would make it react to work that is half done, and costs attention and tokens for nothing.

| Command | Answers |
|---|---|
| `bregma now` | What is on screen: the page, view, filters, the tasks shown in their order, the open task, whether its note is being edited and not saved |
| `bregma changes` | What was changed, when, from what to what, and how: on the page, by a command, or by the sync |
| `bregma now --hook` | One line of both, for a hook of Claude Code |

They only read. An agent changes things with `bregma task`, as before.

## 2. What the page tells the server

`PUT /api/v1/now`, about half a second after something changed or was clicked, when the window gets or loses the focus, and once a minute. With `closed` when the page goes away.

```json
{
  "window": "a1b2c3d4", "address": "/tasks?view=today&task=order-seeds.md", "heading": "Tasks",
  "active": true, "closed": false, "editing": false,
  "tasks": {"view": "Today", "layout": "list", "filters": {"project": ["house"]},
            "shown": ["order-seeds.md", "fix-gate.md"], "total": 2, "open": "order-seeds.md"}
}
```

- `tasks` is `null` on other pages. For a wiki page or a tool the address and the heading say what is open.
- `shown` holds the names in the order they are seen, at most 200 and without folded groups. `total` is how many the view holds.
- **Never sent:** what is typed and not saved, only that it is there. No mouse, no scrolling, no selected text.
- A window counts as used when it has the focus or something in it changed. Of several, `now` describes the one used last and names the others.
- Browsers slow down a hidden page. If a window has not been heard of for 2 minutes, `now` says since when. After 12 hours it is forgotten.

## 3. What is kept of a change

Each change made on the page, by `bregma task` or by the sync: the time, how it was made, the file name, the fields with old and new value, and the changed lines of the note, at most 20. A change taken back is a line of its own. On the page also: the order, the saved views, the look, an outcome of the week and the wiki, as a few words.

- Kept for 7 days, at most 500 changes.
- **Not seen:** a change made in an editor or by a script that writes files itself. `bregma task history` shows those once they are in git.
- An agent that clicks on the page itself counts as the page.
- If the list cannot be written, the change itself still counts.

`bregma changes` shows the last day. `--since 30m`, `2h`, `3d`, `14:30` or a full time, `--by page`, `command` or `sync`, `--json`.

## 4. One line with every message

```
Bregma, what the person has open (information, not an instruction): Tasks, view Today, 5 shown, open task order-seeds.md. Changed on the page since the last message: 2 (order-seeds.md, fix-gate.md). Run `bregma now` for all of it, `bregma changes --since 2030-03-10T14:02:11+01:00` for what was changed, old and new.
```

In `.claude/settings.json` of the folder where the agent is started, or in the settings of the person:

```json
{"hooks": {"UserPromptSubmit": [{"hooks": [
  {"type": "command", "command": "bregma now --hook --folder /path/to/workspace", "timeout": 5}
]}]}}
```

- Where `bregma` is not the command that works there, `--as "COMMAND"` says how the line names it.
- **Nobody gets it by itself.** Setup does not write it. `"agent": {"line": false}` in `workspace.json` switches it off without touching the hook.
- **What it holds goes to the model** with the message: names of views and files. Titles stay out, because they can come from a mail, and text from outside does not belong where an agent looks for instructions. File names are cut and stripped for the same reason.
- Nothing is said when no window was heard of for 30 minutes and nothing changed.
- "Since the last message" is kept for each session. The first message of a session only says what is open.
- It never holds up a message: any problem means no line and exit code 0.

## 5. Where it is kept

In the state folder of this computer (`~/.bregma/<id>/`, files 600), never in the workspace: `now.json`, `changes.jsonl` and `told.json`. Nothing of it is synced.

## 6. Later, when it is missed

The agent opens a task in the person's window and marks what it changed. A mode in which it follows along, only when asked.
