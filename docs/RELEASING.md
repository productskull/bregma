# Releases and deployment

## The three places

| Place | Holds | Rule |
|---|---|---|
| This repository | Generic code only | What one person or company needs becomes a setting, never a line of code here |
| A workspace | Files, settings, rules, own tools | Never copied into this repository |
| A machine that runs jobs | Released versions side by side | Never a checkout that someone edits |

## Working

- `main` always passes `make check`.
- Work in progress is tried on a **copy** of a workspace. A real one is only used with a released version.
- A released version is never changed. A mistake gets a new version.
- Versions are `0.MINOR.PATCH` for now: MINOR for something new or a changed file format, PATCH for a fix.

## Releasing

1. Add a section to `CHANGELOG.md`, in words for the person who uses it, and commit.
2. `tools/release.sh 0.4.0` sets the version, runs every check, commits, tags and pushes.
3. `tools/deploy.sh HOST 0.4.0` installs it on the other machine, runs the tests there, and only then switches.
4. `tools/deploy.sh HOST --rollback` goes back in seconds. The version before stays installed.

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
