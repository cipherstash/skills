#!/usr/bin/env python3
"""Check local clone identity and push access for an open pull request.

Pass a pull request number or URL. Prints JSON with result and all facts read.
Exits 0 on success, 1 on a named stop, or 2 on bad usage.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
from _github import URL_RE, GhError, Repo, get, origin, read_pull


class Stop(Exception):
    def __init__(self, result: str, reason: str):
        super().__init__(reason)
        self.result = result
        self.reason = reason


def full_name(repo: Repo) -> str:
    return f"{repo.owner}/{repo.name}"


def repo_of(host: str, node: dict | None) -> Repo | None:
    if not isinstance(node, dict) or "/" not in str(node.get("full_name", "")):
        return None
    owner, _, name = node["full_name"].partition("/")
    return Repo(host, owner, name)


def can_push(repo: Repo, node: dict) -> bool:
    permissions = node.get("permissions")
    if not isinstance(permissions, dict) or "push" not in permissions:
        raise Stop("pushAccessUnknown", f"GitHub gave no permissions for {full_name(repo)}, so whether this account "
                                        "can push to the head branch is not known")
    return permissions["push"] is True


def check(target: str, found: dict) -> None:
    """Fill in `found` as each check passes. Raise Stop at the first that fails."""
    try:
        root = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    except OSError as exc:
        raise Stop("notAClone", f"git cannot run here: {exc}") from exc
    if root.returncode != 0:
        try:
            directory = str(Path.cwd().resolve())
        except OSError:
            directory = "the current directory"
        raise Stop("notAClone", f"{directory} is not in a Git working tree; run this from a clone of the "
                                "pull request's repository")
    try:
        clone = origin()[0]
    except GhError as exc:
        raise Stop("repositoryUnresolved", "`origin` names no GitHub host and repository, and the run needs it even "
                                           "with a pull request URL, to check that this clone is the pull request's "
                                           "repository or its head repository; run this from such a clone") from exc
    found["clone"] = {"root": root.stdout.strip(), "host": clone.host, "repository": full_name(clone)}

    try:
        pull, node = read_pull(target)
    except GhError as exc:
        raise Stop("pullUnreadable", f"the pull request could not be read: {exc}") from exc
    host = pull.repo.host
    merged = bool(node.get("merged") or node.get("merged_at"))
    state = "merged" if merged else str(node.get("state"))
    found["pull"] = {"host": host, "owner": pull.repo.owner, "name": pull.repo.name, "number": pull.number,
                     "url": node["html_url"], "state": state, "draft": bool(node.get("draft"))}
    base = repo_of(host, node["base"].get("repo")) or pull.repo
    head = repo_of(host, node["head"].get("repo"))
    found["base"] = {"repository": full_name(base), "ref": node["base"].get("ref"), "sha": node["base"].get("sha")}
    found["head"] = {"repository": full_name(head) if head else None, "ref": node["head"].get("ref"),
                     "sha": node["head"].get("sha")}
    fork = head is not None and not head.same(base)
    found["fork"] = fork
    found["maintainerCanModify"] = node.get("maintainer_can_modify") is True

    if merged:
        raise Stop("merged", f"{node['html_url']} is merged, not open")
    if node.get("state") != "open":
        raise Stop("closed", f"{node['html_url']} is {state}, not open")
    if head is None:
        raise Stop("headGone", f"the head repository of {node['html_url']} is gone")
    try:
        head_node = get(host, head.path)
    except GhError as exc:
        raise Stop("headGone", f"the head repository {full_name(head)} cannot be read: {exc}") from exc
    if not (clone.same(base) or clone.same(head)):
        raise Stop("wrongClone", f"this clone is {clone.host}/{full_name(clone)}, which is neither the pull request's "
                                 f"repository {host}/{full_name(base)} nor its head repository {host}/{full_name(head)}")

    if can_push(head, head_node):
        found["pushAccess"] = "write"
        return
    if not fork:
        raise Stop("noPushAccess", f"this account has no write access to {full_name(head)}, the head repository")
    if not found["maintainerCanModify"]:
        raise Stop("noPushAccess", f"this account has no write access to the fork {full_name(head)}, and the pull "
                                   "request's maintainer_can_modify is false")
    try:
        base_node = get(host, base.path)
    except GhError as exc:
        raise Stop("pushAccessUnknown", f"the base repository {full_name(base)} cannot be read: {exc}") from exc
    if not can_push(base, base_node):
        raise Stop("noPushAccess", f"the fork's maintainer_can_modify is true, but this account has no write access to "
                                   f"{full_name(base)}, the base repository, so it cannot push to {full_name(head)}")
    found["pushAccess"] = "maintainerCanModify"


def pr_arg(value: str) -> str:
    if not (URL_RE.match(value) or (value.isascii() and value.isdigit())):
        raise argparse.ArgumentTypeError("a pull request is a number or a pull request URL")
    return value


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pr", type=pr_arg)
    args = parser.parse_args()
    found: dict = {}
    try:
        check(args.pr, found)
    except Stop as stop:
        print(json.dumps(dict(result=stop.result, reason=stop.reason, **found)))
        return 1
    print(json.dumps(dict(result="ready", **found)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
