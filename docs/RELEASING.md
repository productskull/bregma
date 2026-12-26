# Releases and deployment

## The four places

| Place | Holds | Rule |
|---|---|---|
| This repository | Generic code only | What one person or company needs becomes a setting, never a line of code here |
| A workspace | Files, settings, rules, own tools | Never copied into this repository |
| The release copy: a worktree beside this checkout | One released version, for opening a real workspace on the computer where Bregma is developed | Nobody edits there |
| A machine that runs jobs | Released versions side by side | Never a checkout that someone edits |

## Working

- How work gets onto `main`: [CONTRIBUTING.md](../CONTRIBUTING.md). `main` always passes `make check`.
- Work in progress is tried on a **copy** of a workspace. A real one is only used with a released version.
- A released version is never changed. A mistake gets a new version.
- Versions are `0.MINOR.PATCH` for now: MINOR for something new or a changed file format, PATCH for a fix.

## Releasing

1. One release at a time, from the main checkout. In `CHANGELOG.md` turn `## Unreleased` into `## 0.4.0 (DD.MM.YYYY)`, check that it is in words for the person who uses it, and commit.
2. `tools/release.sh 0.4.0` sets the version, runs every check, commits, tags and pushes.
3. Move the release copy, then restart Bregma there:
   ```bash
   git -C ../bregma-app-live checkout --detach v0.4.0
   ```
   The first time: `git worktree add --detach ../bregma-app-live v0.4.0`. Back is the same with the version before.
4. `tools/deploy.sh HOST 0.4.0` installs it on the other machine, runs the tests there, and only then switches.
5. `tools/deploy.sh HOST --rollback` goes back in seconds. The version before stays installed.

## Replacing an older system piece by piece

For each job of the old system:

1. Build the generic version here. What is special about the old system stays in its settings.
2. Test it on copies of real data.
3. Put **one switch** into the old system: old or new. Never both writing the same thing.
4. Turn it on. Going back is the switch, not a repair.
5. After four quiet weeks delete the old code **and the switch**. A replacement is finished only then.

Keep a list of the jobs with their state beside the old system.

## Starting somewhere new

Take a released version and make a workspace with it: `bregma setup FOLDER`, then `bregma open FOLDER`. Nothing else comes along. The settings of another workspace are no starting point, `docs/` is.
