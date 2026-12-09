#!/bin/sh
# Copy installed workflow scripts into Workflow's readable working directory.
#
# Input: one argument, implement-tickets or review-fix-loop. review-fix-loop stages
# review-fix-loop.js; implement-tickets stages that and implement-tickets.js.
# Output: a new directory .scratch/workflows/XXXXXXXX at the root of the git working tree
# holding the current directory, or under the current directory when it is in none,
# mode 0700, holding only the staged scripts. Its absolute path is the only line on stdout.
# The helper owns .scratch/workflows/ and writes '*' to .scratch/workflows/.gitignore
# on every run, so no staged script is committed or shows as untracked. It writes
# nothing else in .scratch/, where a person may keep their own files. The caller
# removes the staged scripts and their directory when the run ends, and keeps
# .scratch/workflows/.gitignore, which covers any other run staged at the same time.
# Dependencies: POSIX sh, mktemp, mkdir, cp, rm, rmdir, git to find the working tree's
# root, and the installed plugin layout, with this script in review-fix-loop/scripts/
# beside the other skills' directories.
# Failure: any other argument prints an error to stderr and exits 1 before creating
# anything. A failed copy, or HUP, INT or TERM, removes the partial directory, and any
# .scratch/workflows/ or .scratch/ this run created, and exits non-zero with nothing
# on stdout.
set -eu
case "${1-}" in
    implement-tickets|review-fix-loop) ;;
    *) echo 'Expected implement-tickets or review-fix-loop' >&2; exit 1 ;;
esac

skills=$(dirname "$(dirname "$(dirname "$0")")")
root=$(git rev-parse --show-toplevel 2>/dev/null) || root=$PWD
scratch="$root/.scratch"
workflows="$scratch/workflows"
made_scratch=false
made_workflows=false
stage=''
cleanup() {
    if [ -n "$stage" ]; then
        rm -f "$stage/review-fix-loop.js" "$stage/implement-tickets.js"
        rmdir "$stage"
    fi
    # Another run may have staged here since this one made the folder: its scripts stay ignored.
    if [ "$made_workflows" = true ] && [ "$(ls -A "$workflows")" = .gitignore ]; then
        rm -f "$workflows/.gitignore"
        rmdir "$workflows"
    fi
    if [ "$made_scratch" = true ]; then
        rmdir "$scratch" 2>/dev/null || true
    fi
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
# A run staged at the same time may make either folder first.
if mkdir "$scratch" 2>/dev/null; then made_scratch=true; fi
if mkdir "$workflows" 2>/dev/null; then made_workflows=true; fi
# Keeps the staged scripts out of git status and git add in the person's checkout.
printf '*\n' > "$workflows/.gitignore"
stage=$(mktemp -d "$workflows/XXXXXXXX")
cp "$skills/review-fix-loop/workflows/review-fix-loop.js" "$stage/"
if [ "$1" = implement-tickets ]; then
    cp "$skills/implement-tickets/workflows/implement-tickets.js" "$stage/"
fi
printf '%s\n' "$stage"
trap - EXIT HUP INT TERM
