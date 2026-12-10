#!/usr/bin/env python3
"""Resolve a pull request's review threads, one call per thread, after checking the PR's head.

Usage: resolve_threads.py <PR number | PR URL> --head <audited commit> --api <graphql | rest>
                          [--since <UTC time>] [thread id ...]

Requires the GitHub CLI (`gh`), authenticated for the PR's host. A bare
number resolves against the repository of the current directory, on the
host of its `origin` remote.

Thread ids are the ones review-audit's report gives, from pr_feedback.py,
and all of the shape --api names (any other is bad usage, exit 2):
  - with --api graphql, a GraphQL node id (such as PRRT_kwDO...) is resolved with the
    resolveReviewThread mutation;
  - with --api rest, a number, the REST id of the thread's first comment, is resolved
    through the proxy's CCR route
    POST repos/<owner>/<name>/pulls/<number>/ccr/comments/<id>/resolve,
    for where GitHub refuses GraphQL (Claude Code cloud sessions and
    scheduled tasks).

--head and --api come from the review-audit report: the head commit
audited, and the report's `api`. --head is the full sha, or a prefix of
it of at least 7 characters.

First reads the PR's current head, over GraphQL (`gh pr view`) or, where
GraphQL is refused, REST. When the head does not match --head, the audit
is stale. When the API that read it is not --api, the report's thread ids
are for the other API, and every call would fail. Either way nothing is
resolved. With no thread ids, it only checks the head and the API.

--since is the audit's fetchedAt from pr_feedback.py, a UTC time such as
2026-12-10T04:05:06Z. With it, each thread's comments are read before it
is resolved: over GraphQL the thread's newest comment, over REST the PR's
review comments that reply to the thread's first comment. A thread with a
comment created after --since is left open, since the audit never read
that reply, and its result names the reply. A thread whose comments
cannot be read is not resolved, and its call counts as failed.

Writes to stdout:
  pr       the PR's URL
  api      "graphql", or "rest" when GraphQL was refused for the head read
  head     the PR's current head commit
  stale    true when head does not match --head; then results is empty
  api_mismatch
           true when api is not --api; then results is empty
  results  one per thread id, in the order given: thread, route
           ("graphql" or "ccr"), ok, resolved (true, false, or null when
           the response did not say: the mutation's isResolved, or the
           CCR route's is_resolved), error (the reason for failure, or null),
           new_reply (the URL of a comment created after --since, when the
           thread was left open for it, with ok true and resolved false;
           otherwise null)

Exits 0 when every call succeeded, 1 when a call failed (the others are
still made and reported) or the head could not be read, 2 on bad usage,
and 3 when the head is stale or the API is not --api.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from typing import NamedTuple

URL_RE = re.compile(r"^https?://(?P<host>[^/]+)/(?P<owner>[^/]+)/(?P<name>[^/]+)/pull/(?P<number>\d+)")
GRAPHQL_REFUSED = "GraphQL is not available"
# The host in an https, ssh://, or scp-style (git@host:owner/name) remote URL.
REMOTE_HOST_RE = re.compile(r"^(?:[a-z+]+://)?(?:[^@/]+@)?(?P<host>[^/:]+)")
MUTATION = "mutation($id: ID!) { resolveReviewThread(input: {threadId: $id}) { thread { isResolved } } }"
NEWEST = ("query($id: ID!) { node(id: $id) { ... on PullRequestReviewThread {"
          " comments(last: 1) { nodes { createdAt url } } } } }")
TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
PER_PAGE = 100


class GhError(Exception):
    pass


class GraphQLRefused(GhError):
    pass


def gh(*args: str) -> dict:
    try:
        result = subprocess.run(["gh", *args], capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise GhError("gh (GitHub CLI) is not installed") from exc
    if result.returncode != 0:
        message = result.stderr.strip() or f"gh {' '.join(args[:2])} failed"
        if GRAPHQL_REFUSED in message:
            raise GraphQLRefused(message)
        raise GhError(message)
    try:
        return json.loads(result.stdout) if result.stdout.strip() else {}
    except json.JSONDecodeError as exc:
        raise GhError(f"gh returned invalid JSON: {exc}") from exc


class PullRef(NamedTuple):
    host: str
    owner: str
    name: str
    number: str


def hostname(host: str) -> list[str]:
    return [] if host == "github.com" else ["--hostname", host]


def remote_host() -> str:
    """The host of the current directory's `origin` remote, or github.com when there is none."""
    try:
        url = subprocess.run(["git", "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()
    except FileNotFoundError:
        return "github.com"
    match = REMOTE_HOST_RE.match(url)
    return match["host"] if match else "github.com"


def current_head(target: str) -> tuple[str, str, str]:
    """Return (api, PR URL, head commit)."""
    try:
        pr = gh("pr", "view", target, "--json", "url,headRefOid")
        return "graphql", pr["url"], pr["headRefOid"]
    except GraphQLRefused:
        pass
    match = URL_RE.match(target)
    if match:
        path = f"repos/{match['owner']}/{match['name']}/pulls/{match['number']}"
        node = gh("api", *hostname(match["host"]), path)
    elif target.isdigit():
        node = gh("api", *hostname(remote_host()), f"repos/{{owner}}/{{repo}}/pulls/{target}")
    else:
        raise GhError(f"GitHub GraphQL is unavailable here; pass a PR number or URL, not {target!r}")
    return "rest", node["html_url"], node["head"]["sha"]


def dig(obj: object, *keys: str) -> object:
    """obj[k1][k2]..., or None where a level is missing or not an object."""
    for key in keys:
        if not isinstance(obj, dict):
            return None
        obj = obj.get(key)
    return obj


def utc(text: str) -> datetime:
    return datetime.strptime(text, TIME_FORMAT).replace(tzinfo=timezone.utc)


def rest_replies(pull: PullRef) -> list[dict]:
    """Every review comment on the PR, over REST, page by page."""
    items: list[dict] = []
    page = 1
    while True:
        batch = gh("api", *hostname(pull.host),
                   f"repos/{pull.owner}/{pull.name}/pulls/{pull.number}/comments?per_page={PER_PAGE}&page={page}")
        if not isinstance(batch, list):
            raise GhError("unexpected REST response for the PR's review comments")
        items += batch
        if len(batch) < PER_PAGE:
            return items
        page += 1


def newer_reply(thread: str, api: str, pull: PullRef, since: datetime, rest_comments: list[dict] | None) -> str | None:
    """The URL of a comment on the thread created after since, or None. Raises GhError when unreadable."""
    if api == "graphql":
        out = gh("api", "graphql", *hostname(pull.host), "-f", f"query={NEWEST}", "-f", f"id={thread}")
        comments = dig(out, "data", "node", "comments", "nodes")
        if not isinstance(comments, list):
            raise GhError(f"GitHub returned no comments for thread {thread}")
        comments = [{"created": c.get("createdAt"), "url": c.get("url")} for c in comments]
    else:
        comments = [{"created": c.get("created_at"), "url": c.get("html_url")} for c in rest_comments or []
                    if str(c.get("id")) == thread or str(c.get("in_reply_to_id")) == thread]
    for comment in comments:
        try:
            created = utc(str(comment["created"]))
        except ValueError as exc:
            raise GhError(f"unreadable comment time {comment['created']!r}") from exc
        if created > since:
            return comment["url"]
    return None


def resolve(thread: str, api: str, pull: PullRef, since: datetime | None = None,
            rest_comments: list[dict] | GhError | None = None) -> dict:
    route = "graphql" if api == "graphql" else "ccr"
    if since is not None:
        try:
            if isinstance(rest_comments, GhError):
                raise rest_comments
            reply = newer_reply(thread, api, pull, since, rest_comments)
        except GhError as exc:
            return {"thread": thread, "route": route, "ok": False, "resolved": None,
                    "error": f"cannot read the thread's replies: {exc}", "new_reply": None}
        if reply:
            return {"thread": thread, "route": route, "ok": True, "resolved": False, "error": None,
                    "new_reply": reply}
    try:
        if route == "graphql":
            out = gh("api", "graphql", *hostname(pull.host), "-f", f"query={MUTATION}", "-f", f"id={thread}")
            resolved = dig(out, "data", "resolveReviewThread", "thread", "isResolved")
        else:
            out = gh("api", *hostname(pull.host), "-X", "POST",
                     f"repos/{pull.owner}/{pull.name}/pulls/{pull.number}/ccr/comments/{thread}/resolve")
            resolved = dig(out, "is_resolved")
    except GhError as exc:
        return {"thread": thread, "route": route, "ok": False, "resolved": None, "error": str(exc),
                "new_reply": None}
    if resolved is False:
        return {"thread": thread, "route": route, "ok": False, "resolved": False,
                "error": "GitHub reported that the thread is still open", "new_reply": None}
    return {"thread": thread, "route": route, "ok": True,
            "resolved": resolved if isinstance(resolved, bool) else None, "error": None, "new_reply": None}


def head_matches(head: str, audited: str) -> bool:
    """True when audited is the head, or a prefix of it of at least 7 characters."""
    audited = audited.lower()
    return head.lower() == audited or (len(audited) >= 7 and head.lower().startswith(audited))


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="resolve_threads.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pr")
    parser.add_argument("--head", required=True)
    parser.add_argument("--api", required=True, choices=("graphql", "rest"))
    parser.add_argument("--since")
    parser.add_argument("threads", nargs="*")
    try:
        # Intermixed, so thread ids may follow --head and --api before Python 3.13 too.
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
    wrong_shape = [t for t in args.threads if t.isdigit() != (args.api == "rest")]
    if wrong_shape:
        expected = "REST comment ids (numbers)" if args.api == "rest" else "GraphQL node ids"
        print(f"resolve_threads: --api {args.api} takes {expected}, not {', '.join(wrong_shape)}", file=sys.stderr)
        return 2
    try:
        api, url, head = current_head(args.pr)
    except (GhError, KeyError, TypeError) as exc:
        print(f"resolve_threads: cannot read the PR's head: {exc}", file=sys.stderr)
        return 1
    match = URL_RE.match(url or "")
    if not match:
        print(f"resolve_threads: cannot parse pull request URL: {url!r}", file=sys.stderr)
        return 1
    stale = not head_matches(head, args.head)
    api_mismatch = api != args.api
    pull = PullRef(match["host"], match["owner"], match["name"], match["number"])
    results = []
    if not (stale or api_mismatch):
        rest_comments: list[dict] | GhError | None = None
        if since is not None and api == "rest" and args.threads:
            try:
                rest_comments = rest_replies(pull)
            except GhError as exc:
                rest_comments = exc
        results = [resolve(t, api, pull, since, rest_comments) for t in args.threads]
    json.dump({"pr": url, "api": api, "head": head, "stale": stale, "api_mismatch": api_mismatch,
               "results": results}, sys.stdout, indent=2)
    print()
    if stale or api_mismatch:
        return 3
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
