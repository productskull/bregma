# Fetching mail: spec

Version 1, 26.12.2026. Built, comes with the next release after 0.7.0. Follows [SPEC.md](SPEC.md) and [MAIL.md](MAIL.md).

## 1. What it is for

[Mail to tasks](MAIL.md) reads mails that lie in a folder as files. `bregma mail fetch` puts them there.

```
mailbox (imap) ─┐
                ├─> one parser ─> <mail.source>/YYYY-MM-DD/*.json ─> bregma mail run ─> tasks
folder of files ┘
```

The folder of JSON files stays the border between the two halves. A program that writes such files itself needs no fetching and works as before.

There are two kinds, `imap` and `folder`. What is not built is in section 10.

## 2. Settings

In `.bregma/workspace.json`, next to the other `mail` settings:

```json
{"mail": {
  "source": "mail/raw", "decisions": "mail/decisions", "start": "2026-12-01",
  "fetch": [
    {"id": "home", "kind": "imap", "host": "imap.example.org", "user": "robin@example.org",
     "password_env": "MAIL_PASSWORD"},
    {"id": "club", "kind": "folder", "path": "~/club-mails"}
  ]
}}
```

Every entry has an `id` (small letters, digits, dashes; unique) and a `kind`. Without `fetch` nothing changes.

**`imap`**

| Key | Default | Meaning |
|---|---|---|
| `host`, `user` | required | |
| `security` | `tls` | `tls`, `starttls` or `none`. **`none` is refused unless the host is `127.0.0.1`, `::1` or `localhost`**, where a bridge program may offer nothing else |
| `port` | 993 for `tls`, 143 otherwise | |
| `folders` | `["INBOX"]` | Which folders of the mailbox. ASCII names only |
| `password_env` | | The name of an environment variable that holds the password |
| `password_command` | | A command as a list that prints it, for a password manager or the system's keychain |

Exactly one of `password_env` and `password_command`. A key called `password` is refused with a sentence that says why: the settings travel with the workspace.

**`folder`**

| Key | Default | Meaning |
|---|---|---|
| `path` | required | A folder with `.eml` files, or `.json` files in the shape of [MAIL.md](MAIL.md), section 2. It may lie outside the workspace, for example where an automation tool or a synced drive puts them. Subfolders are read too, links are not followed. It must be apart from `mail.source` |

The originals are never changed, moved or deleted.

## 3. The file it writes

`<mail.source>/<day>/<first 16 hex of the SHA-256 of the message id>.json`, with the keys of [MAIL.md](MAIL.md), section 2, and `has_attachments`, `fetched_by` (the `id`) and, where it applies, `partial: true`.

- `<day>` is the mail's own date in this machine's time zone. A mail without a readable date gets the day the mailbox received it, or the file's day.
- `headers` holds only `List-Unsubscribe`, `List-Id`, `Auto-Submitted` and `Precedence`, 500 characters each.
- A mail without a message id gets `no-id-` and 24 hex of the SHA-256 of its content, so it keeps the same name every time.
- Written with the safe write of `store.py`, mode 600.

**When fetching creates the folder `mail.source`, it puts a `.gitignore` with `*` in it.** Mails do not belong in a repository by accident. A folder that is there already is left as it is.

## 4. One parser

Both kinds hand over the bytes of a mail; one function turns them into the file. Later kinds use it too.

- **Text:** the first `text/plain` part with content, otherwise the first `text/html` part as plain text. Attachments are never taken for the text.
- **HTML to text** drops `script`, `style` and `head`, and **keeps line breaks** at paragraphs, table rows, lists and `<br>`. The mail job finds quoted history by looking at whole lines, so without them it is never cut off.
- **A character set that is unknown or wrong never stops the run.** It is read as UTF-8 with replacement characters. The same goes for headers.
- **Attachments:** only their names. Contents are never stored. An attached mail counts as an attachment, named by its subject. A document sent as "inline" counts too, a picture does not.
- A date without a time zone, or with `-0000`, is UTC.
- The text is cut at 200,000 characters.

## 5. What is new

**`imap`** remembers for each folder the highest UID it is done with, and the mailbox's UIDVALIDITY.

1. Open the folder read-only (`EXAMINE`) and ask only with `BODY.PEEK`. Nothing is marked as read, moved or deleted.
2. Without a memory: every mail received since `mail.start`. With one: every UID above it. A server answers `n:*` with its last mail even when nothing is new, so UIDs at or below the mark are dropped.
3. A changed UIDVALIDITY makes the old numbers worthless: start from three days before the last success.
4. First the message id, date and size. A mail that is stored, or has a decision that is not `failed`, is not loaded again.
5. Load, parse, write. The mark is saved after every 50 mails and at the end, and only over mails that are done.

**So a missed night loses nothing:** the next run goes on where the last good one stopped, however long ago that was.

- **Large mails:** above 10 MB only the first 1 MB is loaded and the file says `partial`. The text is nearly always in it. Names of attachments may be missing, and the report counts these mails.
- **A mail that cannot be read** does not hold up the others. It is remembered by its UID, tried in three runs, then reported as needing a person and left alone.

**`folder`** remembers path, size and time of change of each file it is done with. All files are read the first time, whatever `mail.start` says; the mail job leaves older mails alone. A file changed in the last 60 seconds waits for the next run, because it may still be being written. A file that cannot be read is tried in three runs and then reported. One above 30 MB is reported at once and not read.

The memory is `~/.bregma/<id>/mail-fetch.json`: it belongs to this computer. If it is lost, fetching starts from `mail.start` again and step 4 keeps out what is known. Another host, user or path under the same `id` starts anew too.

## 6. Commands

| Command | Does |
|---|---|
| `bregma mail fetch [folder] [--only ID] [--json]` | Fetches what is new |
| `bregma mail fetch --check` | Signs in, names the folders of the mailbox and how many mails wait. Writes nothing. For setting it up |
| `bregma mail fetch --since D` | Fetches older mails again from that day. The mark does not move back |
| `bregma mail run --fetch` | Fetches, then handles. If one mailbox cannot be reached, what is there is handled all the same |

Fetching and handling share one lock. `mail run` without `--fetch` and `mail replay` never open a mailbox.

`fetch --json` prints the object below. `run --fetch --json` prints the report of [MAIL.md](MAIL.md), section 5, with this under `fetch`.

```json
{"mailboxes": [
  {"id": "home", "new": 7, "known": 0, "partial": 0, "failed": 0, "needs_person": [], "problem": null},
  {"id": "club", "new": 0, "known": 0, "partial": 0, "failed": 0, "needs_person": [],
   "problem": {"code": "missing", "message": "The folder of club does not exist."}}
]}
```

| Code | Means |
|---|---|
| `password` | The variable is empty, or the command failed |
| `refused` | The mailbox did not accept the sign-in |
| `offline` | No answer in 30 seconds |
| `certificate` | The certificate is not trusted |
| `missing` | The folder does not exist |
| `failed` | The mailbox answered something else that is no use. Its words are in the message |

`known` counts mails that were asked for again and are there already. Exit code 0 when everything was fetched, 3 when a mailbox had a problem or a mail failed, 1 when the settings are wrong or another run is going on. For `run --fetch`, 3 can also mean that a mail was not handled. A run with exit code 0 ends with the line `Mail fetched: 7 new.`, which [Status](STATUS.md) can look for with `done`.

## 7. Ways to run it

Bregma has no scheduler of its own. It does one pass and ends, so anything that starts a command can run it.

| Way | How | Good for |
|---|---|---|
| **By hand** | `bregma mail run --fetch FOLDER` | One computer, no background job. Nothing is missed, only later |
| **Cron or a systemd timer** | The same line on a schedule | A machine that is always on |
| **An automation tool** (such as n8n) | It writes `.eml` or `.json` files into a folder; `kind: folder` | Where the tool already has access to the mailbox |
| **A container on a schedule** | Later | Needs a way to bring the workspace in and send it back, see section 10 |

```
0 4 * * *  . ~/.config/bregma.env && ~/bregma-app/current/.venv/bin/bregma mail run --fetch ~/garden >> ~/garden/logs/mail.log 2>&1
```

Variables in that file need `export`, and the file belongs to mode 600.

**One machine fetches for a workspace.** Two would each keep their own mark, and could make a task twice before the first one's files arrive.

## 8. Mailboxes

| Mailbox | Works with `imap`? |
|---|---|
| Any provider with IMAP and a password | Yes |
| A provider with a bridge program on this computer | Yes: `host` `127.0.0.1`, the bridge's port, `security` `none` or `starttls`. With `starttls` its certificate has to be trusted by the system |
| Gmail, private | With an app password, which needs 2-Step Verification: `imap.gmail.com` |
| Gmail in a company | **Only if the company allows app passwords and IMAP.** The normal password never works. An app password opens the whole mailbox and not just reading, so ask first |

`INBOX` at Gmail leaves out what a filter archives. Name the label's folder in `folders` to have it too.

## 9. Safety

- `password_command` runs only from the terminal or a schedule, as a list without a shell, for at most 30 seconds.
- **The web server never fetches,** never sees the password, and no address of the API starts it.
- Passwords are never written, printed or put into an error. What a server says in an error is cut to one line of 200 characters without control characters.
- Certificates are always checked. There is no setting to turn that off.
- Read-only by the way it asks, not by the password: the code has no command that changes a mailbox. A test looks for that.
- Folder names from the settings are quoted, and line breaks in them are refused.
- `mail.source` must stay inside the workspace, also after links are resolved.

## 10. Later

1. **`kind: gmail`**, the Gmail API with the `gmail.readonly` permission. Each person or company registers its own client. It is narrower than IMAP, where Google knows only full access.
2. **A button in the app** that fetches and handles. The server then needs the password and the API key, which section 9 rules out today. It needs a design of its own.
3. **`bregma sync`**, the sync of [TASKS.md](TASKS.md), section 9, as a command, for a machine without the web home. A container needs it, and it would have to send the decisions too.
4. **Deleting stored mails** after some days once they are handled.

## 11. In the code

```
bregma/jobs/mail/fetch/
  __init__.py     fetch(): the mailboxes in turn, the report
  settings.py     the `fetch` part of the settings
  parse.py        bytes of a mail to the file's content
  imap.py         the mailbox
  folder.py       the folder
  hand.py         takes each mail: known or not, parsed, written, counted
  state.py        what is done, on this computer
```

A kind is one file with `fetch` and `check`. It gives each mail to the `Hand`, which says whether it could be read. It knows nothing about parsing or storing. Only the standard library is used (`imaplib`, `email`, `html.parser`).

## 12. Done when

1. The parser has tests with invented mails: plain, HTML only, both, a wrong character set, an unknown one, no message id, no date, an attached mail, German headers.
2. IMAP is tested against a small server in the tests, without a network: first run, second run, nothing new, a changed UIDVALIDITY, a refused sign-in, a connection that breaks in the middle, a broken mail between two good ones, a large one.
3. A run killed at any point loses no mail and leaves no half file.
4. After three missed days the next run has every mail of them.
5. `security: none` to another host, and a `password` in the settings, are refused.
6. Over the same days of a real mailbox it stores the same mails as the program it replaces. Differences are explained one by one. Done on 26.12.2026 with 131 mails: all there, under the same names.
