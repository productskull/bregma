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

**Card or card and page?** The person decides this each time, so ask, with your recommendation and one reason:

| | Card | Card and page |
|---|---|---|
| Good for | A few numbers, a chart, the most important rows. Something to glance at | Searching, sorting, comparing, going through many things one by one |
| Shown | On Home, on Tools, in a chat | The card in the same places, and its title opens the page |
| Work | Small | More to build and to keep right |

A page can be added later, so in doubt recommend the card. Say in three lines what you will build: what it shows, where it gets that, and when it is run. Ask nothing else that you can find out yourself. Then build.

## 2. Make it

```
bregma tool new ID --name "Name on Home" --about "One sentence: what it does."
```

This makes `{{folder:tools}}/ID/` with an example that already works. Change it. With `--no-script` a skill fills the card, with `--page` it gets a page too.

| File | Holds |
|---|---|
| `tool.json` | Name, sentence, what is started, inputs, `home`, the time limit in `seconds` |
| `run.py` | The work. Any language is fine, the example is Python without packages |
| `page.html` | Only with a page, named in `tool.json` as `"page": "page.html"` |
| `data/` | What the tool keeps for itself. Everything else in the folder is code |

**Inputs** in `tool.json`: `{"id": "days", "label": "Days back", "type": "number", "default": "7", "needed": true}`. Types: `text`, `number`, `date`, `choice` (with `choices`). The page makes the form.

**What it gets:** `{"inputs": {...}, "today": "YYYY-MM-DD"}` as JSON on standard input, and the variables `BREGMA_WORKSPACE` and `BREGMA_TOOL_DATA`. It starts in its own folder.

**What it gives:** one card as JSON on standard output and nothing else. Notes for finding mistakes go to standard error. If something is wrong: `sys.exit("One sentence for the person.")`. Never print the sentence, then nobody sees it.

```json
{"title": "Waiting", "numbers": [["Open", "4"], ["Over a week", "1"]],
 "sections": [{"title": "Oldest", "rows": [{"text": "Offer from Kim", "about": ["9 days"], "lines": ["asked on 01.03."]}], "more": 3}],
 "empty": "Nothing waits.", "footer": "Counted from the tasks."}
```

Only `title` is required. A chart is data, never a picture: `"bars": [{"title": "Readings", "items": [{"name": "Kim", "value": 42}, {"name": "Noor", "value": 3, "critical": true}]}]`. Bregma draws it live in the browser, as text in a chat, and in the still image. Also possible: `block`, a list of lines of equal width for a small table. A card is read in five seconds: at most four numbers and about seven rows, the rest as `more`.

**The page** holds only what stands inside the body: HTML, a `<style>`, a `<script>`. It runs sealed off, without the internet, the sign-in or any address. The look of Bregma is there already: use its classes (`card`, `stats`, `bars`, `controls`, `control`, `btn`, `note`, `tool-section`) and its variables (`var(--accent)`, `var(--s-4)`), no colours, sizes or icons of your own. Buttons have words. It talks through `bregma`:

| Call | Gives |
|---|---|
| `await bregma.last()` | The last card, or `null` |
| `await bregma.run({days: 14})` | Runs this tool, gives the new card, throws with its sentence when it fails |
| `await bregma.data()` | What `run.py` wrote into `data/page.json`: everything the page needs beyond the card |
| `bregma.show(element, card)` | Draws a card the way Home does |
| `bregma.onChange(load)` | Calls when there is a new result |

Put text into the page with `textContent`, never with `innerHTML`. To change something, the page runs the tool with an input that says what, and `run.py` does it.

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
| Send it as a still image | `bregma tool run ID --send --still`, drawn from the same layout. Discord only, needs Chrome or a relative of it |

## 4. Try it

1. `bregma tool try ID INPUT=VALUE` runs it and prints the card. Nothing is kept or sent. Try it with nothing to show, with a lot, and with a wrong input.
2. Does it change tasks or files? Try it on a copy of the workspace first: `--folder COPY`.
3. Check two of its numbers by hand.
4. `bregma tool list` must not say `broken`.
5. Has it a page? Open it (`bregma open .`, then Tools) and use it once with much, once with nothing.
6. Show the person the card and say what the tool reads, writes and sends. They allow it on the page Tools. Never run `bregma tool allow` yourself unless they ask you to. After every change of the code it needs a new yes.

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
