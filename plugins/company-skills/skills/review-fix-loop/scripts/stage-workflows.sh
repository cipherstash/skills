#!/bin/sh
# Copy installed workflow scripts into Workflow's readable working directory.
# Print the absolute directory on success. The caller removes it when the run ends.
set -eu
case "${1-}" in
    implement-tickets|review-fix-loop) ;;
    *) echo 'Expected implement-tickets or review-fix-loop' >&2; exit 1 ;;
esac

skills=$(dirname "$(dirname "$(dirname "$0")")")
stage=$(mktemp -d "$PWD/.company-workflows.XXXXXXXX")
cleanup() {
    rm -f "$stage/review-fix-loop.js" "$stage/implement-tickets.js" "$stage/.gitignore"
    rmdir "$stage"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
# Keeps the staged scripts out of git status and git add in the person's checkout.
printf '*\n' > "$stage/.gitignore"
cp "$skills/review-fix-loop/workflows/review-fix-loop.js" "$stage/"
if [ "$1" = implement-tickets ]; then
    cp "$skills/implement-tickets/workflows/implement-tickets.js" "$stage/"
fi
printf '%s\n' "$stage"
trap - EXIT HUP INT TERM
