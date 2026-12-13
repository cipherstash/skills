#!/usr/bin/env python3
"""The local git steps a pull request needs. Changes nothing on GitHub, and no worktree it did not create.

Usage, from inside a clone:
  checkout.py default-branch                    the branch origin's HEAD names now, and its commit
  checkout.py merge-base [<PR>] [--base BRANCH] [--head COMMIT]
                                                where a pull request, or a local commit, left its base branch
  checkout.py read <PR> --path DIR              a detached worktree at the pull request's head, for reading its code
  checkout.py change <PR> --path DIR            a worktree on the pull request's own head branch, for changing it

<PR> is a number or a URL. A number means the repository at the clone's `origin` remote; a URL overrides it. Needs
Git, Python 3.9 or later, and, for a <PR>, an authenticated `gh`.

default-branch  {branch, commit}. Asks the remote, since the local origin/HEAD can be unset or old.
merge-base      {mergeBase, base, baseCommit, head}. Fetches the base branch first. With a <PR>, the base and the head
                are the pull request's. Without one, --head defaults to HEAD and --base to the default branch.
read            {path, head, created}. Fetches refs/pull/<n>/head from the pull request's own repository, so a fork's
                pull request works, even after the fork is deleted.
change          {path, head, created, branch, pushRemote, pushBranch, fork, maintainerCanModify}. Publish with
                `git push <pushRemote> HEAD:refs/heads/<pushBranch>`. branch is the local branch: the head branch's own
                name, or <owner>/<name> for a fork, so that it never takes the name of a local branch. A local branch
                that already exists is brought forward to the head. One with commits the head lacks is a stop.

The caller chooses --path, and the script assumes nothing about who owns it. When DIR does not exist, the script
creates the worktree and `created` is true. When DIR is already a worktree of this clone in the state asked for, with
no uncommitted changes, the script leaves it as it is, and `created` is false. Any other DIR is a stop. When
another worktree has the head branch checked out, `change` stops and Git's message names that worktree.

JSON goes to stdout on success. Exits 0 on success, 1 on a stop or a failed call, with the reason on stderr and
nothing on stdout, and 2 on bad usage.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # The installed plugin's directory is not this script's to write in.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _github import GhError, Repo, git, origin, read_pull  # noqa: E402


def remote_for(repo: Repo) -> str:
    """Where git reaches a repository: `origin` when that is it, or a URL of the kind origin uses."""
    try:
        at_origin, url = origin()
    except GhError:
        at_origin, url = None, ""
    if at_origin and repo.same(at_origin):
        return "origin"
    if at_origin and repo.host == at_origin.host and not url.startswith(("http://", "https://")):
        # Keep an SSH remote's user, alias and port.
        prefix = url[:url.rindex(f"{at_origin.owner}/{at_origin.name}")]
        return f"{prefix}{repo.owner}/{repo.name}.git"
    return f"https://{repo.host}/{repo.owner}/{repo.name}.git"


def fetch(remote: str, ref: str) -> str:
    git("fetch", "--quiet", "--no-tags", remote, ref)
    return git("rev-parse", "FETCH_HEAD")


def default_branch() -> dict:
    branch = commit = None
    for line in git("ls-remote", "--symref", "origin", "HEAD").splitlines():
        value, _, name = line.partition("\t")
        if name == "HEAD" and value.startswith("ref: refs/heads/"):
            branch = value[len("ref: refs/heads/"):]
        elif name == "HEAD":
            commit = value
    if not branch or not commit:
        raise ValueError("origin's HEAD names no branch with a commit")
    return {"branch": branch, "commit": commit}


def is_ancestor(old: str, new: str) -> bool:
    return subprocess.run(["git", "merge-base", "--is-ancestor", old, new], capture_output=True).returncode == 0


def merge_base(args: argparse.Namespace) -> dict:
    if args.pr:
        pull, node = read_pull(args.pr)
        remote = remote_for(pull.repo)
        base = args.base or node["base"]["ref"]
        head = fetch_head(pull, node)
    else:
        remote = "origin"
        base = args.base or default_branch()["branch"]
        head = git("rev-parse", "--verify", f"{args.head or 'HEAD'}^{{commit}}")
    base_commit = fetch(remote, f"refs/heads/{base}")
    result = subprocess.run(["git", "merge-base", base_commit, head], capture_output=True, text=True)
    if result.returncode:
        raise ValueError(result.stderr.strip()
                         or f"{head} and {base} share no commit here; a shallow clone can lack it")
    return {"mergeBase": result.stdout.strip(), "base": base, "baseCommit": base_commit, "head": head}


def fetch_head(pull, node: dict) -> str:
    """The pull request's head commit, fetched from its own repository."""
    head = node["head"]["sha"]
    fetched = fetch(remote_for(pull.repo), f"refs/pull/{pull.number}/head")
    if fetched != head:
        raise ValueError(f"the pull request moved while it was fetched: GitHub said {head}, the fetch got {fetched}. "
                         "Run this again")
    return head


def existing_worktree(path: Path, head: str, branch: str | None) -> bool:
    """False when nothing is at path. True when it is a worktree of this clone, clean, at head, and on branch when
    one is named. Anything else raises. Looking changes nothing."""
    if not os.path.lexists(path):
        return False
    listed = [line[len("worktree "):] for line in git("worktree", "list", "--porcelain").splitlines()
              if line.startswith("worktree ")]
    if path.resolve() not in [Path(entry).resolve() for entry in listed]:
        raise ValueError(f"{path} exists and is not a worktree of this clone; choose a path that does not exist")
    at = git("rev-parse", "HEAD", cwd=str(path))
    on = git("rev-parse", "--abbrev-ref", "HEAD", cwd=str(path))
    changes = git("--no-optional-locks", "status", "--porcelain", cwd=str(path))
    if at != head or changes or (branch and on != branch):
        raise ValueError(f"{path} is already a worktree, on {'no branch' if on == 'HEAD' else on} at {at}"
                         f"{' with uncommitted changes' if changes else ''}, not a clean one "
                         f"{f'on {branch} ' if branch else ''}at {head}. It was left as it is")
    return True


def read(args: argparse.Namespace) -> dict:
    pull, node = read_pull(args.pr)
    head = fetch_head(pull, node)
    exists = existing_worktree(args.path, head, None)
    if not exists:
        git("worktree", "add", "--quiet", "--detach", str(args.path), head)
    return {"path": str(args.path), "head": head, "created": not exists}


def change(args: argparse.Namespace) -> dict:
    pull, node = read_pull(args.pr)
    head, name = node["head"]["sha"], node["head"]["ref"]
    full_name = (node["head"].get("repo") or {}).get("full_name")
    if not full_name:
        raise ValueError("the fork this pull request came from was deleted, so there is no head branch to change")
    head_repo = Repo(pull.repo.host, *full_name.split("/"))
    fork = not head_repo.same(pull.repo)
    branch = f"{head_repo.owner}/{name}" if fork else name
    remote = remote_for(head_repo)
    fetched = fetch(remote, f"refs/heads/{name}")
    if fetched != head:
        raise ValueError(f"the head branch moved while it was fetched: GitHub said {head}, the fetch got {fetched}. "
                         "Run this again")
    exists = existing_worktree(args.path, head, branch)
    if not exists:
        local = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"],
                               capture_output=True, text=True).stdout.strip()
        if not local:
            git("worktree", "add", "--quiet", "--no-track", "-b", branch, str(args.path), head)
        elif not is_ancestor(local, head):
            commits = git("log", "--oneline", f"{head}..{local}")
            raise ValueError(f"the local branch {branch} has commits the pull request lacks. It was left as it is:\n"
                             f"{commits}")
        else:
            # Git refuses this when another worktree has the branch, and names that worktree.
            git("worktree", "add", "--quiet", str(args.path), branch)
            git("merge", "--quiet", "--ff-only", head, cwd=str(args.path))
    return {"path": str(args.path), "head": head, "created": not exists, "branch": branch, "pushRemote": remote,
            "pushBranch": name, "fork": fork, "maintainerCanModify": bool(node.get("maintainer_can_modify"))}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="checkout.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("default-branch").set_defaults(run=lambda _: default_branch())
    base = sub.add_parser("merge-base")
    base.add_argument("pr", nargs="?", metavar="PR")
    base.add_argument("--base")
    base.add_argument("--head")
    base.set_defaults(run=merge_base)
    for name, run in (("read", read), ("change", change)):
        command = sub.add_parser(name)
        command.add_argument("pr", metavar="PR")
        command.add_argument("--path", required=True, type=lambda text: Path(os.path.abspath(text)))
        command.set_defaults(run=run)
    args = parser.parse_args(argv)
    if args.command == "merge-base" and args.pr and args.head:
        parser.error("--head goes with a local commit; a pull request has its own head")
    os.environ["GIT_TERMINAL_PROMPT"] = "0"  # Nobody is there to answer.
    try:
        result = args.run(args)
    except (GhError, ValueError, KeyError, TypeError, OSError) as exc:
        print(f"checkout.py {args.command}: {exc}", file=sys.stderr)
        return 1
    json.dump(result, sys.stdout, indent=2)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
