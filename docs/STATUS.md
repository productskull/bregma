# Status: spec

Version 1, 25.12.2026. **Not built yet.** Follows [SPEC.md](SPEC.md).

## 1. What it is for

Jobs that run on another machine are easy to forget. This answers three questions without opening a terminal: does everything still run, does any of it use an old Claude model, and does a sign-in run out soon?

## 2. How it travels

The machine that runs the jobs writes one file into the workspace, `.bregma/status/<machine>.json`. It arrives with the same git sync as everything else. No port is opened, and the app never connects to that machine. The page therefore always says how old the report is.

- One file for each machine, written only by that machine. The app itself adds nothing for the computer it runs on; it knows that directly.
- `bregma status write` makes the file. It is started by a schedule that exists already, and at the end of `bregma mail run`.
- No secrets, no mail text, no names of people. Error texts are cut to 200 characters.

```json
{
  "schema": 1, "machine": "server", "written": "2026-12-25T18:00:00+01:00",
  "app": {"version": "0.3.0", "commit": "abc1234"},
  "jobs": [{
    "id": "mail", "name": "Mail to tasks", "last_run": "2026-12-25T04:00:12+01:00", "ok": true,
    "note": "", "expect_hours": 26, "models": ["claude-haiku-5-5"]
  }],
  "sign_ins": [{"name": "Claude Code", "ok": true, "until": "2027-01-22"}],
  "models": {"checked": "2026-12-22", "available": [{"id": "claude-haiku-5-5", "name": "Claude Haiku 5.5", "released": "2026-10-07"}]}
}
```

## 3. Which jobs

- **Bregma's own** report themselves.
- **Others** are listed in the settings of that machine's workspace under `status.watch`, each with a name, how often it should run, and how to see that it did: the age of a file, or a pattern in the last lines of a log. The models come from the lines the job logs (`model=...`) or are named in the entry. Nothing in the other job has to change.
- **Long-running sessions** can be watched by a command that answers 0 or 1 and one line. It must recognise a sign-in menu as "signed out".

## 4. Models

- **Roles instead of names.** Settings hold `models: {"fast": "...", "writing": "..."}`. A job asks for a role. A job may name its own model when it has a reason, which then shows on the page.
- **Newer version.** Once a week the machine asks the Claude API for its list of models. A model is behind when the list holds a newer one of the same family (Haiku, Sonnet, Opus, Fable) by release date. Families are never mixed, and nothing is hard-coded about versions.
- **Going away.** A model in use that is no longer on the list is a problem, not a hint.
- **Switching is a person's decision.** The page says what is newer. Before a switch the job is run on its saved examples with both models, and the page shows what came out differently, and the cost. Only then **Use it** writes the new name into the settings; it takes effect on the other machine after the next sync. **Not now** hides the hint until a still newer model appears.
- Jobs without examples show "No examples to compare" and can only be switched in the settings file.

## 5. The page

In Settings, as the second tab: **Look**, **Status**. The menu stays as it is.

- One line on top: "All fine, as of 2 hours ago" or "3 things to look at".
- A table for each machine: job, last run, result, model, newest model, state in one word (Fine, Late, Failed, Update).
- Below: app version here and there, sign-ins with the day they end.
- A report older than 26 hours is itself a problem: "Nothing heard from server since Tuesday."

**On Home** a card shows only when something needs the person, with at most three lines: failed or late jobs, a sign-in that has ended or ends within 7 days, a model that went away. A newer model alone does not bring up the card; it only shows on the page.

## 6. API

`GET /api/v1/status` answers what the files say plus what the server worked out (`state`, `newest`, `problems`). `POST /api/v1/status/models` with a job or role and a model id from the list writes the settings. Files that cannot be read show as a problem and are never shown as fine.

## 7. Done when

1. A job that has not run, a job that failed, a signed-out session, an old model and a missing report each show as such, with tests.
2. A watched job needs no change in its own code.
3. The page was checked against a real server by stopping one job on purpose, in a copy.
