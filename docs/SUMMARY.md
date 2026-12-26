# Streak, summary and chat: spec

Version 1, 26.12.2026. Follows [SPEC.md](SPEC.md) and [TASKS.md](TASKS.md).

## 1. In short

Three layers that do not know each other: **counting** gives the numbers, the **message** puts the day into a neutral form, and a **chat** turns that form into what Discord or Slack can show. A new chat is one new file. Everything is off until it is set.

## 2. The streak

```json
{"streak": {"on": true, "by": "app"}}
```

| A day | When |
|---|---|
| Counts | Something was done, and there are not more open tasks than at its start |
| Breaks the streak | There are more open tasks than at its start, also when something was done |
| Is quiet | Neither. It is skipped, so a holiday breaks nothing |

- **Triaging is not growth.** Untriaged tasks are not among the open ones. One that is triaged is left out of that day's growth.
- **What was done** is always counted from the files: status `done` and the day in `completed`. A task that is opened again no longer counts, and counts on the day it is finished again. A dropped task shrinks the number of open ones and is no achievement.
- **How many were open** is kept in `.bregma/days.json`, one small entry for each day of the last 400, and the names of the last look. A look compares the files with the last one, so it does not matter who changed them. Damaged, it is left as it is and named.
- What changed between the last look of a day and the first of the next one belongs to the day before.
- `bregma streak --look --neutral` after bringing in tasks from elsewhere: the new ones are not growth.

**Who writes.** `by: "app"`: the page and the commands look before and after each change of a task. `by: "job"`: only `bregma streak --look`, run by a schedule on one machine. With two copies of a workspace it must be `job`, so that they never write different days. Home and the commands then only read.

Home shows it in the Tasks card, `GET /tasks/summary` carries it as `streak`: `{"on": false}`, or `{"on", "problem", "today", "streak", "week": [{"day", "how", "closed"}], "closed_this_week"}` with `how` one of `good`, `grew`, `quiet`, `ahead`.

## 3. The summary

`bregma summary [folder]` prints it, `--send` sends it, `--payload discord` or `slack` prints exactly what that chat would get.

It holds the numbers, the streak and its week if it is on, and up to four lists: **Now** (critical, due today or overdue, the first five, numbered), the rest of those, due in 7 days, and prioritized without a date. Untriaged tasks are only a number.

## 4. The chat

```json
{"summary": {"to": "slack", "token_env": "BREGMA_CHAT"}}
{"summary": {"to": "discord", "channel": "123456789012345678", "token_command": ["op", "read", "op://..."], "buttons": true}}
```

| | Discord | Slack |
|---|---|---|
| Token | Of a bot that may write in the channel | The address of an incoming webhook |
| `channel` | Its number, in quotes | Not needed, the webhook belongs to one |
| `buttons` | Done, Start and Tomorrow for the numbered tasks | None. They would need an own Slack app |

- **The token never stands in the settings.** `token_env` names a variable, `token_command` a password manager.
- **Buttons need a bot that listens.** A button's id is `task:<done, start or tomorrow>:<file name without .md>`. The bot does the work with `bregma task` and shows the message again with `--payload discord`. Bregma brings no bot.
- **When.** Bregma has no clock of its own: a schedule runs `bregma summary --send`, or a person does.
- **What leaves this computer:** titles, dates, projects and names waited on of the tasks in the message, to that one place. Notes never do. Ask the company before a work chat is used.
- Titles can come from mails, so they are shown as plain text: no formatting, links or mentions.

## 5. In the code

```
bregma/streak/    settings, record (the days), count, hook (a look around a change), cli
bregma/summary/   message (neutral), discord, slack, settings, send (the only part with network), cli
bregma/secret.py  passwords and tokens, for this and for mail
```
