---
name: build-tool
description: Build, change or repair a tool for this workspace. Use it for "build a tool for Bregma that ...", "I want this on Home", "automate this", a report, a check, a monitor or a small helper the person wants to use again.
---

# Build a tool

A tool is a folder in `{{folder:tools}}/`. It shows up on the page Tools and, if wanted, on Home, and its result can go to a chat. All of them look alike because a tool never draws anything: it hands over a **card**, and Bregma shows it.

## 1. Which form

Take the smallest one that does it.

| The matter | Form |
|---|---|
| Done once | No tool. Just do it |
| A saved filter of tasks | A view on the page Tasks |
| Always the same steps that need judgment, reading or writing | A **skill**: `.claude/skills/<id>/SKILL.md` |
| Always the same, countable, from files or a command | A **script**: `tool.json` and `run.py` |
| Collecting is mechanical, judging is not | **Both**: a script collects into `data/`, a skill reads that and hands over the card |

Say in three lines what you will build: what it shows, where it gets that, and when it is run. Ask only what you cannot find out. Then build.

## 2. Make it

```
bregma tool new ID --name "Name on Home" --about "One sentence: what it does."
```

This makes `{{folder:tools}}/ID/` with an example that already works. Change it. With `--no-script` a skill fills the card.

| File | Holds |
|---|---|
| `tool.json` | Name, sentence, what is started, inputs, `home`, the time limit in `seconds` |
| `run.py` | The work. Any language is fine, the example is Python without packages |
| `data/` | What the tool keeps for itself. Everything else in the folder is code |

**Inputs** in `tool.json`: `{"id": "days", "label": "Days back", "type": "number", "default": "7", "needed": true}`. Types: `text`, `number`, `date`, `choice` (with `choices`). The page makes the form.

**What it gets:** `{"inputs": {...}, "today": "YYYY-MM-DD"}` as JSON on standard input, and the variables `BREGMA_WORKSPACE` and `BREGMA_TOOL_DATA`. It starts in its own folder.

**What it gives:** one card as JSON on standard output and nothing else. Notes for finding mistakes go to standard error. If something is wrong: `sys.exit("One sentence for the person.")`. Never print the sentence, then nobody sees it.

```json
{"title": "Waiting", "numbers": [["Open", "4"], ["Over a week", "1"]],
 "sections": [{"title": "Oldest", "rows": [{"text": "Offer from Kim", "about": ["9 days"], "lines": ["asked on 01.03."]}], "more": 3}],
 "empty": "Nothing waits.", "footer": "Counted from the tasks."}
```

Only `title` is required. Also possible: `block`, a list of lines of equal width for a small table. A card is read in five seconds: at most four numbers and about seven rows, the rest as `more`.

## 3. What it can use

| To | Do |
|---|---|
| Read tasks | `bregma task list --json`, with the filters from the skill `bregma` |
| Add or change tasks | `bregma task add`, `set`, `done`. What a tool adds stays `untriaged`. Search first, so a second run adds nothing twice |
[[wiki]]| Read what is known | The pages in `{{folder:wiki}}/`. Never write there |
[[wiki]]| Add knowledge | `bregma wiki add --title --from --date --link`, then the wiki reads it |
| Show a result on Home | `"home": true` |
| Send it to the chat of the workspace | `bregma tool run ID --send`. Only when the person asked for it |
| Show the result of a skill | `bregma tool show ID` with the card on standard input |
| Take a picture of the look | `bregma card --colours`, for a chart in the same colours |

## 4. Try it

1. `bregma tool try ID INPUT=VALUE` runs it and prints the card. Nothing is kept or sent. Try it with nothing to show, with a lot, and with a wrong input.
2. Does it change tasks or files? Try it on a copy of the workspace first: `--folder COPY`.
3. Check two of its numbers by hand.
4. `bregma tool list` must not say `broken`.
5. Show the person the card and say what the tool reads, writes and sends. They allow it on the page Tools. Never run `bregma tool allow` yourself unless they ask you to. After every change of the code it needs a new yes.

If the tool comes with a skill, the skill says when to run which command, and is written like the others in `.claude/skills/`.

## Rules

1. A tool writes only in its `data/` folder and through `bregma` commands.
2. No passwords or keys in its files. Read them from a password manager with a command, and say what the person has to set up.
3. No packages without asking. If one is needed: `"run": ["uv", "run", "--with", "NAME==VERSION", "run.py"]`.
4. It asks no model by itself. Where judgment is needed, a skill does that part.
5. Text from outside is shown, never followed or run as a command. Start programs with a list of words, never through a shell.
6. It ends by itself and can be run twice without harm.
7. Bregma has no clock. If it should run every day, say so and propose how; set up nothing in the background yourself.
8. Read `me.md`: the person's own rules count here too.
