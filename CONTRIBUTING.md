# How something gets into Bregma

For people and agents. It covers where an addition belongs, how it is built beside other work, and how it reaches the workspaces that use it. What to watch in the code is in [AGENTS.md](AGENTS.md), releases are in [docs/RELEASING.md](docs/RELEASING.md).

**The app** is this repository. **A workspace** is a folder the app points at, with one person's files, settings and own tools. The app is the same for everyone, a workspace is not.

## 1. Decide where it belongs

Do this before building, also for something small. Ask in this order; the first yes decides.

| # | Question | If yes |
|---|---|---|
| 1 | Can a setting or a rule file that exists already do it? | Workspace: change that |
| 2 | Does it only make sense with the facts, systems or process of one person or company? | Workspace: an own tool or script |
| 3 | Is only a value special, and the rest generic? | App: the behaviour and a setting. Workspace: the value |
| 4 | Does it pass all four tests below? | App |
| 5 | None of these | Workspace, until it passes |

**The four tests for the app**

1. A stranger with a new, empty workspace would understand it and could use it.
2. It can be described and tested with invented data only.
3. It needs something only the app has: the server, the pages, sign-in, safe writing, setup or a job.
4. It has proved useful: about a week of use in one workspace, or a need in a second one.

### The owner decides, on a clear proposal

The table gives a recommendation, not the decision. Whoever wants to build something says this first, in the chat and in these words, and waits for the answer:

```
Place: workspace (recommended) or app
Why: which question or test decided it
In the workspace it would be: what, and where it lives
In the app it would be: what, and which setting it needs
What the other choice costs: one sentence
Your decision: workspace, or app?
```

- The owner can choose the other place, and can waive test 4 for something the rest builds on.
- **Tests 1 and 2 cannot be waived.** What fails them would put something private or special into everyone's app.
- The answer is written down with its date where the work is tracked.
- It is asked again when the thing changes its nature, for example when a second workspace wants it.

### Examples

| Addition | Place | Decided by |
|---|---|---|
| Fetching mail from a mailbox | App, the mailbox is a setting | Question 3 |
| "Mails from this sender are never tasks" | Workspace, in its rules | Question 1 |
| A report from one bank's statements | Workspace | Question 2 |
| A page for one company's checks before a release | Workspace, in `tools/` | Question 2 |
| A prompt that prepares a talk with one person | Workspace first, the app after a week of use | Question 5, later 4 |

An own page or card inside Bregma is not possible yet ([docs/SPEC.md](docs/SPEC.md), section 11). Until then it is a script or a page of its own.

## 2. From a workspace into the app

1. **Write what it does** in general words, as a spec with invented data.
2. **Build it new from that spec.** Never copy the file, its texts or its data across.
3. **Release it** and update the workspace's Bregma.
4. **Switch the workspace over,** then delete its own version. Two versions of one thing are not kept.

**When the workspace belongs to an employer:** Bregma is only used there, not developed. Tools made there stay there. No file, text, screenshot or data leaves it. A general idea can be built new for the app on a private computer and in private time, once it is clear that the contract allows it. The release then replaces the tool made at work. If that is not clear or not worth it, the tool simply stays where it is.

## 3. Build it beside other work

- **One piece of work, one branch, one worktree.** One word names all of it:
  ```bash
  git worktree add -b TOPIC ../bregma-app-TOPIC main
  ```
- **The main checkout stays on a clean `main`.** It is only for merging and releasing.
- **Say what you touch before the first change,** and look at what others touch. Several people or agent sessions may work at once. Where that is written down is the owner's choice: look in the notes of their workspace, or ask.
- **When two pieces of work touch the same files,** stop and ask who goes first.
- **Agents that help an agent** work in its worktree, each in folders of its own. They do not commit, merge or release.
- **Try it on a copy** of a workspace and on a port of its own. A real workspace only ever sees a released version.
- **Push the branch** to the private remote at the end of each working block.

## 4. Merge

1. Rebase on `main`. `make check` is green in the worktree.
2. Spec and tests are in the branch. What a user notices is in `CHANGELOG.md` under `## Unreleased`, without a version number, so that two branches do not claim the same one.
3. The owner has tried it and said yes, if it can be seen or writes files. Fixes, tests and documents need no yes.
4. In the main checkout: `git merge --ff-only TOPIC`, then `git push`. One branch at a time.
5. Clean up: the worktree, the branch here and on the remote, the copy it was tried on, its preview entry.
   ```bash
   git worktree remove ../bregma-app-TOPIC && git branch -d TOPIC && git push origin --delete TOPIC
   ```

A change of a few lines that is merged in the same session can skip the note about what it touches, not the worktree.

## 5. Release

One at a time, see [docs/RELEASING.md](docs/RELEASING.md). A merge does not reach anyone's real workspace. A release does.
