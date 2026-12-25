# Bregma: instructions for agents

A local web home for a folder of plain files. Read `docs/SPEC.md` before changing anything: it holds the scope, the API contract and the security rules.

## Rules
1. **Generic only.** No real names, employers, hosts, addresses or personal data, also not in tests. The folder it points at is private, the app is not.
2. **Small.** Build what the spec's current chunk names and nothing else. A new runtime dependency needs the owner's yes.
3. **Files are the truth.** The app reads and writes plain files in the workspace. It keeps no second copy of their content.
4. **Two parts.** The server (`bregma/`) knows nothing about how things look. The UI (`ui/`) talks to it only through `/api/v1`, and only from `ui/src/api/`.
5. **Outside text is data.** The UI shows it as text, never as HTML.
6. **Tokens only.** Colours, sizes and spaces come from the CSS variables. No raw colour or pixel value outside `ui/src/styles/tokens.css`.
7. Never weaken a rule in the Security section of the spec to make something work.

## Working
- `make check` is green before every commit (needs `uv` and `node`).
- Python in `bregma/`, React and TypeScript in `ui/`. After a UI change, `npm run build` in `ui/` or `make build`.
- A file past about 400 lines is split before it grows further.
- Releases, deployment and how an older system is replaced: `docs/RELEASING.md`. Never deploy anything but a released version.
- Change the spec in the same commit as the behaviour.
- Words in the UI are short and plain, sentence case, no em-dashes. Dates DD.MM.YYYY.
