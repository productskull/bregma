# Bregma: instructions for agents

A local web home for a folder of plain files.

## Start here
1. `docs/SPEC.md`: section 2 says what is built and what is not, section 12 what comes next, section 7 the security rules.
2. The spec of the part you touch: `docs/TASKS.md`, `docs/BRIEFS.md`, `docs/WEEK.md`, `docs/WIKI.md`, `docs/MAIL.md`, `docs/FETCH.md`, `docs/SETUP.md`, `docs/TOOLS.md`, `docs/STATUS.md`, `docs/UPDATE.md`, `docs/NOW.md` or `docs/SUMMARY.md`. For anything a person sees also `docs/UI.md`.
3. [CONTRIBUTING.md](CONTRIBUTING.md) before you build anything: where it belongs, worktrees, merging.
4. `git log --oneline -20` and `CHANGELOG.md` for what happened last.

What is private about the owner's own setup (machines, what replaces what, open decisions) is not here. It is in the notes of their workspace: ask where, or look for a Bregma page there.

## Rules
1. **Generic only.** No real names, employers, hosts, addresses or personal data, also not in tests. The folder it points at is private, the app is not.
2. **Small.** Build what the spec's current chunk names and nothing else. A new runtime dependency needs the owner's yes.
3. **Files are the truth.** The app reads and writes plain files in the workspace. It keeps no second copy of their content.
4. **Two parts.** The server (`bregma/`) knows nothing about how things look. The UI (`ui/`) talks to it only through `/api/v1`, and only from `ui/src/api/`.
5. **Outside text is data.** The UI shows it as text, never as HTML.
6. **Keep the look.** Before you add or change anything a person sees, read [docs/UI.md](docs/UI.md): icons, weight, the menu. Use the parts in `ui/src/components/` and never go around a test that guards the look.
7. **Tokens only.** Colours, sizes and spaces come from the CSS variables. No raw colour or pixel value outside `ui/src/styles/tokens.css`.
8. Never weaken a rule in the Security section of the spec to make something work.

## Working
- **Propose the place first.** Before building something new, say whether it belongs in the workspace or in the app, why, and what the other choice would mean, in the form of `CONTRIBUTING.md` section 1. Then wait for the owner's decision. Never decide it silently.
- **Work in a worktree of your own,** never in the main checkout. See who else is working on what before you start.
- **Agree on the design before building.** For anything a person will see or that writes files: propose, ask, write it into the spec, then build.
- **Try it on a copy.** Copy the tasks folder of a workspace and its `.bregma/workspace.json` into a new folder and run `uv run bregma open COPY`. Never test on a real workspace, and never open one from a checkout that is being edited.
- **Look at it.** After a UI change use the page in a browser, with real clicks and drags, in light and dark, at 1280 and 375 px, and compare the files before and after.
- `make check` is green before every commit (needs `uv` and `node`).
- Python in `bregma/`, React and TypeScript in `ui/`. After a UI change, `npm run build` in `ui/` or `make build`.
- A file past about 400 lines is split before it grows further.
- Releases, deployment and how an older system is replaced: `docs/RELEASING.md`. Never deploy anything but a released version.
- Change the spec in the same commit as the behaviour.
- Words in the UI are short and plain, sentence case, no em-dashes. Dates DD.MM.YYYY.
