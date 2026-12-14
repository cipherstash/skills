#!/usr/bin/env python3
"""Check or update explicitly assigned ticket worktrees. Requires Python 3 and Git.

Usage: adopted_worktrees.py check|restore PROGRESS_FILE (from the target clone)
adoptedWorktrees is a list of {ticket, path, branch, expected}, plus published
for restore. expected is the pinned starting commit, or the verified pre-rebase
head for Stack. published is the commit read back from origin. All are full OIDs.
check writes nothing. restore preflights the entire set, then moves clean
assigned checkouts from expected to published. Both print checked assignments;
a failure exits 1 with a diagnostic. Re-run restore after an interruption.
"""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def git(path, *args):
    result = subprocess.run(["git", "-C", str(path), *args], capture_output=True)
    if result.returncode:
        raise ValueError(f"{path}: {os.fsdecode(result.stderr).strip() or args[0] + ' failed'}")
    return os.fsdecode(result.stdout).rstrip("\n")


def worktrees():
    records = git(".", "worktree", "list", "--porcelain", "-z").split("\0\0")
    trees = {}
    for record in filter(None, records):
        fields = dict(field.partition(" ")[::2] for field in record.split("\0") if field)
        trees[Path(fields["worktree"]).resolve()] = fields.get("branch")
    return trees


def inspect(entry, restore, trees):
    path = Path(entry["path"]).resolve(strict=True)
    branch = entry["branch"]
    ref = f"refs/heads/{branch}"
    expected = entry["expected"]
    published = entry["published"] if restore else expected
    if path not in trees or path == next(iter(trees)):
        raise ValueError(f"{path}: expected a linked worktree of this clone")
    git(path, "check-ref-format", "--branch", branch)
    for oid in (expected, published):
        if not re.fullmatch(r"[a-f0-9]{40}(?:[a-f0-9]{24})?", oid):
            raise ValueError(f"{path}: expected a full commit ID, got {oid}")
        git(path, "cat-file", "-e", f"{oid}^{{commit}}")
    head = git(path, "rev-parse", "HEAD")
    tip = git(path, "rev-parse", "--verify", ref)
    status = git(path, "status", "--porcelain", "--untracked-files=all", "--ignore-submodules=none")
    gitdir = Path(git(path, "rev-parse", "--absolute-git-dir"))
    operations = ("rebase-merge", "rebase-apply", "MERGE_HEAD", "CHERRY_PICK_HEAD",
                  "REVERT_HEAD", "sequencer", "BISECT_START")
    operation = next((name for name in operations if (gitdir / name).exists()), None)
    attached = trees[path] == ref
    # restore may have stopped between switching to published and reattaching.
    recovering = restore and trees[path] is None and head == published and ref not in trees.values()
    if (status or operation or not (attached or recovering) or head not in (expected, published)
            or tip not in (expected, published)):
        raise ValueError(f"{path} ({branch}): expected {expected}, HEAD {head}, branch tip {tip}, "
                         f"checked out {trees[path]}, operation {operation}, status {status or 'clean'}")
    return path, attached, head, tip


def run(mode, progress):
    assignments = progress.get("adoptedWorktrees", [])
    planned = set(progress["layout"]["line"])
    trees = worktrees()
    tickets, paths, branches = set(), set(), set()
    restore = mode == "restore"
    for entry in assignments:
        ticket, branch = entry["ticket"], entry["branch"]
        protected = {progress["plan"]["defaultBranch"], (progress.get("feature") or {}).get("branch")}
        if branch in protected:
            raise ValueError(f"{entry['path']}: {branch} is the default or feature branch")
        path, _, _, _ = inspect(entry, restore, trees)
        if ticket not in planned or ticket in tickets or path in paths or branch in branches:
            raise ValueError(f"{path} ({branch}): unplanned or duplicate assignment for ticket {ticket}")
        tickets.add(ticket)
        paths.add(path)
        branches.add(branch)
    if restore:
        for entry in assignments:
            path, attached, head, tip = inspect(entry, True, worktrees())
            branch = entry["branch"]
            new = entry["published"]
            if attached and head == new:
                continue
            if attached:
                git(path, "switch", "--no-overwrite-ignore", "--detach", new)
            if tip != new:
                git(path, "update-ref", f"refs/heads/{branch}", new, entry["expected"])
            git(path, "switch", "--no-overwrite-ignore", "--no-guess", branch)
    return [{**entry, "path": str(Path(entry["path"]).resolve())} for entry in assignments]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("check", "restore"))
    parser.add_argument("progress", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.mode, json.loads(args.progress.read_text()))))
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(f"adopted worktrees: {error}")
