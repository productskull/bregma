#!/usr/bin/env bash
# Make a release from this checkout: tools/release.sh 0.4.0
# Sets the version, runs every check, commits, tags and pushes. Nothing is pushed when a check fails.
set -euo pipefail
cd "$(dirname "$0")/.."
version="${1:-}"
stop() { echo "release: $*" >&2; exit 1; }

[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || stop "give a version such as 0.4.0"
[ "$(git branch --show-current)" = main ] || stop "releases are made from main"
[ -z "$(git status --porcelain)" ] || stop "commit or put aside your changes first"
git rev-parse -q --verify "refs/tags/v$version" >/dev/null && stop "v$version exists. A released version is never changed."
grep -q '^## Unreleased' CHANGELOG.md && stop "CHANGELOG.md still says '## Unreleased'. Make it '## $version (DD.MM.YYYY)' and commit"
grep -q "^## $version " CHANGELOG.md || stop "CHANGELOG.md has no section '## $version (DD.MM.YYYY)'"

python3 - "$version" <<'PY'
import pathlib, re, sys
for name, pattern in (
    ("pyproject.toml", r'(?m)^(version = ")[^"]+'),
    ("bregma/__init__.py", r'(__version__ = ")[^"]+'),
    ("ui/package.json", r'(?m)^(  "version": ")[^"]+'),
):
    path = pathlib.Path(name)
    text, count = re.subn(pattern, rf"\g<1>{sys.argv[1]}", path.read_text(), count=1)
    assert count == 1, name
    path.write_text(text)
PY
(cd ui && npm install --package-lock-only --ignore-scripts --no-audit --no-fund --silent)
uv lock --quiet
make check || stop "a check failed. The version numbers are changed but nothing is committed: git checkout . puts them back."
if [ -n "$(git status --porcelain)" ]; then
    git add pyproject.toml uv.lock bregma/__init__.py ui/package.json ui/package-lock.json
    git commit -q -m "Release $version"
fi
git tag -a "v$version" -m "Release $version"
git push --quiet origin main "v$version"
echo "Released v$version."
