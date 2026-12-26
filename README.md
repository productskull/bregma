# Bregma

A web home on your own computer for a folder of plain files. See what matters, act on it, start your own small tools.

Early, used by one person. It has **Home** with an overview of your tasks, a **Tasks** page (views you can change and save, filters, list and board, your own order), a **Wiki** that Claude Code keeps up to date from the documents and notes you put in, with a feed of every change, and **Settings** for the look. A command fetches your mail and turns what asks for something into tasks, by hand or on a schedule. What each version brought is in [CHANGELOG.md](CHANGELOG.md), what comes next in [docs/SPEC.md](docs/SPEC.md), section 12.

## Start it

You need [uv](https://docs.astral.sh/uv/) and [Node](https://nodejs.org/) 22 or newer.

```bash
uv run bregma open /path/to/your/folder
```

Starting from nothing? This asks a few questions, shows what it will create, and makes the folders, templates and rules for agents, in English or German:

```bash
uv run bregma setup /path/to/new/folder
```

The first start builds the interface, which takes a moment. Then your browser opens, signed in. Bregma runs until you press Ctrl-C in the terminal. Next time `uv run bregma open` is enough: it remembers the folder.

Opening a folder changes nothing in it. Settings and views are kept in a `.bregma` folder there. Changing a task changes its file, and only the line it is about.

Your files use other names for things? Say so in `.bregma/workspace.json`, see [docs/SPEC.md](docs/SPEC.md), section 4.

## Documents

| Read | For |
|---|---|
| [docs/SPEC.md](docs/SPEC.md) | What it is, storage, API, security, what comes next |
| [docs/TASKS.md](docs/TASKS.md) | Tasks: fields, page, views, writing files |
| [docs/WIKI.md](docs/WIKI.md) | Sources, pages, checks, the feed |
| [docs/MAIL.md](docs/MAIL.md) | Mail to tasks |
| [docs/FETCH.md](docs/FETCH.md) | Fetching mail from a mailbox or a folder, and ways to run it |
| [docs/SETUP.md](docs/SETUP.md) | Setting up a new workspace, its folders and templates |
| [docs/STATUS.md](docs/STATUS.md) | Watching jobs, sign-ins and models on another machine |
| [docs/RELEASING.md](docs/RELEASING.md) | Versions, deployment, replacing an older system |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How something gets into Bregma: app or workspace, worktrees, merging |
| [AGENTS.md](AGENTS.md) | Rules for anyone who changes the code |

## Safety

It runs only on this computer, every browser has to be signed in, and the web home sends nothing anywhere. The mail job reads the mailboxes you name, sends the text of mails to the Claude API, and does so only where someone sets it up. A run of the wiki sends the new source and the pages to Claude through Claude Code, and only when you start it. The rules are in [docs/SPEC.md](docs/SPEC.md), section 7.

## Develop

```bash
make check
```

## Licence

Apache-2.0. See `LICENSE` and `NOTICE`.
