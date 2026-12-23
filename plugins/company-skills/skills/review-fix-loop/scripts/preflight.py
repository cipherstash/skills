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

CHECK_PUSH = Path(__file__).resolve().parents[2] / "using-github" / "scripts" / "check_push.py"
RUN_ID = re.compile(r"[A-Za-z0-9._-]+")


class Stop(Exception):
    def __init__(self, result: str, reason: str):
        super().__init__(reason)
        self.result = result
        self.reason = reason


def set_up_run(found: dict, run_id: str, started: str) -> None:
    skill_dir = Path(found["clone"]["root"]) / ".scratch" / "review-fix-loop"
    run_dir = skill_dir / f"pr-{found['pull']['number']}" / run_id
    ignore = skill_dir / ".gitignore"
    for path in (skill_dir.parent, skill_dir, ignore, run_dir.parent, run_dir):
        if path.is_symlink():
            raise Stop("runDirUnwritable", f"{path} is a symbolic link")
    if run_dir.exists():
        raise Stop("runExists", f"{run_dir} already exists, from another run with the id {run_id}; it was left as it is")
    skill_dir.mkdir(parents=True, exist_ok=True)
    if not ignore.exists() or b"*" not in ignore.read_bytes().splitlines():
        ignore.write_text("*\n")
    run_dir.mkdir(parents=True)
    run_log = run_dir / "run-log.md"
    run_log.write_text(f"PR: {found['pull']['url']}\nStarted: {started}\n")
    found.update(runDir=str(run_dir), runLog=str(run_log))


def run_id_arg(value: str) -> str:
    if not RUN_ID.fullmatch(value) or value in (".", ".."):
        raise argparse.ArgumentTypeError("a run id is letters, digits, '.', '_' and '-'")
    return value


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="preflight.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter, usage=argparse.SUPPRESS)
    parser.add_argument("pr", help=argparse.SUPPRESS)
    parser.add_argument("--run", type=run_id_arg, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    run_id = args.run or f"{time.strftime('%Y%m%d-%H%M%S', time.gmtime())}-{secrets.token_hex(3)}"
    access = subprocess.run([sys.executable, str(CHECK_PUSH), args.pr], capture_output=True, text=True)
    if access.returncode not in (0, 1) or not access.stdout:
        sys.stderr.write(access.stderr)
        return access.returncode or 1
    found = json.loads(access.stdout)
    result = found.pop("result")
    try:
        if result != "ready":
            raise Stop(result, found.pop("reason"))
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
