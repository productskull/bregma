# Bregma

Bregma shows a folder of plain files as a web page on your own computer. You can see what needs doing, change it there and run small tools of your own, without typing commands or prompting an agent. If you stop using Bregma you still have the files, and any text editor opens them.

![Home of an invented workspace, with the tasks overview](https://raw.githubusercontent.com/productskull/bregma/main/docs/home.png)

- **Tasks:** each one is a small file. You see them as a list or a board, and save the views you keep coming back to.
- **Briefs:** when you come back to a task you have half forgotten, press a button and Claude Code tells you where it stands and what to do first. Tasks that are clear already are left alone.
- **Wiki:** you put in documents and notes, and Claude Code writes pages about your people, projects and products. Every line leads to its source, and a feed shows every change.
- **Skills for your agent:** it can help you get started, set goals, plan the week and the day, prepare and follow up meetings, and build your own tools.
- **Mail to tasks:** a command turns emails that ask you for something into tasks. Run it by hand or on a schedule.

**State:** early. Things still change, and the [changelog](https://github.com/productskull/bregma/blob/main/CHANGELOG.md) says what. I'm not taking contributions from others for now.

## Install

You need macOS or Linux and [uv](https://docs.astral.sh/uv/). Windows does not work. The wiki, the briefs and the skills also need [Claude Code](https://claude.com/claude-code), but tasks work without it.

```bash
uv tool install bregma
```

Make a workspace. This asks a few questions, shows what it will create, and makes the folders, templates and rules for agents, in English or German:

```bash
bregma setup ~/my-workspace
```

```bash
bregma open ~/my-workspace
```

Your browser opens, signed in. Bregma runs until you press Ctrl-C in the terminal. Next time `bregma open` is enough: it remembers the folder.

If you already have a folder, `bregma open` changes nothing in it. Settings and views are kept in a `.bregma` folder there, and changing a task changes its file, only the line it is about. If your files use other names for things, say so in `.bregma/workspace.json`, see the [spec](https://github.com/productskull/bregma/blob/main/docs/SPEC.md), section 4.

With mail to tasks: `uv tool install "bregma[mail]"`.

## Update

```bash
bregma update
```

It installs the newest version and then shows which skills and templates in your workspace have a newer one. Both wait for your yes. Files you changed are never overwritten. Bregma never checks for updates by itself; Settings has a button for it.

Back to an older version: `uv tool install bregma==VERSION`.

## Where your data goes

Bregma runs only on your computer, and every browser has to be signed in. No analytics, no account. Something leaves only when you start it or set it up:

| What | When | Where to |
|---|---|---|
| The question for the newest version | You run `bregma update` or press the button | PyPI |
| A new source and the pages of the wiki | You start a run of the wiki | Claude, through Claude Code |
| A task, the files that belong to it and `me.md` | You prepare a brief | Claude, through Claude Code |
| Which page and task you have open, and the file names of what you changed | You set up the line for your agent | Claude, through Claude Code |
| The text of emails | You set up mail to tasks | The Claude API |
| Titles, dates, projects and names of pressing tasks | You set up a chat for the summary | Your Discord channel or Slack webhook |
| Your files, through git | You switch on sync | Your own git remote |

All rules are in the [spec](https://github.com/productskull/bregma/blob/main/docs/SPEC.md), section 7. Found a hole? See [SECURITY.md](https://github.com/productskull/bregma/blob/main/SECURITY.md).

## Documents

In the folder [docs](https://github.com/productskull/bregma/tree/main/docs):

| Read | For |
|---|---|
| `SPEC.md` | What it is, storage, API, security, what comes next |
| `UI.md` | How it looks: icons, weight, the menu |
| `TASKS.md` | Tasks: fields, page, views, writing files |
| `BRIEFS.md` | Short briefs for tasks: which get one, and what Claude gets to read |
| `WEEK.md` | Goals, the outcomes of the week, and planning the day |
| `WIKI.md` | Sources, pages, checks, the feed |
| `MAIL.md`, `FETCH.md` | Mail to tasks, and fetching it from a mailbox or a folder |
| `SETUP.md` | A new workspace, its folders and templates |
| `UPDATE.md` | Updating the app and the skills |
| `NOW.md` | How an agent knows what you have open and what you changed |
| `TOOLS.md` | Your own small tools |
| `SUMMARY.md` | The day and the week as a card, for the terminal or a chat |
| `STATUS.md` | Watching jobs, sign-ins and models on another machine |
| `RELEASING.md` | Versions, the package, deployment |

How something gets into Bregma is in `CONTRIBUTING.md`, rules for whoever changes the code are in `AGENTS.md`.

## From source

You need uv and [Node](https://nodejs.org/) 22 or newer. The first start builds the interface.

```bash
uv run bregma open ~/my-workspace
```

```bash
make check
```

## Licence

Apache-2.0. See `LICENSE` and `NOTICE`. The licences of the packages and fonts in the interface come with the package.
