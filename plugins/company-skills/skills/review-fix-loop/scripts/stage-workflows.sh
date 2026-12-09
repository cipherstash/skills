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
# Before writing, it runs the checks in CONTRIBUTING.md's "Where a skill writes its files"
# with workflows as the skill: it exits 1, writing nothing, when .scratch,
# .scratch/workflows or .scratch/workflows/.gitignore is a symbolic link, or when git
# tracks a file in .scratch/workflows/. A commit controls those paths, and a symbolic
# link it adds would turn the write into one outside the working tree.
# Failure: any other argument prints an error to stderr and exits 1 before creating
# anything. A failed copy, or HUP, INT or TERM, removes the partial directory and exits
# non-zero with nothing on stdout. A signal that arrives while mktemp makes the
# directory waits until mktemp has printed its path, so the directory is removed too. It keeps .scratch/workflows/.gitignore, as the
# caller does, because a run staged at the same time may already rely on it.
set -eu
case "${1-}" in
    implement-tickets|review-fix-loop) ;;
    *) echo 'Expected implement-tickets or review-fix-loop' >&2; exit 1 ;;
esac

skills=$(dirname "$(dirname "$(dirname "$0")")")
if root=$(git rev-parse --show-toplevel 2>/dev/null); then
    cd "$root"
    tracked=$(git ls-files -- .scratch/workflows)
else
    root=$PWD
    tracked=''
fi
stage=''
interrupted=''
cleanup() {
    if [ -n "$stage" ]; then
        rm -f "$stage/review-fix-loop.js" "$stage/implement-tickets.js"
        rmdir "$stage"
    fi
    # Never remove .scratch/workflows/ or its .gitignore: no check and removal can be one
    # step, so a run staging in between would lose its ignore file or fail mktemp.
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
# CONTRIBUTING.md's command with workflows as <skill>. Its run folder is the mktemp directory below.
if ! { test ! -L .scratch && test ! -L .scratch/workflows && test ! -L .scratch/workflows/.gitignore \
        && test -z "$tracked"; }; then
    echo "$root/.scratch/workflows is not safe to write in: a path in it is a symbolic link, or git tracks a file in it" >&2
    exit 1
fi
mkdir -p .scratch/workflows
# Keeps the staged scripts out of git status and git add in the person's checkout.
printf '*\n' > .scratch/workflows/.gitignore
# mktemp runs with the signals ignored, so it always prints the directory it made. A signal that
# arrives meanwhile only sets a flag, and the exit below then removes the recorded directory.
trap 'interrupted=1' HUP INT TERM
stage=$(trap '' HUP INT TERM; mktemp -d "$root/.scratch/workflows/XXXXXXXX")
trap 'exit 1' HUP INT TERM
[ -z "$interrupted" ] || exit 1
cp "$skills/review-fix-loop/workflows/review-fix-loop.js" "$stage/"
if [ "$1" = implement-tickets ]; then
    cp "$skills/implement-tickets/workflows/implement-tickets.js" "$stage/"
fi
printf '%s\n' "$stage"
trap - EXIT HUP INT TERM
