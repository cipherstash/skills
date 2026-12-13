#!/usr/bin/env python3
"""Resolve a pull request's review threads, one call per thread, after checking the PR's head.

Usage: resolve_threads.py <PR number | PR URL> --head <audited commit>
                          [--since <UTC time>] [thread id ...]

Requires the GitHub CLI (`gh`) 2.48 or later, authenticated for the PR's host. A bare
number means the repository at the clone's `origin` remote; a URL overrides
it. Every call names its host.

A thread id is the REST id of the thread's first comment, as review-audit's
report and `read.py feedback` give it. GitHub's REST API cannot resolve a
thread. This tries GraphQL, and where the host refuses it, as Claude Code
cloud sessions and routines do, uses the endpoint that Claude Code's GitHub
proxy adds. The ids and the output are the same either way.

--head is the head commit audited, from the review-audit report: the full
sha, or a prefix of it of at least 7 characters. First reads the PR's current
head. When it does not match --head, the audit is stale and nothing is
resolved. With no thread ids, it only checks the head.

--since is the audit's fetchedAt from `read.py feedback`, a UTC time such as
2026-12-10T04:05:06Z. With it, the PR's review comments are read before any
thread is resolved. A thread with a comment at or after --since minus five
seconds is left open to account for clock skew and second-level timestamps.
Replies marked as automation replies by the authenticated account are ignored.
The result names the blocking reply. When the comments cannot be read, nothing
is resolved and every call counts as failed. A read that fails for a temporary
reason is tried once more. A resolve call is made once.

Writes to stdout:
  pr       the PR's URL
  head     the PR's current head commit
  stale    true when head does not match --head; then results is empty
  results  one per thread id, in the order given: thread, ok, resolved (true,
           false, or null when the response did not say), error (the reason
           for failure, or null), new_reply (the URL of a potentially unread
           comment, when the thread was left open for it, with ok true and
           resolved false; otherwise null)

Exits 0 when every call succeeded, 1 when a call failed (the others are
still made and reported) or the head or the threads could not be read (then
stdout is empty), 2 on bad usage, and 3 when the head is stale.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.dont_write_bytecode = True  # The installed plugin's directory is not this script's to write in.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _github import (GhError, GraphQLRefused, Pull, get, get_list, gh, graphql_threads, group_threads,  # noqa: E402
                     read_pull)

MUTATION = "mutation($id: ID!) { resolveReviewThread(input: {threadId: $id}) { thread { isResolved } } }"
CLOCK_MARGIN = timedelta(seconds=5)
OWN_MARKER = re.compile(r"^<!-- (?:review-fix-loop:resolved|review-resolve:refuted) \S+ -->$")
TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def dig(obj: object, *keys: str) -> object:
    """obj[k1][k2]..., or None where a level is missing or not an object."""
    for key in keys:
        if not isinstance(obj, dict):
            return None
        obj = obj.get(key)
    return obj


def utc(text: str) -> datetime:
    return datetime.strptime(text, TIME_FORMAT).replace(tzinfo=timezone.utc)


def own_marker(body: object) -> bool:
    return isinstance(body, str) and bool(OWN_MARKER.fullmatch(body.partition("\n")[0]))


def new_replies(pull: Pull, since: datetime) -> dict[int, str]:
    """The URL of the first potentially unread comment in each thread that has one."""
    comments = get_list(pull.repo.host, f"{pull.path}/comments")
    login = None
    if any(own_marker(c.get("body")) for c in comments):
        try:
            login = dig(get(pull.repo.host, "user"), "login")
        except GhError:
            pass  # With no verified identity, even a marked reply holds its thread open.
    # Second-granular timestamps and a slightly fast client clock can hide a new reply.
    cutoff = since - CLOCK_MARGIN
    found: dict[int, str] = {}
    for thread, group in group_threads(comments).items():
        for comment in group:
            own = login and dig(comment, "user", "login") == login and own_marker(comment.get("body"))
            if utc(comment["created_at"]) >= cutoff and not own:
                found.setdefault(thread, comment["html_url"])
    return found


def thread_result(thread: int, *, resolved: bool | None = None, error: str | None = None,
                  new_reply: str | None = None) -> dict:
    return {"thread": thread, "ok": error is None, "resolved": resolved, "error": error, "new_reply": new_reply}


def resolve(thread: int, pull: Pull, nodes: dict[int, dict] | None) -> dict:
    """Resolve one thread. nodes is None where GraphQL is refused."""
    try:
        if nodes is None:
            out = gh("api", "--method", "POST", "--hostname", pull.repo.host,
                     f"{pull.path}/ccr/comments/{thread}/resolve")
            resolved = dig(out, "is_resolved")
        elif thread not in nodes:
            raise GhError(f"the pull request has no review thread whose first comment is {thread}")
        else:
            out = gh("api", "graphql", "--hostname", pull.repo.host, "-f", f"query={MUTATION}",
                     "-f", f"id={nodes[thread]['id']}")
            resolved = dig(out, "data", "resolveReviewThread", "thread", "isResolved")
    except GhError as exc:
        refused = ("GraphQL is refused here, and the endpoint that Claude Code's GitHub proxy adds failed: "
                   if nodes is None else "")
        return thread_result(thread, error=f"{refused}{exc}")
    if resolved is False:
        return thread_result(thread, resolved=False, error="GitHub reported that the thread is still open")
    return thread_result(thread, resolved=resolved if isinstance(resolved, bool) else None)


def resolve_all(threads: list[int], pull: Pull, since: datetime | None) -> list[dict]:
    replies: dict[int, str] = {}
    if since is not None:
        try:
            replies = new_replies(pull, since)
        except (GhError, KeyError, TypeError, ValueError) as exc:
            return [thread_result(t, error=f"cannot read the thread's replies: {exc}") for t in threads]
    try:
        nodes = graphql_threads(pull)
    except GraphQLRefused:
        nodes = None
    return [thread_result(t, resolved=False, new_reply=replies[t]) if t in replies else resolve(t, pull, nodes)
            for t in threads]


def head_matches(head: str, audited: str) -> bool:
    """True when audited is the head, or a prefix of it of at least 7 characters."""
    audited = audited.lower()
    return head.lower() == audited or (len(audited) >= 7 and head.lower().startswith(audited))


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="resolve_threads.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pr")
    parser.add_argument("--head", required=True)
    parser.add_argument("--since")
    parser.add_argument("threads", nargs="*", type=int)
    try:
        # Intermixed, so thread ids may follow --head before Python 3.13 too.
        args = parser.parse_intermixed_args(argv[1:])
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    since = None
    if args.since is not None:
        try:
            since = utc(args.since)
        except ValueError:
            print(f"resolve_threads: --since takes a UTC time such as 2026-12-10T04:05:06Z, not {args.since!r}",
                  file=sys.stderr)
            return 2
    try:
        pull, node = read_pull(args.pr)
        url, head = node["html_url"], node["head"]["sha"]
    except (GhError, KeyError, TypeError) as exc:
        print(f"resolve_threads: cannot read the PR's head: {exc}", file=sys.stderr)
        return 1
    stale = not head_matches(head, args.head)
    try:
        results = resolve_all(args.threads, pull, since) if args.threads and not stale else []
    except GhError as exc:
        print(f"resolve_threads: cannot read the review threads, so none was resolved: {exc}", file=sys.stderr)
        return 1
    json.dump({"pr": url, "head": head, "stale": stale, "results": results}, sys.stdout, indent=2)
    print()
    if stale:
        return 3
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
