#!/usr/bin/env python3
"""Read-only Git worktree reconciliation. Requires Python 3 and Git.

Run from the target clone. Pass --baseline to print the current absolute paths,
or pass a progress JSON file to print separate adopted, worker and uncertain
inventories. Missing paths are omitted. Errors exit 1 without an inventory.
"""

import argparse
import json
from pathlib import Path
import sys

from adopted_worktrees import git


def registered():
    for record in git(".", "worktree", "list", "--porcelain", "-z").split("\0\0"):
        if not record:
            continue
        fields = dict(field.partition(" ")[::2] for field in record.split("\0") if field)
        path = Path(fields["worktree"]).resolve()
        if "HEAD" in fields and "prunable" not in fields and path.is_dir():
            yield path, fields


def paths(entries):
    return {Path(entry["path"]).resolve() for entry in entries}


def inventory(progress, trees):
    adopted = paths(progress.get("adoptedWorktrees", []))
    workers = paths(progress.get("workerWorktrees", []) + progress.get("worktreesLeft", []))
    baseline = progress.get("initialWorktrees")
    initial = {Path(path).resolve() for path in baseline or []}
    result = {"adoptedWorktrees": [], "worktreesLeft": [], "uncertainWorktrees": []}
    for path, fields in trees:
        if path in adopted:
            key, ownership, reason = "adoptedWorktrees", "adopted", "owner keeps checkout"
        elif path in workers:
            key, ownership, reason = "worktreesLeft", "worker", "registered worker checkout"
        elif baseline is not None and path not in initial:
            key, ownership, reason = "uncertainWorktrees", "uncertain", "no run ownership record"
        else:
            continue
        if ownership != "uncertain":
            try:
                if git(path, "status", "--porcelain", "--untracked-files=all", "--ignore-submodules=none"):
                    reason = f"{ownership} checkout has local changes"
            except ValueError as error:
                reason = f"checkout status unavailable: {error}"
        branch = fields.get("branch")
        result[key].append(dict(path=str(path), ownership=ownership,
                                branch=branch.removeprefix("refs/heads/") if branch else None,
                                commit=fields["HEAD"], reason=reason))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--baseline", action="store_true")
    source.add_argument("progress", nargs="?", type=Path)
    args = parser.parse_args()
    try:
        trees = list(registered())
        result = ([str(path) for path, _ in trees] if args.baseline else
                  inventory(json.loads(args.progress.read_text()), trees))
        print(json.dumps(result))
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
