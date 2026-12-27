#!/usr/bin/env python3
"""Git worktree reconciliation. Requires Python 3 and Git.

Run from the target clone. Pass --baseline to print the current absolute paths,
or pass a progress JSON file to print separate adopted, worker and uncertain
inventories without writing. Pass --record-worker PATH immediately after
creating a linked worktree to record its identity. Errors exit 1.
"""

import argparse
import json
from pathlib import Path
import sys
from uuid import uuid4

from adopted_worktrees import git


def registered():
    for record in git(".", "worktree", "list", "--porcelain", "-z").split("\0\0"):
        if not record:
            continue
        fields = dict(field.partition(" ")[::2] for field in record.split("\0") if field)
        path = Path(fields["worktree"]).resolve()
        if "HEAD" in fields and "prunable" not in fields and path.is_dir():
            yield path, fields


def identity_file(path):
    admin = Path(git(path, "rev-parse", "--absolute-git-dir"))
    common = Path(git(path, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    if admin == common:
        raise ValueError(f"{path}: expected a linked worktree")
    return admin / "company-skills-worker-id"


def record_worker(path, trees):
    path = path.resolve()
    if path not in {registered_path for registered_path, _ in trees}:
        raise ValueError(f"{path}: worktree is not registered in the target clone")
    marker = identity_file(path)
    try:
        with marker.open("x") as handle:
            handle.write(str(uuid4()))
    except FileExistsError:
        pass
    return {"path": str(path), "identity": marker.read_text()}


def matches_worker(path, identity):
    if not identity:
        return False
    try:
        return identity_file(path).read_text() == identity
    except (OSError, ValueError):
        return False


def inventory(progress, trees):
    adopted = {Path(entry["path"]).resolve() for entry in progress.get("adoptedWorktrees", [])}
    workers = {}
    baseline = progress.get("initialWorktrees")
    initial = {Path(path).resolve() for path in baseline or []}
    result = {"adoptedWorktrees": [], "worktreesLeft": [], "uncertainWorktrees": []}

    def unverified(path, reason):
        result["uncertainWorktrees"].append(dict(path=path, ownership="uncertain",
                                                 branch=None, commit=None, reason=reason))

    for key in ("worktreesLeft", "workerWorktrees"):
        for entry in progress.get(key, []):
            if entry.get("path"):
                workers[Path(entry["path"]).resolve()] = entry.get("identity")
            else:
                unverified(None, f"{key} record has no path")

    hosted = {Path(receipt["path"]).resolve()
              for receipt in progress.get("hostedBuilds", {}).values() if receipt.get("path")}
    registered_paths = {path for path, _ in trees}
    for path, fields in trees:
        if path in adopted:
            key, ownership, reason = "adoptedWorktrees", "adopted", "owner keeps checkout"
        elif path in workers and matches_worker(path, workers[path]):
            key, ownership, reason = "worktreesLeft", "worker", "registered worker checkout"
            identity = workers[path]
        elif path in workers or path in hosted:
            key, ownership, reason = "uncertainWorktrees", "uncertain", "worker identity unverified"
        elif baseline is not None and path not in initial:
            key, ownership, reason = "uncertainWorktrees", "uncertain", "no run ownership record"
        else:
            continue
        if ownership != "uncertain":
            try:
                if git(path, "--no-optional-locks", "status", "--porcelain", "--untracked-files=all", "--ignore-submodules=none"):
                    reason = f"{ownership} checkout has local changes"
            except ValueError as error:
                reason = f"checkout status unavailable: {error}"
        branch = fields.get("branch")
        result[key].append(dict(path=str(path), ownership=ownership,
                                branch=branch.removeprefix("refs/heads/") if branch else None,
                                commit=fields["HEAD"], reason=reason))
        if ownership == "worker":
            result[key][-1]["identity"] = identity
    for path in sorted(hosted - registered_paths):
        unverified(str(path), "hosted receipt is not registered in the target clone")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--baseline", action="store_true")
    source.add_argument("--record-worker", type=Path)
    source.add_argument("progress", nargs="?", type=Path)
    args = parser.parse_args()
    try:
        trees = list(registered())
        if args.baseline:
            result = [str(path) for path, _ in trees]
        elif args.record_worker:
            result = record_worker(args.record_worker, trees)
        else:
            result = inventory(json.loads(args.progress.read_text()), trees)
        print(json.dumps(result))
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
