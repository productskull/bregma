# Streak, summary and chat: spec

Version 2, 26.12.2026. Follows [SPEC.md](SPEC.md) and [TASKS.md](TASKS.md).

## 1. In short

Three layers that do not know each other: **counting** gives the numbers, a **card** holds what is to be shown in a neutral form, and a **chat** turns any card into what Discord or Slack can show, in the colours of the workspace. A new kind of message is one function that builds a card. A new chat is one new file. Everything is off until it is set.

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
- **How many were open** is kept in `.bregma/days.json`, one small entry for each day of the last 400, with when the open tasks were due at its first look, and the names of the last look. A look compares the files with the last one, so it does not matter who changed them. Damaged, it is left as it is and named.
- What changed between the last look of a day and the first of the next one belongs to the day before.
- `bregma streak --look --neutral` after bringing in tasks from elsewhere: the new ones are not growth.

**Who writes.** `by: "app"`: the page and the commands look before and after each change of a task. `by: "job"`: only `bregma streak --look`, run by a schedule on one machine. With two copies of a workspace it must be `job`, so that they never write different days. Home and the commands then only read.

Home shows it in the Tasks card, `GET /tasks/summary` carries it as `streak`: `{"on": false}`, or `{"on", "problem", "today", "streak", "week": [{"day", "how", "closed"}], "closed_this_week"}` with `how` one of `good`, `grew`, `quiet`, `ahead`.

## 3. Cards

A card is a title, numbers side by side, charts, a small table, lists of rows, a line at the end and a picture that is sent along. A row has a text, short facts, more lines, a number and buttons. It says nothing about colours or a chat.

- **One look.** `bregma/chat/look.py` gives the colours of the theme, and nothing else does. `mode: "system"` means the dark ones, because chats are mostly read dark. A card has the accent as its colour, whatever it says: what is urgent stands in the numbers, as on Home.
- **All text is plain text.** Titles can come from mails, so formatting, links and mentions are made harmless in one place for each chat. The limits of the chat are kept there too, and what does not fit is counted as "and 4 more".
- **Buttons** are an id, words and a kind: `main`, `plain` or `danger`. Bregma brings no bot. A bot that listens for the ids does the work with `bregma task` and shows the card again.

**From another program:** `bregma card [folder] --payload discord` reads a card as JSON from standard input and prints what the chat gets, in the look of the workspace. `--buttons` adds the buttons, `--colours` prints only the colours, for a chart.

```json
{
  "title": "Mail, 26.12.2026",
  "numbers": [["New", "1"], ["Informational", "12"]],
  "bars": [{"title": "Mails by sender", "items": [{"name": "Kim", "value": 7}, {"name": "Shop", "value": 3, "critical": true}]}],
  "block": ["Mo Tu We", "✓  ·  ✓"],
  "sections": [{"title": "New tasks", "more": 0, "rows": [
    {"text": "Pay the invoice", "about": ["due Mon 28.12."], "lines": ["From: Robin"], "number": 1,
     "buttons": [{"id": "mail:drop:1a2b3c4d", "words": "Drop", "kind": "danger"}]}]}],
  "empty": "Nothing new.", "footer": "", "image": "chart.png"
}
```

**A chart is data.** The browser draws `bars` as on Home. A chat and the terminal get them as lines of text.

**A still image:** `bregma card --still card.png` draws the card with the same component and styles as the browser and saves it. Nothing is drawn twice, so a still always looks like the live one. It needs Chrome, Edge, Brave or Chromium on this computer, which is started without a window, with an empty profile and without the network. `bregma tool run ID --send --still` sends it to Discord; a webhook of Slack cannot bring a picture along.

Only `title` is required. Anything else than these names is refused.

## 4. The summary

`bregma summary [folder]` prints the day, `--week` the week that ended last Sunday. `--send` sends it, `--payload discord` or `slack` prints exactly what that chat would get, with `--buttons` and `--image NAME` for a bot that posts it itself. `--data` prints the colours and the last 100 days for a chart: when the open tasks were due at the start of each day, and how many were closed.

**The day:** the numbers of the Home card, the streak and its week if it is on, and up to four lists: **Now** (critical, scheduled for today or earlier, due today or overdue, the first five, numbered), the rest of those, the next 7 days, and prioritized without a date. A day it was planned for is said as that, only a last day can be overdue. **Tomorrow** is there where moving the plan takes the task out of today. Untriaged tasks are only a number. The numbered ones have the buttons `task:<done, start or tomorrow>:<file name without .md>`.

**The week:** how many were closed, compared with the week before and by priority, due dates kept, open and overdue now, the streak, and what is 14 days or more past its date, to be dropped or planned again.

## 5. The chat

```json
{"chat": {"to": "discord", "channel": "123456789012345678", "token_command": ["op", "read", "op://..."], "buttons": true}}
```

`to: "slack"` needs only `token_env` or `token_command`. **Slack is built and tested without a real channel, and waits until it is needed.**

| | Discord | Slack |
|---|---|---|
| Token | Of a bot that may write in the channel | The address of an incoming webhook |
| `channel` | Its number, in quotes | Not needed, the webhook belongs to one |
| `buttons` | For a bot that listens | None. They would need an own Slack app |
| Colour, picture | Both | Neither, a webhook cannot |

- **The token never stands in the settings.** `token_env` names a variable, `token_command` a password manager.
- **When.** Bregma has no clock of its own: a schedule runs `bregma summary --send`, or a person does.
- **What leaves this computer:** titles, dates, projects and names waited on of the tasks in the message, to that one place. Notes never do. Ask the company before a work chat is used.

## 6. In the code

```
bregma/streak/    settings, record (the days), count, hook (a look around a change), cli
bregma/chat/      card (the neutral form), look (the colours), discord, slack, settings, send (the only
                  part with network), cli (bregma card)
bregma/chat/still.py  the still image
bregma/summary/   day, week (each builds a card), cli
bregma/secret.py  passwords and tokens, for this and for mail
```
