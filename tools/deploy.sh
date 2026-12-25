#!/usr/bin/env bash
# Install a released version on a machine that runs jobs, and switch to it when its tests pass there.
#   tools/deploy.sh HOST 0.4.0       install and switch
#   tools/deploy.sh HOST --rollback  back to the version before
#   tools/deploy.sh HOST --status    what is there
# HOST is a name ssh knows. On that machine: BREGMA_REPO (default ~/git/bregma-app.git) holds the
# released versions, BREGMA_HOME (default ~/bregma-app) the installed ones. Jobs start
# $BREGMA_HOME/current/.venv/bin/bregma. A job that is running keeps the version it started with.
set -euo pipefail

if [ "${1:-}" != "--here" ]; then
    [ $# -eq 2 ] || { sed -n '2,5p' "$0" | cut -c3-; exit 2; }
    [[ "$2" =~ ^([0-9]+\.[0-9]+\.[0-9]+|--rollback|--status)$ ]] || { echo "deploy: '$2' is not a version" >&2; exit 2; }
    exec ssh "$1" "bash -s -- --here '$2'" < "$0"
fi

export PATH="$HOME/.local/bin:$PATH"
base="${BREGMA_HOME:-$HOME/bregma-app}"
repo="${BREGMA_REPO:-$HOME/git/bregma-app.git}"
what="$2"
stop() { echo "deploy: $*" >&2; exit 1; }
name() { local to; to="$(readlink "$base/$1" 2>/dev/null)" && basename "$to" || true; }
point() { ln -sfn "releases/$2" "$base/.$1.new" && mv -Tf "$base/.$1.new" "$base/$1"; }

mkdir -p "$base/releases"
exec 9> "$base/.lock"
flock -n 9 || stop "another deploy is running"
now="$(name current)"
before="$(name previous)"

case "$what" in
--status)
    echo "current:  ${now:-none}"
    echo "previous: ${before:-none}"
    exit 0 ;;
--rollback)
    [ -n "$before" ] || stop "there is no version to go back to"
    [ -e "$base/releases/$before/.ready" ] || stop "$before is not complete"
    point current "$before"
    point previous "$now"
    echo "Now $before, was $now."
    exit 0 ;;
esac

tag="v$what"
dir="$base/releases/$tag"
if [ ! -e "$dir/.ready" ]; then
    git --git-dir="$repo" rev-parse -q --verify "refs/tags/$tag" >/dev/null || stop "$tag is not released"
    [ "$dir" != "$base/releases/$now" ] || stop "$tag is in use but not marked as complete"
    rm -rf "$dir"
    mkdir "$dir"
    git --git-dir="$repo" archive "refs/tags/$tag" | tar -x -C "$dir"
    cd "$dir"
    echo "Installing $tag and running its tests..."
    uv sync --quiet --locked --extra mail
    .venv/bin/python -m pytest < /dev/null || stop "the tests of $tag fail here. ${now:-Nothing} stays in use."
    uv sync --quiet --locked --extra mail --no-dev
    .venv/bin/bregma mail --help > /dev/null
    touch .ready
fi
if [ "$now" = "$tag" ]; then
    echo "$tag is in use already."
    exit 0
fi
point current "$tag"
[ -z "$now" ] || point previous "$now"
echo "Now $tag, was ${now:-nothing}."

# Keep the two in use and the three newest others.
cd "$base/releases"
kept=0
for old in $(ls -1t); do
    [ "$old" != "$tag" ] && [ "$old" != "$now" ] || continue
    kept=$((kept + 1))
    [ "$kept" -le 3 ] || rm -rf "${base:?}/releases/$old"
done
