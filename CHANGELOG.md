# Changelog

What changed for the person who uses it. Newest first.

## 0.18.0 (28.12.2026)

- **Tags on tasks:** put tasks together that share no project. Set them in More or in the details, filter, group or make lanes by them, and drag a task from one tag to another. They are ordinary `tags` in the file, as Obsidian has them.
- **Groups for a grooming session:** ask your agent to sort tasks into groups. It tags them, makes a view on the Tasks page and gives you the link, and the view appears while the page is open. When you are done it clears the tags and the view in one step (`bregma task clear-tag`), so the list of tags stays short. `bregma update` brings the new lines of the skill into your workspace.
- **Several computers with one workspace:** update all of them before you save a view. An older Bregma cannot read the new views and shows only the first five.

## 0.17.0 (27.12.2026)

- **Your agent knows what you have open:** say "let's go through this one" or "I made some changes" while Bregma is open beside the chat. `bregma now` tells it the view, the tasks in the order you see them and the open task, `bregma changes` what was changed in the last days, from what to what. It never sees text you have not saved. `bregma update` brings the new lines of the skill into your workspace.
- **A line with every message,** if you want it: with one hook in Claude Code the agent knows it without asking. See `docs/NOW.md`, section 4. Nothing is set up by itself.
- **The names of icons** on hover are no longer covered by the next task or cut off at the edge of a panel.

## 0.16.0 (27.12.2026)

- **A logo:** three plates of a skull from above and the point where they meet, which is what bregma means. The tab in the browser shows it in the accent colour of the workspace, so two open workspaces can be told apart.
- **Menu:** every place has an icon, and the menu can be collapsed to only the icons. The name shows when you point at one. The browser remembers it.
- **Tasks:** cards and lists stand out more from the page. Done and More are a small toolbar, now also on the cards of the board.
- **Dragging:** the card follows the pointer into another column or group. Before, it stayed where it was until you let go.
- **Icons instead of words** for sync, close, filter, sort, group, layout and fields. Each says its name when you point at it, and sort and group still show what they are set to.

## 0.15.0 (26.12.2026)

- **Briefs:** "Prepare today" on the Tasks page looks at the tasks of the Today view and writes a short brief for those that need one: where it stands and one first step, with drafts and numbers folded below. Clear tasks are left alone, and where too little is known you get one question. "Brief this" does a single task. Needs Claude Code. In the terminal: `bregma brief`.
- **Two dates for a task:** Scheduled is the day you want to work on it, Due the day it must be done. A plan that has passed stays in Today and is never red. Only a missed last day is overdue. "Prepare today" also finds last days that only stand in the text, and offers to set them.
- **This week on Home:** the outcomes from your weekly reset, the goal each one serves and how far its tasks are. You tick an outcome yourself. `bregma week` shows the same in the terminal.
- **New skills for your agent:** `goals` for the quarter ("help me set goals") and `plan-day` ("plan my day"). `weekly-reset` reads your goals. `bregma update` or `bregma setup FOLDER --update` brings them into your workspace.
- **Files with one date** under another word keep working as they did, until you take that line out of `workspace.json`. Update every computer that shares the workspace first. See `docs/TASKS.md`, section 2.

## 0.14.0 (26.12.2026)

- **Updates:** `bregma update` installs the newest version and then brings newer skills and templates into your workspace, each after a yes. Settings has a button that checks for a newer version. Bregma never checks by itself.
- **Home and `bregma open`** say when your workspace has older skills than the app. `bregma setup FOLDER --update` renews them without asking the setup questions again.
- **Files from before 0.12.0** are named once by setup, so you know that they are not updated. Those with the same text as today are updated from now on.
- **Two computers with one workspace:** the one with the older Bregma no longer puts older skills back.

## 0.13.0 (26.12.2026)

- **Menu:** tools with a page of their own stand under Tools, one click away.

## 0.12.0 (26.12.2026)

- **Get started:** say "get me started" to your agent in a new workspace. It takes whatever you have, learns who you are, asks only for the rest and fills the wiki.
- **Meetings:** a brief with a cheat sheet from participants, topics or both, and tasks and decisions from notes or a transcript afterwards.
- **Tools:** say "build a tool for Bregma that does X" to your agent. A tool shows up on the page Tools and on Home, has a form if it needs one, and its result can go to your chat. It runs only after your yes, and asks again when it was changed. You decide for each whether it is only a card or also has a page of its own.
- **Charts in cards** are drawn live, and any card can be saved as a still image that looks the same: `bregma card --still`.
- **Weekly reset:** three outcomes for the week, and on request a status text.
- **About me:** `me.md` tells agents and the wiki who you are and how you like things.
- **New versions of a document** in the wiki are recognized by their link. Lines that are no longer in it are shown in the feed, and you keep them or take them out.
- **Setup** offers your name and language, and brings newer skills and templates into a workspace where nobody changed them.
- **Fixed:** the commands of the wiki take the workspace you are in, no longer the last one that was opened.
- **Sync** can send the whole folder, for a workspace whose git remote is its backup.

## 0.11.0 (26.12.2026)

- **Cards in your colours:** what Bregma shows in Discord has the accent of your theme and the numbers of the Home card.
- **The last week:** `bregma summary --week` shows what was closed, which due dates were kept, and what has been overdue so long that it needs a decision.
- **One place for cards:** any program can hand Bregma a card and get it back for Discord or Slack with `bregma card`.
- **For charts:** Bregma remembers for each day when the open tasks were due.
- The settings for the chat are now under `chat`, not `summary`.

## 0.10.0 (26.12.2026)

- **Tasks from the terminal:** `bregma task` lists, finds, adds, changes, finishes and merges tasks, shows what happened to one, and takes changes back. Made for agents, so they no longer edit the files by hand. `bregma sync` sends the changes to the other copy.
- **Streak:** how many days in a row something was closed and the open tasks did not grow. On Home, in the Tasks card, and as `bregma streak`. Triaging new tasks does not break it. Off until `"streak": {"on": true}` is in `workspace.json`.
- **Summary:** `bregma summary` shows the day in a short message and can send it to Discord or Slack, whichever the workspace is set up for. Off until a chat is set up.
- **Setup** adds a skill that tells Claude how to use the commands.
- **7 days or less:** a task due in exactly seven days now counts as close, everywhere. Until now it was six.

## 0.9.0 (26.12.2026)

- **Wiki:** put documents, notes and transcripts into the inbox, and Claude Code turns them into pages about people, projects, products, the market and how you work. Every line leads to its source, and the originals are kept unchanged.
- **Feed:** what each source changed, with the words behind it. Take back a line, or say what is wrong and it is put right.
- **Where to look:** a list of places outside the folder and what each is in charge of. Bregma suggests new ones.
- **Setup** makes the folders for it and tells agents to start at the wiki. People and terms live there now, no longer in `people/` and `reference/`, unless you leave the wiki out.

## 0.8.0 (26.12.2026)

- **Fetching mail:** `bregma mail fetch` brings new mails from a mailbox (IMAP) or from a folder where another program puts them. `bregma mail run --fetch` does both steps. It changes nothing in the mailbox, catches up after missed days, and one broken mail no longer holds up the others.

## 0.7.0 (26.12.2026)

- **Restart message:** when Bregma was updated while it runs, every page says so and how to restart it.

## 0.6.0 (25.12.2026)

- **Status:** a second tab in Settings shows whether the jobs on another machine still run, which of them use an older Claude model, and when a sign-in ends. Home shows a card only when something needs you.
- **`bregma status check`:** looks at the jobs of a machine every few minutes, writes only when something changed, and can send an alert that repeats once a day.

## 0.5.0 (25.12.2026)

- **Setup:** `bregma setup FOLDER` makes a new or existing folder a workspace: folders, templates, a page of rules for agents and settings, in English or German. It shows what it will create first and never changes a file that is there.

## 0.4.0 (25.12.2026)

- **Tasks, two computers:** changes in the tasks folder and `.bregma/` are sent and brought in by themselves through git. When both sides changed the same field, the page asks. Off until `"sync": {"git": true}` is in `workspace.json`.

## 0.3.1 (25.12.2026)

- **Mail to tasks:** an attached invoice gets a title that says to pay it, not to file it.

## 0.3.0 (25.12.2026)

First version that runs jobs on another machine.

- **Web home:** sign-in, theme, Home with the tasks overview.
- **Tasks page:** views you can change and save, filters, list and board, your own order, details, undo.
- **Mail to tasks:** `bregma mail run`, `replay` and `explain`.
- **Releases:** `tools/release.sh` and `tools/deploy.sh`.

Not in it yet: keeping two copies of a workspace in step, the Status page.
