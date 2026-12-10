#!/bin/sh
# Copy installed workflow scripts into Workflow's readable working directory.
#
# Input: one argument, implement-tickets or review-fix-loop. review-fix-loop stages
# review-fix-loop.js; implement-tickets stages that and implement-tickets.js.
# Output: a private run directory under .scratch/workflows/ at the working tree
# root, or under the current directory when outside a working tree. Its absolute
# path is the only line on stdout. The caller removes the staged scripts and run
# directory when the run ends.
# Dependencies: POSIX sh, git, grep, mkdir, mktemp, cp, rm, rmdir, and the installed plugin layout, with
# this script in review-fix-loop/scripts/ beside the other skills' directories.
# Failure: any other argument prints an error to stderr and exits 1 before creating
# anything. A failed copy, or HUP, INT or TERM, removes the partial directory and exits
# non-zero with nothing on stdout.
set -eu
case "${1-}" in
    implement-tickets|review-fix-loop) ;;
    *) echo 'Expected implement-tickets or review-fix-loop' >&2; exit 1 ;;
esac

skills=$(dirname "$(dirname "$(dirname "$0")")")
root=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
scratch="$root/.scratch"
mkdir -p "$scratch/workflows"
if [ ! -f "$scratch/.gitignore" ]; then
    printf '*\n' > "$scratch/.gitignore"
elif ! grep -qxF '*' "$scratch/.gitignore" 2>/dev/null; then
    printf '\n*\n' >> "$scratch/.gitignore"
fi
stage=$(mktemp -d "$scratch/workflows/run.XXXXXXXX")
cleanup() {
    rm -f "$stage/review-fix-loop.js" "$stage/implement-tickets.js"
    rmdir "$stage"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
cp "$skills/review-fix-loop/workflows/review-fix-loop.js" "$stage/"
if [ "$1" = implement-tickets ]; then
    cp "$skills/implement-tickets/workflows/implement-tickets.js" "$stage/"
fi
printf '%s\n' "$stage"
trap - EXIT HUP INT TERM
