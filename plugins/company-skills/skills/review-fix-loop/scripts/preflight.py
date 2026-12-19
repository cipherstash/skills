#!/usr/bin/env python3
"""Check that review-fix-loop can work on one pull request, and set up its run directory. One command, before round 1.

Usage, from inside the clone the run works in:
  preflight.py <PR> [--run RUN_ID]

<PR> is a number or a URL. A number means the repository at the clone's `origin` remote; a URL names its own.
`origin` must name a host and repository either way, since the clone has to be the pull request's repository or its
head repository.
--run takes the run id to use, of letters, digits, `.`, `_` and `-`. Without it the script makes a fresh one.
Needs Git, Python 3.9 or later, an authenticated `gh`, and using-github's scripts beside this skill.

It checks, in this order, and stops at the first that fails:
  1. the working directory is in a Git working tree;
  2. `origin` names a host and repository;
  3. the pull request can be read over REST, once more after a temporary failure;
  4. it is open, not closed or merged;
  5. its head repository still exists and can be read;
  6. the clone is the pull request's repository or its head repository;
  7. this account can push to the head branch: it has write access to the head repository, or the pull request
     comes from a fork, `maintainer_can_modify` is true, and it has write access to the base repository.
Then it creates .scratch/review-fix-loop/ with `*` in its .gitignore, and the run directory
.scratch/review-fix-loop/pr-<number>/<run id>/ with run-log.md, which holds the pull request's URL and the start time.
It sends GitHub only GET requests, and writes nothing in the clone before every check has passed.

Output: one JSON object on stdout, whether it is ready or stopped. Its `result` is one of:
  ready                 every check passed and the run directory exists
  notAClone             the working directory is not in a Git working tree; `reason` names it
  repositoryUnresolved  `origin` names no host and repository, which the run needs even with a pull request URL
  pullUnreadable        the pull request could not be read; `reason` has gh's error
  closed                the pull request is closed and not merged
  merged                the pull request is merged
  headGone              its head repository is gone or cannot be read
  wrongClone            the clone is neither the pull request's repository nor its head repository; names both
  noPushAccess          this account cannot push to the head branch; `reason` says which access is missing
  pushAccessUnknown     GitHub gave no permissions for a repository the push check needs
  runExists             the run directory for that run id already exists; it is left as it is
  runDirUnwritable      the run directory could not be made; `reason` has the error
A stop has `reason`, one sentence for the run report, `runId`, `startedAt`, and every other field below that it
had found by then.

Fields:
  pull                {host, owner, name, number, url, state, draft}, as GitHub names it now
  clone               {root, host, repository}: the working tree's root, and `origin`'s host and owner/name
  head, base          {repository, ref, sha}: owner/name, branch and commit, as the pull request records them
  fork                true when the head repository is not the base repository
  maintainerCanModify the pull request's `maintainer_can_modify`
  pushAccess          `write` (write access to the head repository) or `maintainerCanModify`
  runId               the run id
  runDir              absolute path of the run directory
  runLog              absolute path of run-log.md in it, on a ready run; add the run report's log path to it
  startedAt           when the script started, UTC, as YYYY-MM-DDTHH:MM:SSZ

Exits 0 when ready, 1 on a stop, with the JSON on stdout and nothing else, and 2 on bad usage, such as a <PR>
that is not a number or a pull request URL, with the error on stderr and nothing on stdout.
"""

from __future__ import annotations

import argparse
import json
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True  # The installed plugin's directory is not this script's to write in.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "using-github" / "scripts"))
from _github import URL_RE, GhError, Repo, get, origin, read_pull  # noqa: E402

RUN_ID = re.compile(r"[A-Za-z0-9._-]+")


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
        raise Stop("notAClone", f"{Path.cwd().resolve()} is not in a Git working tree; run this from a clone of the "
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


def set_up_run(found: dict, run_id: str, started: str) -> None:
    skill_dir = Path(found["clone"]["root"]) / ".scratch" / "review-fix-loop"
    run_dir = skill_dir / f"pr-{found['pull']['number']}" / run_id
    if run_dir.exists():
        raise Stop("runExists", f"{run_dir} already exists, from another run with the id {run_id}; it was left as it is")
    skill_dir.mkdir(parents=True, exist_ok=True)
    ignore = skill_dir / ".gitignore"
    if not ignore.exists() or "*" not in ignore.read_text().split():
        ignore.write_text("*\n")
    run_dir.mkdir(parents=True)
    run_log = run_dir / "run-log.md"
    run_log.write_text(f"PR: {found['pull']['url']}\nStarted: {started}\n")
    found.update(runDir=str(run_dir), runLog=str(run_log))


def run_id_arg(value: str) -> str:
    if not RUN_ID.fullmatch(value) or value in (".", ".."):
        raise argparse.ArgumentTypeError("a run id is letters, digits, '.', '_' and '-'")
    return value


def pr_arg(value: str) -> str:
    if not (URL_RE.match(value) or (value.isascii() and value.isdigit())):
        raise argparse.ArgumentTypeError("a pull request is a number or a pull request URL")
    return value


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="preflight.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter, usage=argparse.SUPPRESS)
    parser.add_argument("pr", type=pr_arg, help=argparse.SUPPRESS)
    parser.add_argument("--run", type=run_id_arg, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    run_id = args.run or f"{time.strftime('%Y%m%d-%H%M%S', time.gmtime())}-{secrets.token_hex(3)}"
    found: dict = {}
    try:
        check(args.pr, found)
        set_up_run(found, run_id, started)
    except Stop as stop:
        print(json.dumps({"result": stop.result, "reason": stop.reason, **found, "runId": run_id,
                          "startedAt": started}, indent=2))
        return 1
    except OSError as exc:
        print(json.dumps({"result": "runDirUnwritable", "reason": f"the run directory could not be made: {exc}",
                          **found, "runId": run_id, "startedAt": started}, indent=2))
        return 1
    print(json.dumps({"result": "ready", **found, "runId": run_id, "startedAt": started}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
