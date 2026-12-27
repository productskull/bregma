# Bregma: spec

Version 0.14.0. The state of each part is in section 2. Tasks, mail, wiki, status and setup have specs of their own: [TASKS.md](TASKS.md), [WIKI.md](WIKI.md), [MAIL.md](MAIL.md), [FETCH.md](FETCH.md), [STATUS.md](STATUS.md), [SETUP.md](SETUP.md), [TOOLS.md](TOOLS.md), [UPDATE.md](UPDATE.md), [NOW.md](NOW.md).

## 1. What it is

A web home on your own computer for a folder of plain files. You open it to see what matters, act on it and start your tools, without typing commands or prompting an agent.

It points at a **workspace**: any folder. The app holds what everyone could use, the workspace holds one person's files and own tools. Nothing in the app is specific to one person or company. Two workspaces run as two servers on two ports and look different by their theme.

| Part | What it does |
|---|---|
| **Server** (`bregma/`) | Python. Runs only on this computer. Reads the workspace, answers `/api/v1`, signs the browser in |
| **UI** (`ui/`) | React and TypeScript, built with Vite into static files that the server delivers |

The server can run alone (`bregma serve`). An agent or another surface can use the same API later.

## 2. What is in it, and what is not

| Part | State |
|---|---|
| Start, sign-in, theme, app frame, Settings for the look | Built, 0.3.0 |
| Home with one card, the Tasks overview | Built, 0.3.0 |
| Tasks page: list, board, views, details, editing | Built, 0.3.0. Keeping two copies in step: built, 0.4.0 ([TASKS.md](TASKS.md), section 9) |
| Briefs: where a task stands and what to do first | Built, 0.15.0 ([BRIEFS.md](BRIEFS.md)) |
| The week and goals: outcomes on Home, skills to plan | Built, 0.15.0 ([WEEK.md](WEEK.md)) |
| Mail to tasks | Built, 0.3.0. A set of examples to test changes against is missing ([MAIL.md](MAIL.md), section 8) |
| Fetching mail from a mailbox or a folder | Built, 0.8.0 ([FETCH.md](FETCH.md)) |
| Releases and deployment | Built, 0.3.0 |
| Setup of a new workspace, in English and German | Built, 0.5.0 ([SETUP.md](SETUP.md)) |
| Status page, watching jobs on another machine | Built, 0.6.0 ([STATUS.md](STATUS.md)) |
| Wiki: sources become pages, with a feed of every change | Built, 0.9.0 ([WIKI.md](WIKI.md)) |
| What is open and what changed, for an agent beside the person | Built ([NOW.md](NOW.md)) |
| Tools of a workspace | Built, 0.12.0 ([TOOLS.md](TOOLS.md)). |
| Updating the app and the skills of a workspace, by hand | Built, 0.14.0 ([UPDATE.md](UPDATE.md)) |

Out, on purpose, until there is a reason: arranging cards in the browser, more than one workspace in one window, opening it from another device, plugins.

## 3. Layout

```
bregma/
  cli.py              open, serve, sign-out, setup and the commands of the parts
  workspace.py        the folder: name, known folders, settings
  store.py            safe reading and writing of .bregma/ files
  tasks/              the only place that reads and writes task files
  briefs/             which files belong to a task, the question to the model, the checks
  week/               the outcomes of a week
  now/                what is open on the page, the list of changes, the line for an agent
  engine.py           the one call of Claude Code
  background.py       a run of its own: lock, progress, starting it from the page
  sync/               keeping two copies in step through git
  tools/              tools of the workspace: reading, allowing and running them
  setup/              making a folder a workspace, and its templates
  update/             asking PyPI for a newer version, and installing it
  versions.py         comparing version numbers
  status/             watching jobs, sign-ins and models, and what the page says about them
  jobs/mail/          mail to tasks, by hand or on a schedule
  jobs/mail/fetch/    fetching mails from a mailbox or a folder
  wiki/               sources, pages, checks, the feed
  theme.py            colours from one base hue
  build.py            builds the UI when it is missing or older than its source
  server/
    app.py            pages, static files, request checks, headers
    api.py            bootstrap, theme, the overview
    routes.py         which address of the API has which handler
    briefs_api.py     the briefs, and starting a run
    week_api.py       the outcomes of the week
    now_api.py        what the open page says about itself
    tasks_api.py      tasks, views, order, undo
    status_api.py     what the reports say
    update_api.py     the check for a newer version, and whether the workspace is behind
    sync_api.py       the state of the sync, starting it, answers
    wiki_api.py       feed, pages, undo, and starting a run
    signin.py         cookie, sign-in links, form token
    running.py        whether the code on disk is newer than the server
    launch.py         start, find a running server, ports
  web/                the built UI, not in git
ui/
  index.html
  public/             fonts, signed-out.html, signed-out.css
  src/
    api/              client and types: the only place that calls the server
    app/              frame, navigation, routes
    components/       buttons, card, stat, bars, empty state, fields
    cards/            one file per Home card, plus index.ts
    pages/            Home, Tasks, Settings, NotFound
    status/           the Status page
    tasks/            the Tasks page: views, filters, list, board, dragging, details
    wiki/             the Wiki page: feed, pages, a source beside them
    styles/           tokens, base, shell, components
tests/                server and job tests (pytest)
tools/                release and deploy scripts
```

UI tests sit next to what they test (`*.test.tsx`, Vitest).

## 4. Where things are stored

| What | Where | Why there |
|---|---|---|
| Name, folder and field names, theme | `<workspace>/.bregma/workspace.json` | Belongs to the workspace, travels with it |
| Sign-in secret, running server | `~/.bregma/<id>/`, mode 700, files 600 | Belongs to this computer, must never be synced |
| Changes made by a command, for undo, 7 days | `~/.bregma/<id>/undo/` | Private copies of the files before and after |
| What is open, and the list of changes, 7 days | `~/.bregma/<id>/` ([NOW.md](NOW.md), section 5) | About this person at this screen |
| Last workspace opened | `~/.bregma/last.json` | Same |

- `<id>` is the first 16 hex characters of the SHA-256 of the resolved workspace path. `BREGMA_STATE_DIR` replaces `~/.bregma` (used by tests).
- **Opening a folder writes nothing in it.** `.bregma/` appears with the first saved change.
- Unknown keys are kept when the app saves.
- A damaged file is never overwritten. Saving answers `409 damaged` with the file's name, and the app keeps working with defaults.

`workspace.json`, everything optional:

```json
{
  "schema": 1,
  "name": "Garden",
  "person": "Robin",
  "language": "en",
  "folders": {"tasks": "tasks", "notes": "notes"},
  "tasks": {"fields": {"status": "state", "due": "date"}},
  "theme": {"base": "slate", "mode": "system", "density": "comfortable", "zoom": 100}
}
```

`name` defaults to the folder's name. `person` and `language` are used by [setup](SETUP.md), which also keeps the folders left out in `setup.without`. Known folder keys: `inbox`, `tasks`, `projects`, `people`, `notes`, `reference`, `tools`, `sources`, `wiki`. Each defaults to a folder of the same name. A mapped path is relative and must stay inside the workspace after links are resolved, otherwise it counts as missing.

## 5. Home cards and the Tasks overview

A card is one React component in `ui/src/cards/`, listed in `cards/index.ts` in the order it shows. What it needs from the server is one read-only address. **Adding a card** is those two things and nothing else. Arranging cards in the browser comes when there are enough of them to arrange.

**Task files.** Every `*.md` directly in the tasks folder that starts with a `---` block is a task. Other files (a README) and subfolders (an archive) are not read. The fields come from the block between `---` lines at the top, one `key: value` per line. It is read line by line, not as full YAML, because titles with a colon are common in hand-written files. Quotes around a value are removed, nested values are ignored.

| Field | Default name | Meaning |
|---|---|---|
| `status` | `status` | `done`, `dropped`, `cancelled` and `archived` are closed, everything else is open. `waiting` is counted as waiting. Case does not matter |
| `due` | `due` | `YYYY-MM-DD`, a time after it is ignored |

The names in the files can differ: `tasks.fields` in the settings maps them.

**What the card shows**, all about open tasks:
- Four numbers: Open, Overdue, Due in 7 days (today included), Waiting.
- One bar chart, "When open tasks are due": Overdue, Today, Next 7 days, Later, No date. Each open task is in exactly one bar. A waiting task is counted by its date like any other.
- "Next 7 days" in the chart starts tomorrow. Due in 7 days is Today plus Next 7 days: everything due in 7 days or less, the same as what lifts a task.
- A date that cannot be read counts as No date, and the card says how many there are.
- A file that cannot be read is skipped, and the card says how many.

The card refreshes when the window gets the focus and every 30 seconds while it is visible, because an agent or an editor may change the files.

## 6. API

All under `/api/v1`, JSON in UTF-8. Every call needs the sign-in cookie. Every `PUT` also needs the header `X-Bregma-Token` (from `bootstrap`) and `Content-Type: application/json`.

**`GET /api/v1/bootstrap`**

```json
{
  "app": {"version": "0.2.0", "updated": false},
  "token": "...",
  "workspace": {
    "name": "Garden",
    "path": "/path/to/garden",
    "folders": [{"key": "tasks", "path": "tasks", "exists": true}]
  },
  "theme": {"base": "slate", "hue": null, "mode": "system", "density": "comfortable", "zoom": 100},
  "options": {
    "bases": [{"name": "slate", "light": "#4b6682", "dark": "#a0bad6"}],
    "modes": ["system", "light", "dark"],
    "densities": ["compact", "comfortable", "spacious"],
    "zooms": [90, 100, 110, 125]
  },
  "problems": ["..."]
}
```

`updated` is true when the app's Python files on disk are no longer the ones this server started with. The UI is read from disk on every load, the server's code only at start, so after an update new pages would meet an old server. Every page then says "Bregma was updated, please restart it" and how. An answer without `updated` comes from a server that is older than this field, and counts as true.

`folders` lists all nine known keys in the order of section 4. `problems` holds plain sentences about settings that were ignored, for example a damaged file.

**`GET /api/v1/tasks/summary`**

```json
{
  "folder": {"path": "tasks", "exists": true},
  "today": "2026-12-25",
  "open": 12, "overdue": 3, "due_soon": 4, "waiting": 2,
  "due": {"overdue": 3, "today": 1, "week": 3, "later": 4, "none": 1},
  "bad_dates": 0, "unreadable": 0
}
```

`overdue` and `due_soon` count last days only. The numbers in `due` say when the open tasks come up, by the earlier of their two dates ([TASKS.md](TASKS.md), section 3), and add up to `open`. Without a tasks folder `exists` is false and every number is 0. `today` is the server's local day.

**`PUT /api/v1/theme`** takes `{"base", "hue", "mode", "density", "zoom"}`, all five. `base` is the name of one of the options or `"custom"`; `hue` is a whole number from 0 to 359 with `"custom"`, otherwise `null`. Answers the saved `theme` in the shape of `bootstrap`.

**Errors** have one shape: `{"error": {"code": "invalid", "message": "A sentence for the person."}}`

| Status | Code | When |
|---|---|---|
| 400 | `bad_request` | Not JSON, or not an object |
| 401 | `signed_out` | No valid cookie |
| 403 | `refused` | Wrong token, or a request from another site |
| 404 | `not_found` | Unknown address |
| 405 | `not_allowed` | Wrong method |
| 409 | `damaged` | See section 4 |
| 413 | `too_large` | Body over 1 MB |
| 415 | `not_json` | Wrong content type |
| 421 | `wrong_host` | Host is not on the allow-list |
| 422 | `invalid` | A value breaks a rule. The message names it |
| 502 | `no_answer` | PyPI gave no usable answer to a check for updates |
| 500 | `failed` | Anything else. No details in the answer |

Other addresses: `/`, `/tasks`, `/wiki` with what is below it, and `/settings` give `index.html` when signed in, otherwise `signed-out.html` with 401. `/login?token=...`, `/hello`, `/theme.css`, `/signed-out.css`, `/favicon.svg`, `/assets/...` and `/fonts/...` need no sign-in. An unknown address gives `index.html` with 404 when signed in; the UI shows "Page not found".

`/theme.css` holds the colour variables, the zoom and nothing personal. Density is set by the UI as `data-density` on `<html>`.

## 7. Security

The server can read private files, so any web page or program that reaches it is a threat.

1. **This computer only.** It binds `127.0.0.1`. There is no option to change that.
2. **Host allow-list.** Only `127.0.0.1:<port>` and `localhost:<port>`. Stops DNS rebinding.
3. **Signing in.** `bregma open` makes a link that works once, for two minutes, for that one running server. It is swapped for a cookie: signed, `HttpOnly`, `SameSite=Strict`, named per workspace, good for 30 days. `bregma sign-out` ends every session at once.
4. **Proof before a link.** Before making a link for a server that already runs, the CLI challenges it (`/hello`). A program squatting on the port gets no link.
5. **Other sites.** Requests that the browser marks as coming from another site or port are refused, and a `PUT` with a foreign `Origin` is refused. No CORS headers, ever.
6. **Token on every write,** compared in constant time.
7. **Strict headers on every answer.** CSP with only `'self'` (no inline script or style, no `data:`), `frame-ancestors 'none'`, `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin`, `Cross-Origin-Resource-Policy: same-origin`, `Cross-Origin-Opener-Policy: same-origin`, `Cache-Control: no-store`. The page of a tool is the one that may be framed, by the app alone, and it has a stricter policy: a sandbox without an origin that loads and reaches nothing ([TOOLS.md](TOOLS.md), section 5). Static files may use `no-cache` instead.
8. **Writes stay in `.bregma/`, the tasks folder and its archive folder.** The wiki writes `inbox`, `sources`, `wiki` and `where-to-look.md`, where a workspace has a wiki. The mail job also writes its decisions folder, and `bregma mail fetch` the folder `mail.source`. `bregma setup`, a command in the terminal, adds missing folders and files to the workspace after a yes, brings newer versions of files nobody changed since it wrote them, and never touches another file apart from the settings; the server cannot start it. On Home the mark of one outcome is changed in the file of this week in the notes, and nothing else there ([WEEK.md](WEEK.md), section 4). A tool writes its own `data/` folder. Paths are never taken from a request; the name of a task is checked against the folder's own listing. With sync on, git also brings in what the other copy changed anywhere in the workspace, and never over a file with uncommitted changes. A `.bregma` that is a symbolic link, or leads outside the workspace, is refused.
9. **Safe writes.** Into a temporary file, flushed, then swapped in, under a lock. A crash leaves the old file or the new one.
10. **Text stays text.** React escapes what it shows. `dangerouslySetInnerHTML`, `innerHTML` and `eval` are not used. A note is rendered from Markdown without raw HTML and without loading pictures; its links open in a new tab, `http` and `https` only.
11. **Nothing leaves.** No analytics, no remote fonts, no update check by itself. No access log. Only when the person runs `bregma update` or presses **Check for updates** in Settings, the app asks PyPI at one fixed address for the newest version. The request says nothing about the person or the workspace; PyPI sees the internet address of this computer, as any site does. The answer is limited in time and size and only shown as text. The page never installs anything: that is `bregma update` in the terminal, after a yes, through uv. With sync on (off by default) the app runs the git program, which talks to the workspace's own remote and to nothing else. Setup can start a repository, which stays on this computer. `bregma mail fetch` reads the mailboxes named in the settings and changes nothing in them. `bregma status check`, on a machine where someone sets it up, asks the Claude API for its list of models and sends nothing of the workspace. It also runs the alert command, if the person named one. `bregma summary --send`, only where a chat is set up, sends the titles, dates, projects and names of pressing tasks to that one Discord channel or Slack webhook; the server never does. A run of the wiki, started by the person, gives the source at hand and the pages to Claude Code, which sends them to Claude. The line of `bregma now --hook` goes to the model with a message, only where the person has put the hook ([NOW.md](NOW.md), section 4). A run of the briefs, started by the person, gives it a task and the files that belong to it, picked by code ([BRIEFS.md](BRIEFS.md), section 4), and nothing else.
12. **Packages are pinned.** Lock files are committed, `npm ci --ignore-scripts` installs exactly those, and a runtime package is added only with the owner's yes. Now: React and React Router in the UI, Starlette and Uvicorn in the server, `anthropic` only where the mail job runs.
13. **The server runs no command from the settings.** Tools are the one exception for programs of the workspace: the server starts them only through `bregma tool run`, only after the person's yes for exactly these files, and what was typed goes in as data ([TOOLS.md](TOOLS.md), section 4). The commands of the status check run only from `bregma status check`, as lists without a shell, with a time limit. No address of the API can start or change them. The same goes for the command that gives a mailbox's password, which runs only from `bregma mail fetch` and `bregma mail run --fetch`, and the one that gives the token of a chat, which runs only from `bregma summary --send`. A person can start a run of the wiki from the page: that is one fixed command, and nothing from the request or the settings is part of it. Claude Code gets no commands, no web and no connectors in it, and only a copy of the pages. A run of the briefs is the same with one more word, the name of a task from the folder's own listing, and Claude Code gets no tools at all in it.

A program already running as you can read the same files without Bregma. This does not protect against that.

## 8. Commands

| Command | Does |
|---|---|
| `bregma open [folder]` | Starts the server if needed and opens the browser signed in. Without a folder: the last one. Runs until Ctrl-C |
| `bregma serve [folder]` | Starts the server only and prints a sign-in address |
| `bregma sign-out [folder]` | Signs every browser out |
| `bregma tool list`, `new`, `try`, `allow`, `run`, `show` | Tools of the workspace ([TOOLS.md](TOOLS.md)) |
| `bregma setup FOLDER` | Makes a new or existing folder a workspace ([SETUP.md](SETUP.md)). With `--update` it only brings newer skills and templates |
| `bregma update [folder] [--check]` | Brings the app up to date, then the skills of the workspace ([UPDATE.md](UPDATE.md)) |
| `bregma task ...` | Reads and changes tasks, for agents and scripts ([TASKS.md](TASKS.md), section 14) |
| `bregma now`, `bregma changes` | What is open on the page, and what was changed, for agents ([NOW.md](NOW.md)) |
| `bregma sync [folder]` | Sends and takes in changes once ([TASKS.md](TASKS.md), section 9) |
| `bregma streak [folder] [--look]` | How the days went; `--look` is for a job ([SUMMARY.md](SUMMARY.md)) |
| `bregma summary [folder] [--week] [--send]` | The day or last week as a card, shown or sent to a chat ([SUMMARY.md](SUMMARY.md)) |
| `bregma card [folder]` | A card from another program in the look of the workspace ([SUMMARY.md](SUMMARY.md)) |
| `bregma mail fetch`, `run`, `replay`, `explain` | Mail to tasks ([MAIL.md](MAIL.md), [FETCH.md](FETCH.md)) |
| `bregma wiki run`, `add`, `feed`, `undo` | Sources to pages ([WIKI.md](WIKI.md)) |
| `bregma status check FOLDER --machine NAME` | Looks at the jobs of this machine once ([STATUS.md](STATUS.md)) |

`open` and `serve` take `--port` (default 8800, then the next free one). `open` takes `--no-browser` and then only prints the address, which is how an agent opens it in a browser beside the chat. If a server for the folder already runs, both give a new sign-in address for it and exit.

**The UI build.** In a source checkout, `open` and `serve` build the UI first when `bregma/web/` is missing or older than `ui/`, and say so in one line. That needs Node. A packaged install brings the built UI and needs none; a package without it cannot be built (`hatch_build.py`). There is no Vite development server, so the security rules are the same while developing: `npm run watch` in `ui/` rebuilds on every change, reload the page to see it.

## 9. The look

OKLCH colours from one base hue checked for contrast, Geist, square corners, light and dark, three densities, a 3 px accent line on top. How it stays that way when something is added, with the rules for icons and weight: [UI.md](UI.md).

- **Frame.** From 720 px a sidebar with an icon for each place: logo and workspace name on top, **Home**, **Tasks**, **Wiki** where the workspace has one, and **Collapse** and **Settings** at the foot. Collapsed, only the icons stay, and the name shows beside an icon on hover and focus. The browser keeps this (`localStorage`, `bregma-menu`), because it belongs to the screen and not to the workspace. Below 720 px a top bar with the name and a bottom bar with the same places, the icon above the name.
- **Logo.** Three plates of a skull seen from above and bregma, the point where they meet. `/favicon.svg` is drawn in both accents of the workspace, the deep and the bright one, whatever its mode: the browser decides how dark a tab is. In the sidebar it has one colour. `docs/logo.svg` is the large drawing, for places outside the app.
- **Home.** A heading, then the cards in a grid that fills the width (columns at least 320 px, one column on a phone).
- **Tasks overview.** Title "Tasks" linking to the Tasks page, four numbers, the bar chart. Horizontal bars in the order of time with the name on the left and the count at the end. Overdue is in the critical colour, the others in the accent colour. All zero is shown as "No open tasks". Without a tasks folder: "No tasks folder found in this workspace."
- **States.** While loading, the card keeps its size. When a refresh fails, the last numbers stay and a line says so, with **Try again**. When the sign-in has ended, the page says how to sign in again.
- **Tasks.** See [TASKS.md](TASKS.md), section 5.
- **Wiki.** See [WIKI.md](WIKI.md), section 9.
- **Settings.** Two tabs, Look and Status. The look: base colour with swatches, or a hue of your own, light or dark, density, zoom. A change saves and shows at once. Below: workspace name, path, version, and **Check for updates**.
- **Reach.** Everything works by keyboard. Focus is visible and goes back to where it was when a dialog or menu closes. Controls have names. Text contrast is at least 4.5:1. Motion respects `prefers-reduced-motion`.

## 10. Done when

1. `make check` is green.
2. Every rule in section 7 has a test. Rules 10 and 11 have a check that scans the source.
3. Opening a folder leaves it unchanged. Saving a theme creates only `.bregma/workspace.json`.
4. Home, Tasks and Settings were looked at in light and dark, at 1280 and 375 px.

## 11. Tools

Built as [TOOLS.md](TOOLS.md) describes: a folder with a description and a script, or a skill, that hands over a card. It can have a page of its own, sealed off in a frame (section 5 there).

## 12. Next chunks

1. Wiki: recordings turned into text on this computer ([WIKI.md](WIKI.md), section 12).
2. More ways in: notes and pasted text become untriaged tasks, as mail does.

Each is used for about a week before the next one starts.
