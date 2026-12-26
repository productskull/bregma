# Tools: spec

Version 1, 26.12.2026. Follows [SPEC.md](SPEC.md) and [SUMMARY.md](SUMMARY.md), section 3.

## 1. In short

A workspace can have tools of its own: reports, checks, small helpers. The person says to their agent "build a tool for Bregma that does X", and the skill `build-tool` tells it how. A tool never draws anything. It hands over a **card**, the same one a chat gets, so every tool looks like the rest and one result works on Home, on the page Tools, in Discord or Slack and in the terminal.

Tools belong to the workspace and stay there. The app brings none.

## 2. A tool

```
tools/waiting-too-long/
  tool.json     what it is
  run.py        what it does, in any language
  data/         what it keeps for itself
```

```json
{
  "schema": 1,
  "name": "Waiting too long",
  "about": "Shows what I have been waiting for longest.",
  "run": ["python3", "run.py"],
  "inputs": [{"id": "days", "label": "Longer than, in days", "type": "number", "default": "7", "needed": true}],
  "home": true,
  "seconds": 60
}
```

- The name of the folder is the id: small letters, digits, hyphens. The folder `tools` can be mapped like the others.
- `name` and `about` are needed. Unknown keys are refused, so that a typing mistake shows.
- `run` is a list of words, never a line for a shell. **Without `run`** a skill fills the card with `bregma tool show`.
- Types of inputs: `text`, `number`, `date`, `choice` (with `choices`). `default` is always text.
- `seconds`: 1 to 3600, otherwise 120. Then it is ended, with everything it started.
- One that cannot be read is listed as `broken` with the reason, and the others go on.

## 3. A run

- **In:** `{"inputs": {"days": 7}, "today": "2030-03-10"}` as JSON on standard input. An empty input is `null`. It starts in its own folder. Of the variables it gets only the usual ones (`HOME`, `PATH`, language), `BREGMA_WORKSPACE` and `BREGMA_TOOL_DATA`. No keys that happen to be set. What it does with `bregma` goes to this workspace, whichever was opened last. The programs `bregma` and `python3` of this Bregma come first in its `PATH`.
- **Out:** one card as JSON on standard output, at most 1 MB. An exit code other than 0 is a failure, and the end of standard error is its reason.
- **Kept:** the last result, in `.bregma/tool-<id>.json`: `at`, `ok`, `why`, `card`. After a failure the last good card stays beside the reason. The buttons of a card are not shown in the browser.
- One run of a tool at a time.

## 4. The yes

A tool is a program. It can do what the person can do, and Bregma does not pretend to lock it in. What it makes sure of:

1. **Nothing runs without a yes for exactly these files.** The yes holds a checksum of everything in the folder except `data/` and hidden files. A changed file needs a new one. A tool holds no links to files elsewhere.
2. **The yes belongs to this computer** and is not synced. A tool that comes in from another copy asks again.
3. On the page the yes stands beside what is run and which files there are, and counts only for the state that was shown.
4. **The server starts one fixed command,** `bregma tool run`, with the id of a folder that is there. What was typed goes in as data.
5. `bregma tool try` needs no yes, because whoever types it could start the program anyway. It keeps and sends nothing. The server cannot use it.

## 5. In the browser

**Tools** in the menu where the workspace has the folder: each tool with its sentence, its form, **Run** and what it said last. While one runs the page looks every two seconds. **Home** shows a card for each with `"home": true`.

## 6. Commands

| Command | Does |
|---|---|
| `bregma tool list [--json]` | All tools and their state: `ready`, `new`, `changed`, `skill`, `broken` |
| `bregma tool new ID --name --about [--no-script]` | A folder with an example that works |
| `bregma tool try ID [INPUT=VALUE...]` | Runs it and prints the card |
| `bregma tool allow ID` | The yes, from the terminal |
| `bregma tool run ID [INPUT=VALUE...] [--send]` | Runs it, keeps the card, and sends it to the chat of the settings if asked |
| `bregma tool show ID [--send]` | Keeps a card from standard input |

`--folder` as with tasks. Exit code 5: it waits for a yes. There is no clock: a schedule of the computer can run `bregma tool run`.

## 7. API

| Call | Takes | Answers |
|---|---|---|
| `GET /tools` | | `{"exists", "tools": [{"id", "name", "about", "home", "state", "problem", "run", "files", "mark", "folder", "inputs", "running", "last"}]}` |
| `POST /tools/{id}/run` | `{"inputs": {"days": "7"}}`, all as text | The same, at the latest after two seconds |
| `POST /tools/{id}/allow` | `{"mark": "..."}` as it was shown | The same. `409 changed` when the files are others by now |

## 8. Not built

- **Pages of their own.** A tool with an interface that a card cannot give. It would be a page in a frame without the sign-in and the API of the app, which can only ask for a run of its own tool and get the card and the colours.
- Buttons on a card that do something. A schedule. Tools brought by the app.

## 9. In the code

```
bregma/tools/    describe (reading tool.json, the checksum), run (the yes, running, the last result),
                 scaffold (the example), cli
bregma/server/tools_api.py
ui/src/tools/    the page, and Result, which shows a card
ui/src/cards/ToolCards.tsx
```
