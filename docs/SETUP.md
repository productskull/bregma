# Setup: spec

Version 2, 26.12.2026. Built in 0.5.0, the wiki in 0.9.0. Follows [SPEC.md](SPEC.md).

## 1. What it is for

`bregma setup FOLDER` turns a new or existing folder into a workspace: folders, a page of rules for agents, templates and settings. The result is plain files and works without Bregma too. Setup is a command for the terminal. The web server never writes any of this.

## 2. How it runs

1. Asks the questions below. Enter takes the value in brackets.
2. Shows everything it will create and what is already there.
3. Writes only after a yes.

| Question | Option | Default |
|---|---|---|
| Name of the workspace | `--name` | The folder's name |
| Your name | `--person` | Empty |
| Language | `--language` | `en` |
| Folders to leave out | `--without` | None |
| Theme colour | `--theme` | `slate` |
| Start a git repository | `--git` | No. Not asked inside an existing repository |

An option answers its question in advance. `--yes` asks nothing and takes the defaults for the rest.

## 3. Rules

- **A file that exists is never changed**, whatever is in it. Only the settings are. It is listed as already there.
- **Repeating is safe.** The answers are kept in the settings and offered again. Only what is missing is added, and a folder that was left out stays out. New versions of the templates never replace a workspace's own.
- **Settings:** only the answers are written, all other keys stay. Damaged settings stop setup before anything is written.
- **Inside the folder only.** A folder or file that leads outside through a link stops setup before anything is written.
- **Names that are mapped** in the settings (folders, archive, task fields) are used in what is written.
- Git is only started. Nothing is committed and no remote is added. Git does not keep empty folders, so a second computer gets them with its own `bregma setup`.

## 4. What it creates

```
AGENTS.md          what is where, and the rules
CLAUDE.md          points to AGENTS.md
inbox/             what the wiki is made from, unsorted
sources/           the originals, unchanged
wiki/              what is known, written by Bregma
where-to-look.md   places outside the folder
tasks/             one file per task
  archive/         done and dropped
projects/          <name>/README.md for each project
notes/             YYYY-MM-DD-topic.md
tools/             own small tools
templates/         task, project, meeting, decision
.claude/skills/bregma/SKILL.md   tells agents how to use the commands
.bregma/
  workspace.json   the answers
```

**With `wiki` left out** there is no `sources/` and no `where-to-look.md`. Instead there are `people/` (one file per person, with a template) and `reference/glossary.md`. With a wiki its pages hold these, so they are made only when their folder is there already.

`tasks` cannot be left out. Without another folder, its templates and its lines in `AGENTS.md` are left out too: `project.md` belongs to `projects`, `person.md` to `people`, `meeting.md` and `decision.md` to `notes`.

Keys in `workspace.json`: `name`, `person`, `language`, `theme.base`, and `setup.without` with the folders left out.

## 5. Language

It decides the words in the templates and `AGENTS.md`, and `AGENTS.md` tells agents to write in it. There are English (`en`) and German (`de`).

Folder names are English unless they are mapped. Names and values of task fields (`status: open`) are English, because the app reads them. The app's own interface is English.

Changing the language later changes the setting and files that are added from then on, not those already there.

## 6. In the code

```
bregma/setup/
  cli.py               the questions, the preview, the yes
  plan.py              what is missing, and writing it
  templates/<language>/  the files, one folder for each language
```

- **A new language** is a new folder with the same files, and its name in `plan.LANGUAGES`. A test compares the folders.
- **A new file** goes into every language folder and into `plan.FILES`.
- In a template `{{name}}`, `{{person}}`, `{{archive}}`, `{{folder:KEY}}` and `{{field:KEY}}` are filled in. A line that starts with `[[KEY]]` stays only when that folder is used, with `[[no_wiki]]` only without a wiki, and with `[[person]]` only when a name was given.

There is one set of files. Variants for different kinds of workspaces come when a second real one needs them.

## 7. Done when

1. A new folder, a folder with own files, a second run, both languages, left-out folders and mapped names have tests.
2. The app opens the result without a problem in its settings, and a task made from the template shows on the Tasks page.
