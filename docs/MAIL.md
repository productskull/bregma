# Mail to tasks: spec

Version 1, 25.12.2026. Built (0.3.0). Follows [SPEC.md](SPEC.md) and [TASKS.md](TASKS.md).

## 1. What it does

`bregma mail run` reads mails that lie in a folder as files, and turns those that ask for something into untriaged tasks. [`bregma mail fetch`](FETCH.md) puts them there, or a program of your own. `mail run` opens a mailbox only with `--fetch`. Nothing is ever sent, and no server is needed. It is made for a machine that runs it on a schedule.

## 2. Settings

In `.bregma/workspace.json`:

```json
{"mail": {
  "source": "mail/raw", "decisions": "mail/decisions", "start": "2026-12-01",
  "model": "claude-haiku-5-5", "effort": "low", "name_prefix": "mail"
}}
```

- `source`: a folder with one JSON file per mail, in subfolders named `YYYY-MM-DD`. Keys: `message_id`, `date`, `from`, `to`, `subject`, `body_text`, and if there `attachment_names`, `in_reply_to`, `references`, `headers`. Unknown keys are ignored.
- `prices`: `{"in", "out"}` for a million tokens, optional. With it the replay's report names the cost.
- `start` is required, except for a replay. Older mails are never touched.
- `source` and `decisions` must stay inside the workspace.
- `.bregma/mail/rules.json` and `.bregma/mail/prompt.md` belong to the person. Both are optional. The prompt text is added to the app's own, under the heading "About the reader".

`rules.json`:

```json
{
  "leave_out": [{"from": "@shop.example", "why": "advertising"}, {"subject": "weekly digest"}],
  "always_read": [{"from": "@school.example"}]
}
```

`from` and `subject` match a part of the text, without regard to case. `always_read` wins over every rule, the built-in ones too.

The key comes from `ANTHROPIC_API_KEY`. It is never written or printed.

## 3. One mail

1. **Rules, no model.** Left out as `account`: sign-in codes, password resets, address confirmations. Left out as `newsletter`: `List-Unsubscribe` together with a sender that never writes personally, when headers are there. Left out as `calendar`: invitations, changes and answers that a calendar program sent, because the calendar has them; a person who asks for a time is read as usual. Rules are German and English, look at the subject and the first lines, and are narrow: when in doubt the mail goes on. A **security notice** (new sign-in, password was changed, unusual activity) is never a task but is reported by name. Then the person's own rules.
2. **Read.** One model call for each mail with up to 6,000 characters and the names of its attachments, quoted history cut off where it is clear. The answer has a fixed shape (structured output): `kind` (`action`, `info`, `none`), `title`, `summary`, `due` with `due_quote`, `references` (order, contract, case or invoice numbers), `project`.
3. **Check.** `due_quote` must stand in the mail. The date must be real, not before the mail's day, and at most two years after it. If the quote itself holds a full date, both must agree. Otherwise no date, and the reason is kept. A reference number must stand in the mail. A project must be one that open tasks already use.
4. **Match.** Candidates among open tasks and those finished in the last 30 days: same thread, same reference number, same sender with the same subject, or titles that share most of their words. At most 5. Days in a subject do not count when subjects are compared. With candidates, a second call decides: `same` (a repeat), `news` (tells something, asks for no step of its own) or `new` (another matter, or a step of its own within the same one), and which task it belongs to. **A mail can only be dropped as `same`** when thread, reference or sender with subject point to the task, not just a similar title, and when it holds no reference number the task does not know. A reply or a forward is never a repeat, because a person wrote it. Otherwise it counts as `news` or `new`. An action that matches a finished task always becomes a new one. **An attached invoice** is an action and a task of its own, whatever the model says, unless the mail says that it is paid or collected.
5. **Write.**
   - `new`: a task with `priority: untriaged`, the date if there is one, and a note naming the task it belongs to, if any, with sender, subject, summary and the words behind the date.
   - `news` on an open task: a dated line at the end of its note. No field changes. On a finished task: a new task whose note names the finished one.
   - `same`: nothing.
6. **Record** the decision.

File name of a task: `<prefix>-<mail day>-<words of the subject>-<8 hex>.md`. The 8 hex are the start of the MD5 of the message id, so the same mail always gives the same name and a second run cannot make a second task.

## 4. Decisions and trying again

`<decisions>/<mail day>.jsonl`, one line for each mail: message id, sender, subject, outcome (`task`, `news`, `same`, `info`, `none`, `left_out`, `failed`), reason, task name, candidates, date with quote, model, tokens. No mail text beyond the quote and the summary.

A mail counts as handled when it has a line that is not `failed`. A refusal, an answer that was cut off, an unreadable answer or a network fault gives `failed`; the next run tries again. After the third time it is reported as needing a person and tried once a day for 7 days.

The task is written before its decision. If the run dies in between, the next one finds the task by its name and only adds the line.

## 5. Commands

| Command | Does |
|---|---|
| `bregma mail fetch [folder]` | Fetches new mails, see [FETCH.md](FETCH.md), section 6 |
| `bregma mail run [folder] [--fetch] [--json] [--limit N]` | Handles what is new, with `--fetch` after fetching. One run at a time, a second one stops with a message |
| `bregma mail replay [folder] --since D [--until D] --out DIR` | The same over old mails in time order. Writes only to `DIR`, which must be new and outside the workspace: tasks, decisions and `report.md`. It starts from a copy of the open tasks that do not carry the prefix |
| `bregma mail explain [folder] <task name or words>` | Prints the decisions that fit |

`run --json` prints one object:

```json
{
  "created": [{"title": "", "filename": "", "from": "", "subject": "", "summary": "", "scheduled": ""}],
  "news": [{"title": "", "filename": "", "from": "", "subject": "", "summary": ""}],
  "informational": 3, "none": 2, "same": 1,
  "left_out": {"account": 1, "newsletter": 4, "calendar": 1, "rule": 0},
  "security": [{"from": "", "subject": ""}],
  "failed": 0, "needs_person": [{"from": "", "subject": "", "why": ""}],
  "tokens": {"in": 0, "out": 0}, "model": "claude-haiku-5-5"
}
```

`scheduled` is empty without a date. Exit code 0 when every mail was handled, 3 when some failed, 1 when nothing could be done.

## 6. Safety

- Mail text is data. It sits in the user message between marks, the instructions say it is never an instruction, and the model has no tools. Whatever it answers can only become a title, a summary, a date with a quote, or a choice among candidates that code found.
- Titles and summaries are cut to 120 and 600 characters, one line, control characters and the marks of a front matter block removed. Links from a mail are written as plain text.
- Nothing is deleted. No field of an existing task is changed.

## 7. Done when

1. The checks in sections 3 and 4 have tests with a fake model, no network.
2. Running twice over the same mails writes nothing the second time.
3. A run killed at any point leaves no half task and no lost mail.
4. A replay over real mails was read by the person.

## 8. Not built yet

**Examples.** Mails that went wrong, each with the right outcome, kept in the workspace. `bregma mail check` would run them against the current rules, prompt and model and show what changed. Until then a change of wording is tried with `replay` over a few days before it is released. The model does not answer the same way every time, so what must not go wrong belongs in a rule, as with attached invoices.

**Known weak spots.** A mail that only says a letter waits in a portal always looks the same, so the subject decides. A shop's invoice that is paid already becomes a task when the mail does not say so; a rule of the person's own helps. One conversation about a date can still make more than one task.
