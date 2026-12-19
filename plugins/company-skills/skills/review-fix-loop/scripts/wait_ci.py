#!/usr/bin/env python3
"""Wait in the foreground for the checks on a pushed commit, and return as soon as their result is known.

Usage: python3 wait_ci.py <pull request URL> --head <sha> --deadline <time> [--limit <seconds>]
                          [--interval <seconds>] [--check <name>]...
       python3 wait_ci.py <pull request URL> --head <sha> --once [--check <name>]...

  <pull request URL>  https://<host>/<owner>/<name>/pull/<number>. Every read names that host.
  --head      the pushed commit, as a full 40-character sha.
  --deadline  the shared deadline, as an ISO 8601 time with a time zone, such as 2026-12-19T10:15:00Z. It may be
              at most 15 minutes away. The wait never goes past it.
  --limit     the most seconds this one call may wait, for a host whose foreground commands have a shorter limit
              than the time left. The wait ends at whichever comes first.
  --interval  seconds between reads, 10 by default.
  --check     a check that covers the change, by check run name or status context. Repeat it for each. When given,
              only these checks count, and each must appear. Without it, every check run and status on the commit
              counts, and the wait goes on while there are none.
  --once      read once and report, without waiting, for a host that cannot cancel a wait.

Each read takes the pull request, every page of check runs on the commit and every page of its commit statuses,
with `gh api` over REST. A check run's latest attempt in its check suite counts, and a status context's latest state.
A check run that ends in success, neutral or skipped has passed. Any other conclusion, cancelled included, has failed.
A status of success has passed, error or failure has failed, and pending is still running.

The wait ends at the first of these, and prints one JSON object on stdout:
  passed       every check that counts has finished and passed;
  failed       a check has failed, even while others still run;
  head moved   the pull request's head is no longer --head. `currentHead` names it;
  deadline     --deadline came with checks pending or missing;
  limit        --limit came first, with checks pending or missing. Call again with the time left;
  pending      --once found checks pending or missing;
  interrupted  the wait was stopped by SIGINT, SIGTERM or SIGHUP. It exits 130, 143 or 129;
  error        a read failed after one more try. It exits 1, and `error` says why.
The object also has `head`, `deadlineReached`, `waitedSeconds`, `polls`, `checks` (each with `name`, `kind`,
`status`, `conclusion` and `state`: passed, failed or pending), and the names in `failed`, `pending` and `missing`.

It runs in the foreground and starts no background process. Each gh call ends by the deadline: one still running
then, or when the wait is stopped, is killed before the script exits. A read that fails for a temporary reason, such
as a 5xx answer or a network error, is tried once more. Exit status: 0 for every result but `interrupted` and
`error`; 2 with a message on stderr for bad arguments, before any read.
Python 3.9+ and its standard library, with the GitHub CLI (`gh`) on PATH.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import re
import signal
import subprocess
import sys
import time
from typing import Optional

URL_RE = re.compile(r"^https?://(?P<host>[^/]+)/(?P<owner>[^/]+)/(?P<name>[^/]+)/pull/(?P<number>\d+)/?$")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
MOST_SECONDS = 15 * 60
# A gateway or network failure, which a second try can get past. A refusal or a missing page is not one.
TEMPORARY_RE = re.compile(
    r"HTTP 5\d\d|error connecting to|dial tcp|no such host|i/o timeout|TLS handshake|context deadline exceeded"
    r"|Client\.Timeout|connection (?:reset|refused)|\bEOF\b|stream error")
PASSED = {"success", "neutral", "skipped"}
SIGNAL_EXIT = {signal.SIGINT: 130, signal.SIGTERM: 143, signal.SIGHUP: 129}


class Stopped(BaseException):
    """A signal ended the wait. BaseException, so that subprocess.run kills its gh call on the way out."""

    def __init__(self, signum: int):
        super().__init__(signum)
        self.signum = signum


class OutOfTime(Exception):
    pass


class ReadError(Exception):
    pass


def gh(host: str, path: str, end: float, pages: bool) -> object:
    """One REST read that ends by `end`, tried once more after a temporary failure."""
    args = ["gh", "api", "--method", "GET", "--hostname", host, path]
    if pages:
        args[-1] = f"{path}?per_page=100"
        args += ["--paginate", "--slurp"]
    for attempt in (1, 2):
        left = end - time.monotonic()
        if left <= 0:
            raise OutOfTime()
        try:
            result = subprocess.run(args, capture_output=True, text=True, timeout=left)
        except subprocess.TimeoutExpired as exc:
            raise OutOfTime() from exc
        except OSError as exc:
            raise ReadError(f"gh (GitHub CLI) is not installed or cannot run: {exc}") from exc
        if result.returncode == 0:
            try:
                return json.loads(result.stdout)
            except ValueError as exc:
                raise ReadError(f"gh returned invalid JSON for {path}: {exc}") from exc
        message = result.stderr.strip() or f"gh api {path} exited {result.returncode}"
        if attempt == 2 or not TEMPORARY_RE.search(message):
            raise ReadError(message)
    raise AssertionError("unreachable")


def check_runs(pages: object) -> list[dict]:
    """The latest attempt of each check run, per check suite and name."""
    if not isinstance(pages, list) or not all(isinstance(p, dict) and isinstance(p.get("check_runs"), list)
                                              for p in pages):
        raise ReadError("gh did not return pages of check runs")
    latest: dict[tuple, dict] = {}
    for item in (r for page in pages for r in page["check_runs"]):
        key = ((item.get("check_suite") or {}).get("id"), item["name"])
        if key not in latest or item["id"] > latest[key]["id"]:
            latest[key] = item
    checks = []
    for item in latest.values():
        conclusion = item.get("conclusion")
        if item.get("status") != "completed":
            state = "pending"
        else:
            state = "passed" if conclusion in PASSED else "failed"
        checks.append({"name": item["name"], "kind": "check run", "status": item.get("status"),
                       "conclusion": conclusion, "state": state})
    return checks


def statuses(pages: object) -> list[dict]:
    """The latest state of each status context. GitHub lists a commit's statuses newest first."""
    if not isinstance(pages, list) or not all(isinstance(p, list) for p in pages):
        raise ReadError("gh did not return pages of commit statuses")
    latest: dict[str, dict] = {}
    for item in (s for page in pages for s in page):
        context = item["context"]
        if context not in latest or item["id"] > latest[context]["id"]:
            latest[context] = item
    states = {"success": "passed", "pending": "pending"}
    return [{"name": c, "kind": "status", "status": s["state"], "conclusion": s["state"],
             "state": states.get(s["state"], "failed")} for c, s in latest.items()]


def summarise(checks: list[dict], wanted: list[str]) -> dict:
    if wanted:
        checks = [c for c in checks if c["name"] in wanted]
    names = {c["name"] for c in checks}
    checks.sort(key=lambda c: (c["name"], c["kind"]))
    return {
        "checks": checks,
        "failed": sorted({c["name"] for c in checks if c["state"] == "failed"}),
        "pending": sorted({c["name"] for c in checks if c["state"] == "pending"}),
        "missing": [name for name in wanted if name not in names],
    }


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Wait for the checks on a pushed commit.")
    parser.add_argument("pull")
    parser.add_argument("--head", required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--deadline")
    mode.add_argument("--once", action="store_true")
    parser.add_argument("--limit", type=float)
    parser.add_argument("--interval", type=float, default=10.0)
    parser.add_argument("--check", action="append", default=[])
    args = parser.parse_args(argv)
    match = URL_RE.match(args.pull)
    if not match:
        parser.error(f"pass the pull request's URL, not {args.pull!r}")
    args.host = match["host"]
    args.path = f"repos/{match['owner']}/{match['name']}"
    args.number = match["number"]
    if not SHA_RE.match(args.head):
        parser.error("--head must be a full 40-character sha")
    if args.interval <= 0 or (args.limit is not None and args.limit <= 0):
        parser.error("--interval and --limit must be more than 0")
    if args.deadline:
        try:
            when = datetime.fromisoformat(args.deadline.replace("Z", "+00:00"))
        except ValueError:
            parser.error(f"--deadline is not an ISO 8601 time: {args.deadline!r}")
        if when.tzinfo is None:
            parser.error("--deadline needs a time zone, such as Z")
        args.seconds = (when - datetime.now(timezone.utc)).total_seconds()
        if args.seconds > MOST_SECONDS + 5:
            parser.error("--deadline is more than 15 minutes away; pass the shared deadline from the push")
    return args


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    started = time.monotonic()
    deadline = started + (args.seconds if not args.once else MOST_SECONDS)
    end = deadline if args.limit is None else min(deadline, started + args.limit)
    polls = 0
    state = summarise([], args.check)

    def finish(result: str, **extra) -> dict:
        return {"result": result, "head": args.head, **extra, "deadlineReached": result == "deadline",
                "waitedSeconds": round(time.monotonic() - started, 1), "polls": polls, **state}

    def stop(signum, _frame):
        raise Stopped(signum)

    for signum in SIGNAL_EXIT:
        signal.signal(signum, stop)
    try:
        while True:
            try:
                pull = gh(args.host, f"{args.path}/pulls/{args.number}", end, pages=False)
                current = (pull.get("head") or {}).get("sha") if isinstance(pull, dict) else None
                if not current:
                    raise ReadError("GitHub returned no pull request head")
                if current != args.head:
                    polls += 1
                    output = finish("head moved", currentHead=current)
                    break
                commit = f"{args.path}/commits/{args.head}"
                found = check_runs(gh(args.host, f"{commit}/check-runs", end, pages=True))
                found += statuses(gh(args.host, f"{commit}/statuses", end, pages=True))
            except OutOfTime:
                output = finish("deadline" if end >= deadline else "limit")
                break
            polls += 1
            state = summarise(found, args.check)
            if state["failed"]:
                output = finish("failed")
                break
            if state["checks"] and not state["pending"] and not state["missing"]:
                output = finish("passed")
                break
            if args.once:
                output = finish("pending")
                break
            left = end - time.monotonic()
            if left <= 0:
                output = finish("deadline" if end >= deadline else "limit")
                break
            time.sleep(min(args.interval, left))
    except Stopped as exc:
        print(json.dumps(finish("interrupted")))
        return SIGNAL_EXIT[exc.signum]
    except ReadError as exc:
        print(json.dumps(finish("error", error=str(exc))))
        return 1
    print(json.dumps(output))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
