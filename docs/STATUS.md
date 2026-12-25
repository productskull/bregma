# Status: spec

Version 2, 25.12.2026. Built in 0.6.0. Follows [SPEC.md](SPEC.md).

## 1. What it is for

Jobs that run on another machine are easy to forget. This answers three questions without opening a terminal: does everything still run, does any of it use an old Claude model, and does a sign-in run out soon?

## 2. How it travels

`bregma status check FOLDER --machine NAME` runs on the machine with the jobs, every 15 minutes, started by a schedule that exists already. It writes one file, `.bregma/status-NAME.json`, which arrives with the same git sync as everything else. No port is opened, and the app never connects to that machine.

- **Check often, write rarely.** The file is written only when something changed (a state, a sign-in, a model, a version), and at the times in `report`, by default 08:15 and 20:15. Otherwise every check would become a commit.
- So the page always says how old the report is. A report older than 26 hours is itself a problem.
- Only that machine writes its file. What the check has to remember between runs is kept on that machine, not in the workspace.
- No secrets, no mail text, no output of commands apart from one line. Texts are cut to 200 characters.

## 3. Settings

In `workspace.json`, for each machine. Nothing in a watched job has to change.

```json
"status": {"machines": {"server": {
  "report": ["08:15", "20:15"],
  "alert": ["python3", "scripts/post.py"],
  "jobs": [
    {"id": "water", "name": "Watering", "when": "0 7 * * *", "log": "logs/water.log", "done": "Watering complete"},
    {"id": "copy", "name": "Copy", "when": "*/15 6-23 * * *", "file": "logs/copy.lock"},
    {"id": "door", "name": "Door watch", "command": ["scripts/door.sh"], "fix": "ssh server restart-door"}
  ],
  "sign_ins": [{"name": "Claude", "command": ["claude", "auth", "status"], "ok": "loggedIn", "until": "loginExpiresAt"}],
  "models": [{"name": "Watering", "job": "water", "in": "scripts/water.py", "find": "MODEL = \"(claude-[^\"]+)"}]
}}}
```

**A job** is judged in one of three ways:

| With | Fine when |
|---|---|
| `when`, `log`, `done` | A line that matches `done` was logged since the last time it was due |
| `when`, `file` | The file was changed since the last time it was due |
| `command` | It answers 0. Its first line is shown |

- `when` is a cron line of five fields, in the machine's time. It works for weekly and monthly jobs too.
- `grace` is how many minutes a job may take, 30 unless named. Until then the time before counts.
- `failed` is a pattern for a line that means failure, `| ERROR |` or `| CRITICAL |` unless named. A failure after the last finishing line counts at once.
- **The age of a log is never used for a log job.** Tests and other programs write into the same logs. `done` has to be a line that only a real run writes.
- A command, also that of a sign-in, must fail in two checks in a row before it counts, so a nightly restart raises no alarm.
- `fix` is a command the page offers to copy. The app never runs it.

**Commands** are lists, never a shell line. They run in the workspace, for at most 30 seconds, and only from `bregma status check` in a terminal or a schedule. The web server never runs them and cannot change them.

**A sign-in** is a command that answers JSON. `ok` and `until` name its fields. Nothing else of the answer is kept. It can have a `fix` too.

**States:** Fine, Late (did not finish in time), Failed, Unknown (the settings are wrong or a file cannot be read). Unknown is never shown as fine.

## 4. Models

- `models` says where a model's name is written: the file and a pattern for it. The page then shows what is really in use.
- Once a day the check asks the Claude API for its list of models, if `ANTHROPIC_API_KEY` is set. The API says for each model which line it belongs to (such as Haiku or Sonnet), when it was released, and whether and when it retires. Nothing of this is guessed from the name.
- A model is behind when an active one of the same line was released later.
- A model in use that is retired, or retires within 30 days, is a problem and not a hint. So is one the API does not know.
- If the list cannot be fetched, the last one stays, with its date.
- **Switching is done by a person, outside the page.** The page only says what is newer. Roles instead of names, comparing two models and a button to switch wait until more jobs keep their model in the settings.

## 5. The page

In Settings, as the second tab: **Look**, **Status**. The menu stays as it is.

- One line on top: "All fine" or "2 things to look at", and how old the report is.
- The problems, each with what is wrong, since when, and **Copy the command** when there is one.
- **Jobs:** name, last run, model, state. Those with a problem first, then five more, the rest folded.
- **Newer models:** only when there are any.
- **Sign-ins and versions:** the day a sign-in ends, the app's version here and there.
- Opening the page syncs first when sync is on, as the Tasks page does.
- Without machines in the settings and without a report, the page says so in one line.

**On Home** a card comes first when something needs the person, with at most three lines: a late, failed or unknown job, a sign-in that has ended or ends within 14 days, a model that is retired or soon will be, a report that is too old. A newer model alone does not bring up the card.

## 6. Alerts

A page cannot reach anyone while it is closed. With `alert` set, that command gets the text on its standard input when the problems change, when all is fine again, and once a day while a problem stays. Without it nothing is sent. If the command fails, it is tried again at the next check.

## 7. API

`GET /api/v1/status` answers what the files say plus what the server worked out (problems, newer models, age). There is nothing to write. A file that cannot be read shows as a problem and never as fine.

## 8. Done when

1. A job that has not run, a job that failed, a signed-out session, an old model and a missing report each show as such, with tests.
2. A watched job needs no change in its own code.
3. It was tried on a copy of a real machine's logs, with one job stopped on purpose.
