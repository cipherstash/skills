#!/usr/bin/env python3
"""The local git steps a pull request needs. Changes nothing on GitHub.

Usage, from inside a clone:
  checkout.py remove-clean DIR                  remove a clean linked worktree the caller owns
  checkout.py origin                            the host and repository identified by origin
  checkout.py default-branch                    the branch origin's HEAD names now, and its commit
  checkout.py merge-base [<PR>] [--base BRANCH] [--head COMMIT]
                                                where a pull request, or a local commit, left its base branch
  checkout.py read <PR> --path DIR              a detached worktree at the pull request's head, for reading its code
  checkout.py change <PR> --path DIR            a worktree on the pull request's own head branch, for changing it
  checkout.py delete-branch <PR>                delete the local branch `change` made, once the head branch has it

<PR> is a number or a URL. A number means the repository at the clone's `origin` remote; a URL overrides it. Needs
Git, Python 3.9 or later, and, for a <PR>, an authenticated `gh`.

remove-clean    {path, removed}. Call only for a worktree this run created and no longer needs. Refuses staged,
                unstaged, untracked and ignored files. Leaves local branches in place.
default-branch  {branch, commit}. Asks the remote, since the local origin/HEAD can be unset or old.
merge-base      {mergeBase, base, baseCommit, head}. Fetches the base branch first. With a <PR>, the base and the head
                are the pull request's. Without one, --head defaults to HEAD and --base to the default branch.
read            {path, head, created}. Fetches refs/pull/<n>/head from the pull request's own repository, so a fork's
                pull request works, even after the fork is deleted.
change          {path, head, created, branch, branchCreated, pushRemote, pushBranch, fork, maintainerCanModify}.
                Publish with `git push <pushRemote> HEAD:refs/heads/<pushBranch>`. branch is the local branch: the head
                branch's own name, or fork-pr/<number> for a fork, whose branch can share a name with one of the
                person's own. A local branch that already exists is brought forward to the head, and branchCreated
                is false. One with commits the head lacks is a stop.
delete-branch   {branch, deleted}. Call only for a branch `change` created in this run (branchCreated), after
                removing its worktree. Works out the local branch, the remote and the head branch as `change` does,
                fetches the head branch, and deletes the local branch only when the head branch contains its commit.
                Every name goes to git as an argument, never through a shell, and a name git would refuse as a branch,
                or one starting with `-`, is a stop. A branch the head branch lacks, one checked out in a worktree, or
                a failed fetch is a stop too, and the branch is kept.

The caller chooses --path, and the script assumes nothing about who owns it. When DIR does not exist, the script
creates the worktree and `created` is true. When DIR is already a worktree of this clone in the state asked for, with
no uncommitted changes, the script leaves it as it is, and `created` is false. Any other DIR is a stop. When
another worktree has the head branch checked out, `change` stops and names that worktree. When Git fails after it
made something, such as when a hook fails, the script removes nothing, and the error names the worktree and the local
branch this run created.

For a comparison already pinned by the caller, pass the full commit SHA as --head to read or merge-base with
a PR, and pass --base-commit to merge-base to pin the base too. The caller verifies the pinned head belongs to
the pull request before calling. A commit that cannot be fetched stops the call.

Each fetch goes into a temporary ref under refs/company-skills/fetch/, which the script deletes before it exits. When
it cannot, it names the ref on stderr. A ref left there, such as by a killed run, is safe to delete with
`git update-ref -d <ref>`.

JSON goes to stdout on success. Exits 0 on success, 1 on a stop or a failed call, with the reason on stderr and
nothing on stdout, and 2 on bad usage.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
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
    """The commit `ref` names at `remote`. Fetches into a ref of this call's own and never reads FETCH_HEAD, which
    every fetch in the clone shares, so a run fetching at the same time cannot hand this one its commit."""
    own = f"refs/company-skills/fetch/{os.getpid()}-{secrets.token_hex(8)}"
    try:
        git("fetch", "--quiet", "--no-tags", remote, f"+{ref}:{own}")
        return git("rev-parse", "--verify", own)
    finally:
        if subprocess.run(["git", "update-ref", "-d", own], capture_output=True).returncode:
            print(f"checkout.py: could not delete {own}; it is safe to delete with `git update-ref -d {own}`",
                  file=sys.stderr)


def origin_repo() -> dict:
    repo, _ = origin()
    return {"host": repo.host, "owner": repo.owner, "name": repo.name}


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


def fetch_pinned(remote: str, sha: str) -> str:
    if not re.fullmatch(r"[a-fA-F0-9]{40}", sha):
        raise ValueError("a pinned commit must be a full commit SHA")
    fetched = fetch(remote, sha)
    if fetched != sha.lower():
        raise ValueError(f"pinned commit {sha} resolved to {fetched}")
    return fetched


def merge_base(args: argparse.Namespace) -> dict:
    if args.pr:
        pull, node = read_pull(args.pr)
        remote = remote_for(pull.repo)
        base = args.base or node["base"]["ref"]
        head = read_head(pull, node, args.head)
    else:
        remote = "origin"
        base = args.base or default_branch()["branch"]
        head = git("rev-parse", "--verify", f"{args.head or 'HEAD'}^{{commit}}")
    base_commit = (fetch_pinned(remote, args.base_commit) if args.base_commit
                   else fetch(remote, f"refs/heads/{base}"))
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


def read_head(pull, node: dict, pinned: str | None) -> str:
    return fetch_pinned(remote_for(pull.repo), pinned) if pinned else fetch_head(pull, node)


def worktrees() -> dict[str, str | None]:
    """The path of each worktree of this clone, and the branch checked out there, or None."""
    found, path = {}, ""
    for line in git("worktree", "list", "--porcelain").splitlines():
        if line.startswith("worktree "):
            path = line[len("worktree "):]
            found[path] = None
        elif line.startswith("branch refs/heads/"):
            found[path] = line[len("branch refs/heads/"):]
    return found


def local_commit(branch: str) -> str:
    """The commit a local branch is at, or an empty string when there is no such branch."""
    return subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"],
                          capture_output=True, text=True).stdout.strip()


def add_worktree(path: Path, *args: str, new_branch: str | None = None, forward_to: str | None = None, read_only: bool = False) -> None:
    """Make a worktree at path, where nothing is yet. An error says what was made before it, so that nothing this run
    made looks like someone else's."""
    try:
        if read_only:
            subprocess.run(
                ["git", "-c", "core.hooksPath=/dev/null", "worktree", "add", "--quiet", *args],
                env={**os.environ, "GIT_LFS_SKIP_SMUDGE": "1"}, capture_output=True, text=True, check=True,
            )
        else:
            git("worktree", "add", "--quiet", *args)
        if forward_to:
            git("merge", "--quiet", "--ff-only", forward_to, cwd=str(path))
    except (ValueError, subprocess.CalledProcessError) as exc:
        error = (exc.stderr.strip() or str(exc)) if isinstance(exc, subprocess.CalledProcessError) else str(exc)
        made = [f"the worktree {path}"] if os.path.lexists(path) else []
        if new_branch and local_commit(new_branch):
            made.append(f"the local branch {new_branch}")
        if not made:
            raise ValueError(error) from exc
        raise ValueError(f"{error}\nThis run created {' and '.join(made)} before that failure, and removed nothing") from exc


def existing_worktree(path: Path, head: str, branch: str | None) -> bool:
    """False when nothing is at path. True when it is a worktree of this clone, clean, at head, and on branch when
    one is named, or else detached. Anything else raises. Looking changes nothing."""
    if not os.path.lexists(path):
        return False
    if path.resolve() not in [Path(entry).resolve() for entry in worktrees()]:
        raise ValueError(f"{path} exists and is not a worktree of this clone; choose a path that does not exist")
    at = git("rev-parse", "HEAD", cwd=str(path))
    on = git("rev-parse", "--abbrev-ref", "HEAD", cwd=str(path))
    changes = git("--no-optional-locks", "status", "--porcelain", cwd=str(path))
    if at != head or changes or on != (branch or "HEAD"):
        raise ValueError(f"{path} is already a worktree, on {'no branch' if on == 'HEAD' else on} at {at}"
                         f"{' with uncommitted changes' if changes else ''}, not a clean one "
                         f"{f'on {branch}' if branch else 'with no branch'} at {head}. It was left as it is")
    return True


def remove_clean(args: argparse.Namespace) -> dict:
    path = args.path.resolve(strict=True)
    linked = list(worktrees())[1:]  # The first entry is the main worktree or bare repository.
    if path not in (Path(entry).resolve() for entry in linked):
        raise ValueError(f"{path} is not a linked worktree of this clone")
    changes = git("--no-optional-locks", "status", "--porcelain", "--ignored", "--untracked-files=all",
                  "--ignore-submodules=none", cwd=str(path))
    if changes:
        raise ValueError(f"left worktree {path} in place:\n{changes}")
    git("worktree", "remove", "--", str(path))
    return {"path": str(path), "removed": True}


def read(args: argparse.Namespace) -> dict:
    pull, node = read_pull(args.pr)
    head = read_head(pull, node, args.head)
    exists = existing_worktree(args.path, head, None)
    if not exists:
        add_worktree(args.path, "--detach", str(args.path), head, read_only=True)
    return {"path": str(args.path), "head": head, "created": not exists}


def head_branch(pull, node: dict, doing: str) -> tuple[str, str, str, bool]:
    """The pull request's local branch, the remote and the name of its head branch there, and whether it is a fork."""
    name = node["head"]["ref"]
    full_name = (node["head"].get("repo") or {}).get("full_name")
    if not full_name:
        raise ValueError(f"the fork this pull request came from was deleted, so there is no head branch to {doing}")
    head_repo = Repo(pull.repo.host, *full_name.split("/"))
    fork = not head_repo.same(pull.repo)
    return (f"fork-pr/{pull.number}" if fork else name), remote_for(head_repo), name, fork


def check_branch_name(name: str) -> None:
    """Stop on a name that git would read as an option or refuse as a branch."""
    if name.startswith("-") or subprocess.run(["git", "check-ref-format", f"refs/heads/{name}"],
                                              capture_output=True).returncode:
        raise ValueError(f"{name!r} is not a usable branch name")


def change(args: argparse.Namespace) -> dict:
    pull, node = read_pull(args.pr)
    head = node["head"]["sha"]
    branch, remote, name, fork = head_branch(pull, node, "change")
    fetched = fetch(remote, f"refs/heads/{name}")
    if fetched != head:
        raise ValueError(f"the head branch moved while it was fetched: GitHub said {head}, the fetch got {fetched}. "
                         "Run this again")
    exists, branch_created = existing_worktree(args.path, head, branch), False
    if not exists:
        held = next((path for path, on in worktrees().items() if on == branch), None)
        if held:
            raise ValueError(f"the worktree {held} has the branch {branch} checked out. It was left as it is")
        local = local_commit(branch)
        if not local:
            add_worktree(args.path, "--no-track", "-b", branch, str(args.path), head, new_branch=branch)
            branch_created = True
        elif not is_ancestor(local, head):
            commits = git("log", "--oneline", f"{head}..{local}")
            raise ValueError(f"the local branch {branch} has commits the pull request lacks. It was left as it is:\n"
                             f"{commits}")
        else:
            add_worktree(args.path, str(args.path), branch, forward_to=head)
    return {"path": str(args.path), "head": head, "created": not exists, "branch": branch,
            "branchCreated": branch_created, "pushRemote": remote, "pushBranch": name, "fork": fork,
            "maintainerCanModify": bool(node.get("maintainer_can_modify"))}


def delete_branch(args: argparse.Namespace) -> dict:
    pull, node = read_pull(args.pr)
    branch, remote, name, _ = head_branch(pull, node, "check")
    for each in (branch, name):
        check_branch_name(each)
    if remote.startswith("-"):
        raise ValueError(f"{remote!r} is not a usable remote")
    local = local_commit(branch)
    if not local:
        raise ValueError(f"there is no local branch {branch}")
    held = next((path for path, on in worktrees().items() if on == branch), None)
    if held:
        raise ValueError(f"the worktree {held} has the branch {branch} checked out. It was kept")
    published = fetch(remote, f"refs/heads/{name}")
    if not is_ancestor(local, published):
        commits = git("log", "--oneline", f"{published}..{local}")
        raise ValueError(f"the head branch lacks commits of the local branch {branch}. It was kept:\n{commits}")
    # Delete only if the branch is still at the commit checked, so one moved during the fetch is kept.
    try:
        git("update-ref", "-d", f"refs/heads/{branch}", local)
    except ValueError as exc:
        raise ValueError(f"the local branch {branch} moved during the check. It was kept: {exc}") from exc
    return {"branch": branch, "deleted": True}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="checkout.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("origin").set_defaults(run=lambda _: origin_repo())
    sub.add_parser("default-branch").set_defaults(run=lambda _: default_branch())
    remove = sub.add_parser("remove-clean")
    remove.add_argument("path", type=Path, metavar="DIR")
    remove.set_defaults(run=remove_clean)
    base = sub.add_parser("merge-base")
    base.add_argument("pr", nargs="?", metavar="PR")
    base.add_argument("--base")
    base.add_argument("--head")
    base.add_argument("--base-commit")
    base.set_defaults(run=merge_base)
    delete = sub.add_parser("delete-branch")
    delete.add_argument("pr", metavar="PR")
    delete.set_defaults(run=delete_branch)
    for name, run in (("read", read), ("change", change)):
        command = sub.add_parser(name)
        command.add_argument("pr", metavar="PR")
        command.add_argument("--path", required=True, type=lambda text: Path(os.path.abspath(text)))
        if name == "read":
            command.add_argument("--head")
        command.set_defaults(run=run)
    args = parser.parse_args(argv)
    if args.command == "merge-base" and args.base_commit and not args.pr:
        parser.error("--base-commit requires a pull request")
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
