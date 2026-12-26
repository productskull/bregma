# Updates: spec

Version 1, 26.12.2026. Follows [SPEC.md](SPEC.md).

## 1. One version

The app, the skills and the templates have one version and come in one package. There is no second channel for skills. An update has two parts: the package on the computer, then the files in each workspace.

## 2. `bregma update [FOLDER]`

1. Asks PyPI for the newest version and says where to read what is new.
2. After a yes: `uv tool upgrade bregma`.
3. Starts the **new** `bregma setup FOLDER --update` as its own process, because the running one is still the old version. It shows newer skills and templates and writes only after a yes ([SETUP.md](SETUP.md), section 3).
4. Says to restart Bregma.

FOLDER is found as for `bregma task`: the workspace the command is called in, otherwise the last one opened. A folder that setup did not make is left alone.

| Case | What happens |
|---|---|
| `bregma update --check` | Step 1 only, changes nothing. Exit code 0 for up to date, 10 for a newer version, 1 for no answer |
| Up to date already | Goes on with step 3 |
| Installed with `uv tool` | As above. Recognised by `uv-receipt.toml` in the folder of the tool |
| Runs from a checkout, or installed another way | Changes nothing, says which kind it is and what to do |
| Installed with a fixed version or from a file | uv changes nothing. It says so and gives the full install command, with extras such as `mail` |
| No network | One plain sentence. Step 3 is still offered |

**Back:** `uv tool install bregma==VERSION` installs that version and stays on it. Skills already updated in a workspace stay newer, git brings the older ones back. A release that changes a file format says so in the changelog.

## 3. Easy to check, never by itself

- **Settings** shows the version and **Check for updates**. Only a click asks. The answer names the newer version, links to what is new and gives the command. The page never installs anything.
- The request goes from the server to one fixed address on PyPI. Redirects are not followed, 10 seconds and 4 MB are the limit. It says nothing about the person or the workspace. Of the answer only the version is used, and only when it is three numbers such as 0.14.0.
- No check at the start, no mark that comes from the network, no schedule.

`POST /api/v1/update/check` with `{}` answers `{"newest": "0.15.0", "newer": true, "notes": "https://...", "installed": "tool"}`. `installed` is `tool`, `checkout` or `other`. Without a usable answer: 502 `no_answer`.

## 4. When a workspace is behind

After an update the app is newer than the skills in a workspace. Setup keeps marks of the files it wrote, so Bregma sees this without a network.

- `bregma open` and `serve` print it with the command, and Home shows one quiet line. With several workspaces each says it for itself.
- A workspace is behind when there is a newer version of a file nobody changed, or a file that setup never wrote there. What the person changed or deleted does not count, nor do the pages that are theirs from the start (`me.md` and the others in [SETUP.md](SETUP.md), section 3).
- **Two computers, one workspace:** `setup.version` in the settings holds the newest Bregma that set it up. An older one never puts files back.
- The server only reads for this. `GET /api/v1/setup` answers `{"behind": true, "command": "bregma setup /path --update"}`.

## 5. In the code

```
bregma/versions.py          comparing version numbers
bregma/update/
  pypi.py                   the one request
  installed.py              uv tool, checkout or something else
  cli.py                    the command. The server never loads it
bregma/server/update_api.py  the check for the page, and whether the workspace is behind
```

## 6. Done when

1. Newer, same and older versions, broken answers, no network, each kind of installation and an upgrade that changes nothing have tests, with stand-ins for PyPI and uv.
2. Tests show that nothing is asked at the start, by a page or by setup, and that the check needs the sign-in and the token.
3. A real update from the version before was done in an empty home, with one changed skill, and every file was compared.
