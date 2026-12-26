# Setup: spec

Version 4, 26.12.2026. Built in 0.5.0, the wiki in 0.9.0, goals and the day in 0.15.0. Follows [SPEC.md](SPEC.md).

## 1. What it is for

`bregma setup FOLDER` turns a new or existing folder into a workspace: folders, a page of rules for agents, templates and settings. The result is plain files and works without Bregma too. Setup is a command for the terminal. The web server never writes any of this.

## 2. How it runs

1. Asks the questions below. Enter takes the value in brackets.
2. Shows everything it will create and what is already there.
3. Writes only after a yes.

| Question | Option | Default |
|---|---|---|
| Name of the workspace | `--name` | The folder's name |
| Your name | `--person` | The name of the account on this computer, otherwise the one git uses |
| Language | `--language` | The first language of this computer there are templates for, otherwise `en` |
| Folders to leave out | `--without` | None |
| Theme colour | `--theme` | `slate` |
| Start a git repository | `--git` | No. Not asked inside an existing repository |

`--update` asks none of the questions: it takes the saved answers, shows only what is newer or missing, and writes after one yes. It is what [updates](UPDATE.md) use, and it refuses a folder that setup did not make.

An option answers its question in advance. `--yes` asks nothing and takes the defaults for the rest.

**From this computer** come only the name, the language and the time zone. They are offered, saved after the yes and sent nowhere. Setup does not look at mails, contacts, calendars or other folders. What the person wants to bring along they hand over themselves, with the skill `get-started`.

## 3. Rules

- **A file the person changed is never touched**, nor one setup did not make. It is listed as already there.
- **A file nobody changed since setup wrote it** gets the newer version of a newer Bregma, after the same preview and yes. `setup.files` in the settings holds a mark of each text setup wrote. If the person changed it and there is a newer one, setup names it, and `bregma setup FOLDER --show FILE` prints it, for example for an agent that carries it over.
- **A file without a mark**, from before 0.12.0 or the person's own, is never updated. If its text is the present one it gets a mark. Otherwise setup names it once, and `setup.files` keeps an empty mark for it. `--show FILE` works for it too.
- **A file the person deleted** comes back with `bregma setup FOLDER`, not with `--update`.
- **An older Bregma puts nothing back.** `setup.version` holds the newest version that set the workspace up, for example on another computer.
- **`me.md`, `goals.md`, `where-to-look.md`, `glossary.md` and `.gitignore`** are only a start and belong to the person. They are never updated.
- **Repeating is safe.** The answers are kept in the settings and offered again. What is missing is added, and a folder that was left out stays out.
- **Settings:** only the answers are written, all other keys stay. Damaged settings stop setup before anything is written.
- **Inside the folder only.** A folder or file that leads outside through a link stops setup before anything is written.
- **Names that are mapped** in the settings (folders, archive, task fields) are used in what is written.
- Git is only started. Nothing is committed and no remote is added. Git does not keep empty folders, so a second computer gets them with its own `bregma setup`.

## 4. What it creates

```
AGENTS.md          what is where, and the rules
CLAUDE.md          points to AGENTS.md
me.md              who the person is, how they like things, their own rules
goals.md           what the quarter is for
.gitignore         sign-ins and leftovers that never go into git
inbox/             what the wiki is made from, unsorted
sources/           the originals, unchanged
wiki/              what is known, written by Bregma
where-to-look.md   places outside the folder
tasks/             one file per task
  archive/         done and dropped
projects/          <name>/README.md for each project
notes/             YYYY-MM-DD-topic.md, and YYYY-Www-week.md for a week
tools/             own small tools
templates/         task, project, meeting, decision, role log
.claude/skills/    bregma, build-tool, get-started, goals, meeting-brief, meeting-notes, plan-day,
                   weekly-reset
.claude/skills/bregma/SKILL.md   tells agents how to use the commands
.bregma/
  workspace.json   the answers
```

**With `wiki` left out** there is no `sources/` and no `where-to-look.md`. Instead there are `people/` (one file per person, with a template) and `reference/glossary.md`. With a wiki its pages hold these, so they are made only when their folder is there already.

`tasks` cannot be left out. Without another folder, its templates and its lines in `AGENTS.md` are left out too: `project.md` belongs to `projects`, `person.md` to `people`, `meeting.md`, `decision.md`, `role-log.md`, `goals.md` and the skills for meetings, the day, the week and goals to `notes`.

Keys in `workspace.json`: `name`, `person`, `language`, `theme.base`, `setup.without` with the folders left out, `setup.files` with the marks, and `setup.version`.

**The skills** are text for an agent, not code:

| Skill | Does |
|---|---|
| `get-started` | Takes whatever the person has, sorts it, drafts `me.md`, asks for the rest, fills the wiki in small batches and shows what was understood. Can be used again for a new role or project |
| `meeting-brief` | From participants, topics or both: a cheat sheet and where things stand, saved in `notes/`. A file in `templates/briefs/` adds questions for a kind of meeting |
| `meeting-notes` | From a transcript or notes: tasks, decisions and what is open, written after a yes. The original goes into the inbox |
| `build-tool` | A tool of the workspace that shows up on Home ([TOOLS.md](TOOLS.md)). Only with the folder `tools` |
| `goals` | At most five goals for the quarter, in `goals.md` ([WEEK.md](WEEK.md)) |
| `weekly-reset` | Three outcomes for the week, which goal each serves, and what will not happen. On request a status for others |
| `plan-day` | What stays today, what moves to another day, and one task to start with |

`me.md` is read by agents first, and the wiki gets it to know who "I" is ([WIKI.md](WIKI.md), section 5).

## 5. Language

It decides the words in the templates and `AGENTS.md`, and `AGENTS.md` tells agents to write in it. There are English (`en`) and German (`de`).

Folder names are English unless they are mapped. Names and values of task fields (`status: open`) are English, because the app reads them. The app's own interface is English.

Changing the language later changes the setting and files that are added from then on, not those already there.

## 6. In the code

```
bregma/setup/
  cli.py               the questions, the preview, the yes
  plan.py              what is missing or older, and writing it
  system.py            the name, language and time zone of this computer
  templates/<language>/  the files, one folder for each language
```

- **A new language** is a new folder with the same files, and its name in `plan.LANGUAGES`. A test compares the folders.
- **A new file** goes into every language folder and into `plan.FILES`.
- In a template `{{name}}`, `{{person}}`, `{{archive}}`, `{{time_zone}}`, `{{folder:KEY}}` and `{{field:KEY}}` are filled in. A line that starts with `[[KEY]]` stays only when that folder is used, with `[[no_wiki]]` only without a wiki, and with `[[person]]` only when a name was given.

There is one set of files. Variants for different kinds of workspaces come when a second real one needs them.

## 7. Done when

1. A new folder, a folder with own files, a second run, both languages, left-out folders and mapped names have tests.
2. The app opens the result without a problem in its settings, and a task made from the template shows on the Tasks page.
