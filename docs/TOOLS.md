# Tools: spec

Version 1, 26.12.2026. Built in 0.12.0. Follows [SPEC.md](SPEC.md) and [SUMMARY.md](SUMMARY.md), section 3.

## 1. In short

A workspace can have tools of its own: reports, checks, small helpers. The person says to their agent "build a tool for Bregma that does X", and the skill `build-tool` tells it how. A tool never draws anything. It hands over a **card**, the same one a chat gets, so every tool looks like the rest and one result works on Home, on the page Tools, in Discord or Slack and in the terminal.

Tools belong to the workspace and stay there. The app brings none.

## 2. A tool

```
tools/waiting-too-long/
  tool.json     what it is
  run.py        what it does, in any language
  page.html     only when it has a page of its own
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
- `page` names a file beside it (section 5). The person decides for each tool whether it gets one.
- Types of inputs: `text`, `number`, `date`, `choice` (with `choices`). `default` is always text.
- `seconds`: 1 to 3600, otherwise 120. Then it is ended, with everything it started.
- One that cannot be read is listed as `broken` with the reason, and the others go on.

## 3. A run

- **In:** `{"inputs": {"days": 7}, "today": "2030-03-10"}` as JSON on standard input. An empty input is `null`. It starts in its own folder. Of the variables it gets only the usual ones (`HOME`, `PATH`, language), `BREGMA_WORKSPACE` and `BREGMA_TOOL_DATA`. No keys that happen to be set. What it does with `bregma` goes to this workspace, whichever was opened last. The programs `bregma` and `python3` of this Bregma come first in its `PATH`.
- **Out:** one card as JSON on standard output, at most 1 MB. An exit code other than 0 is a failure, and the end of standard error is its reason.
- **Kept:** the last result, in `.bregma/tool-<id>.json`: `at`, `ok`, `why`, `card`. After a failure the last good card stays beside the reason. The buttons of a card are not shown in the browser.
- One run of a tool at a time.
- **A chart is data in the card,** never a picture ([SUMMARY.md](SUMMARY.md), section 3). So it is alive in the browser and every place shows the same.

## 4. The yes

A tool is a program. It can do what the person can do, and Bregma does not pretend to lock it in. What it makes sure of:

1. **Nothing runs without a yes for exactly these files.** The yes holds a checksum of everything in the folder except `data/` and hidden files. A changed file needs a new one. A tool holds no links to files elsewhere.
2. **The yes belongs to this computer** and is not synced. A tool that comes in from another copy asks again.
3. On the page the yes stands beside what is run and which files there are, and counts only for the state that was shown.
4. **The server starts one fixed command,** `bregma tool run`, with the id of a folder that is there. What was typed goes in as data.
5. `bregma tool try` needs no yes, because whoever types it could start the program anyway. It keeps and sends nothing. The server cannot use it.

## 5. A page of its own

For what a card cannot do: searching, sorting, going through many things. The card stays, and its title leads to the page at `/tools/<id>`.

`page.html` holds what stands inside the body. The server puts the styles, fonts and colours of the app and the kit around it and delivers all as one text at `/tool-page/<id>`, after the same yes as for the program.

**Sealed off.** The page lives in a frame without an origin: `sandbox allow-scripts allow-forms`, and a policy that loads and reaches nothing. It has no cookie, no API, no storage, cannot look at the page around it, open a window or go to another address. Opened outside of the frame it is refused.

**What it can do** is ask the page around it, through the object `bregma`: `last()`, `run(inputs)`, `data()` (the file `data/page.json`, at most 5 MB), `onChange(listener)`. The answers are for this one tool. `show(element, card)` draws a card with the component Home uses.

**The kit** (`ui/src/kit/`) is that component and those styles built as one script and one style sheet. The still image of a card (`bregma card --still`) is made from it too.

## 6. In the browser

**Tools** in the menu where the workspace has the folder, and under it each tool with a page of its own, in the order of the folders. In the collapsed menu they show when you point at Tools. Below 720 px only Tools itself is there. The page Tools: each tool with its sentence, its form, **Run** and what it said last. While one runs the page looks every two seconds. **Home** shows a card for each with `"home": true`.

## 7. Commands

| Command | Does |
|---|---|
| `bregma tool list [--json]` | All tools and their state: `ready`, `new`, `changed`, `skill`, `broken` |
| `bregma tool new ID --name --about [--no-script] [--page]` | A folder with an example that works |
| `bregma tool try ID [INPUT=VALUE...]` | Runs it and prints the card |
| `bregma tool allow ID` | The yes, from the terminal |
| `bregma tool run ID [INPUT=VALUE...] [--send [--still]]` | Runs it, keeps the card, and sends it to the chat of the settings if asked, as a still image with `--still` |
| `bregma tool show ID [--send]` | Keeps a card from standard input |

`--folder` as with tasks. Exit code 5: it waits for a yes. There is no clock: a schedule of the computer can run `bregma tool run`.

## 8. API

| Call | Takes | Answers |
|---|---|---|
| `GET /tools` | | `{"exists", "tools": [{"id", "name", "about", "home", "page", "state", "problem", "run", "files", "mark", "folder", "inputs", "running", "last"}]}` |
| `GET /tools/{id}/data` | | `{"data": ...}`, what the tool left for its page, or `null` |
| `POST /tools/{id}/run` | `{"inputs": {"days": "7"}}`, all as text | The same, at the latest after two seconds |
| `POST /tools/{id}/allow` | `{"mark": "..."}` as it was shown | The same. `409 changed` when the files are others by now |

## 9. Not built

- Buttons on a card that do something. A schedule. Tools brought by the app.

## 10. In the code

```
bregma/tools/    describe (reading tool.json, the checksum), run (the yes, running, the last result),
                 scaffold (the example), cli
bregma/server/tools_api.py
bregma/kit.py    the text around the page of a tool and around a still image
ui/src/tools/    the page Tools, ToolPage with the frame, Result
ui/src/components/CardView.tsx   how a card looks, everywhere
ui/src/kit/      the same for a frame and a still image
ui/src/cards/ToolCards.tsx
```
