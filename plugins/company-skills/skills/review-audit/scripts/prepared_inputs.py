#!/usr/bin/env python3
"""Check a caller's prepared audit inputs against the pull request's current head. Reads only local files and Git.

Usage:
  prepared_inputs.py check <PR> --snapshot FILE --tree DIR --merge-base SHA --base-commit SHA --pr-head SHA
                           [--permissions]

<PR> is the pull request's number or URL, in any form using-github's scripts accept. The caller supplies:
  --snapshot     the JSON that using-github's `read.py feedback <PR>` printed, saved to a file
  --tree         a checkout of the head, such as `checkout.py read <PR> --head <sha> --path DIR` made
  --merge-base   the mergeBase that `checkout.py merge-base <PR> --head <sha>` printed
  --base-commit  the baseCommit, the base branch's tip, that the same command printed
  --pr-head      the pull request's current head, read from GitHub just before this check
  --permissions  require a snapshot fetched with --permissions (its authors and unverified fields)

The inputs are accepted when the snapshot is for <PR> (the same number and, for a URL, the same host, owner and
repository, ignoring case); its pr.headRefOid, the tree's HEAD and --pr-head are the same
commit; the tree is detached, with no staged, unstaged, untracked or ignored files; and the merge base is an ancestor
of that commit and of the base commit. The check changes nothing and needs Git and Python 3.9 or later.

On success prints {pr, head, fetchedAt, tree, mergeBase, baseCommit} as JSON and exits 0. On a mismatch or an unreadable input
it prints nothing to stdout, names the reason on stderr, with both commits when two commits differ, and exits 1.
Bad usage, such as a --pr-head, --merge-base or --base-commit that is not a full SHA, exits 2.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

FULL_SHA = re.compile(r"^[0-9a-f]{40}$")
# The pull request URL forms using-github's _github.URL_RE accepts, such as .../pull/42/files or ...#discussion_r1.
PR_URL = re.compile(r"^https?://(?P<host>[^/]+)/(?P<owner>[^/]+)/(?P<name>[^/]+)/pull/(?P<number>\d+)(?=[/?#]|$)")


class Stop(Exception):
    """A prepared input that does not match; the audit stops with this reason."""


def full_sha(value: str) -> str:
    if not FULL_SHA.match(value):
        raise argparse.ArgumentTypeError(f"{value!r} is not a full 40-character commit SHA")
    return value


def git(tree: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "--no-optional-locks", "-C", str(tree), *args], capture_output=True, text=True)


def same_pr(requested: str, pr: dict) -> bool:
    if requested.isdigit():
        return int(requested) == pr.get("number")
    asked, found = PR_URL.match(requested), PR_URL.match(str(pr.get("url", "")))
    if not asked or not found or int(asked["number"]) != pr.get("number"):
        return False
    return all(asked[part].lower() == found[part].lower() for part in ("host", "owner", "name", "number"))


def read_snapshot(path: Path, requested: str, permissions: bool) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        pr = data["pr"]
        head = pr["headRefOid"]
        fetched_at = data["fetchedAt"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise Stop(f"cannot read the feedback snapshot {path}: {error}") from error
    if not same_pr(requested, pr):
        raise Stop(f"the feedback snapshot is for {pr.get('url') or pr.get('number')}, not {requested}")
    if not isinstance(head, str) or not FULL_SHA.match(head):
        raise Stop(f"the feedback snapshot {path} has no full head commit: {head!r}")
    if permissions and not ("authors" in data and "unverified" in data):
        raise Stop("the feedback snapshot has no author permissions: fetch it with read.py feedback --permissions")
    return {"pr": pr.get("url") or requested, "head": head, "fetchedAt": fetched_at}


def check_tree(tree: Path, head: str, merge_base: str, base_commit: str) -> None:
    if not tree.is_dir():
        raise Stop(f"the checkout {tree} does not exist")
    found = git(tree, "rev-parse", "--verify", "HEAD")
    if found.returncode != 0:
        raise Stop(f"cannot read HEAD in the checkout {tree}: {found.stderr.strip()}")
    observed = found.stdout.strip()
    if observed != head:
        raise Stop(f"the checkout {tree} is at {observed}, but the feedback snapshot's head is {head}")
    if git(tree, "symbolic-ref", "-q", "HEAD").returncode == 0:
        raise Stop(f"the checkout {tree} is on a branch; it must be detached at {head}")
    status = git(tree, "status", "--porcelain", "--ignored", "--untracked-files=all", "--ignore-submodules=none")
    if status.returncode != 0 or status.stdout.strip():
        raise Stop(f"the checkout {tree} has uncommitted, untracked or ignored files, or its status failed")
    if git(tree, "merge-base", "--is-ancestor", merge_base, head).returncode != 0:
        raise Stop(f"the merge base {merge_base} is not an ancestor of the head {head}")
    if git(tree, "merge-base", "--is-ancestor", merge_base, base_commit).returncode != 0:
        raise Stop(f"the merge base {merge_base} is not an ancestor of the base commit {base_commit}")


def check(args: argparse.Namespace) -> dict:
    snapshot = read_snapshot(Path(args.snapshot), args.pr, args.permissions)
    head = snapshot["head"]
    if args.pr_head != head:
        raise Stop(f"the pull request's current head is {args.pr_head}, but the feedback snapshot's head is {head}")
    tree = Path(args.tree).resolve()
    check_tree(tree, head, args.merge_base, args.base_commit)
    return {**snapshot, "tree": str(tree), "mergeBase": args.merge_base, "baseCommit": args.base_commit}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("check")
    run.add_argument("pr")
    run.add_argument("--snapshot", required=True)
    run.add_argument("--tree", required=True)
    run.add_argument("--merge-base", required=True, type=full_sha)
    run.add_argument("--base-commit", required=True, type=full_sha)
    run.add_argument("--pr-head", required=True, type=full_sha)
    run.add_argument("--permissions", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = check(args)
    except Stop as stop:
        print(f"prepared_inputs.py: {stop}", file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
