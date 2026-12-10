#!/bin/sh
# Copy installed workflow scripts into Workflow's readable working directory.
#
# Input: one argument, implement-tickets or review-fix-loop. review-fix-loop stages
# review-fix-loop.js; implement-tickets stages that and implement-tickets.js.
# Output: a private run directory under .scratch/workflows/ in the current
# directory. Its absolute path is the only line on stdout. The caller removes
# the staged scripts, the run's .gitignore, and the run directory when the run
# ends. The parent directories remain after success or failure.
# Dependencies: POSIX sh, dirname, mkdir, mktemp, cp, rm, rmdir, and the installed
# plugin layout, with this script beside the other skills' directories.
# Failure: any other argument prints an error to stderr and exits 1 before creating
# anything. A failed copy, or HUP, INT or TERM, removes the partial directory and exits
# non-zero with nothing on stdout.
set -eu
case "${1-}" in
    implement-tickets|review-fix-loop) ;;
    *) echo 'Expected implement-tickets or review-fix-loop' >&2; exit 1 ;;
esac

skills=$(dirname "$(dirname "$(dirname "$0")")")
staging_root="$PWD/.scratch/workflows"
mkdir -p "$staging_root"
stage=$(mktemp -d "$staging_root/run.XXXXXXXX")
cleanup() {
    rm -f "$stage/review-fix-loop.js" "$stage/implement-tickets.js" "$stage/.gitignore"
    rmdir "$stage"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
printf '*\n' > "$stage/.gitignore"
cp "$skills/review-fix-loop/workflows/review-fix-loop.js" "$stage/"
if [ "$1" = implement-tickets ]; then
    cp "$skills/implement-tickets/workflows/implement-tickets.js" "$stage/"
fi
printf '%s\n' "$stage"
trap - EXIT HUP INT TERM
