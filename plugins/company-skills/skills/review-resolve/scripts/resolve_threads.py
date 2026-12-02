#!/usr/bin/env python3
"""Resolve a pull request's review threads, one call per thread, after checking the PR's head.

Usage: resolve_threads.py <PR number | PR URL> --head <audited commit> --api <graphql | rest> [thread id ...]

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
           CCR route's is_resolved), error (the reason for failure, or null)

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
from typing import NamedTuple

URL_RE = re.compile(r"^https?://(?P<host>[^/]+)/(?P<owner>[^/]+)/(?P<name>[^/]+)/pull/(?P<number>\d+)")
GRAPHQL_REFUSED = "GraphQL is not available"
# The host in an https, ssh://, or scp-style (git@host:owner/name) remote URL.
REMOTE_HOST_RE = re.compile(r"^(?:[a-z+]+://)?(?:[^@/]+@)?(?P<host>[^/:]+)")
MUTATION = "mutation($id: ID!) { resolveReviewThread(input: {threadId: $id}) { thread { isResolved } } }"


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


def resolve(thread: str, api: str, pull: PullRef) -> dict:
    route = "graphql" if api == "graphql" else "ccr"
    try:
        if route == "graphql":
            out = gh("api", "graphql", *hostname(pull.host), "-f", f"query={MUTATION}", "-f", f"id={thread}")
            resolved = dig(out, "data", "resolveReviewThread", "thread", "isResolved")
        else:
            out = gh("api", *hostname(pull.host), "-X", "POST",
                     f"repos/{pull.owner}/{pull.name}/pulls/{pull.number}/ccr/comments/{thread}/resolve")
            resolved = dig(out, "is_resolved")
    except GhError as exc:
        return {"thread": thread, "route": route, "ok": False, "resolved": None, "error": str(exc)}
    if resolved is False:
        return {"thread": thread, "route": route, "ok": False, "resolved": False,
                "error": "GitHub reported that the thread is still open"}
    return {"thread": thread, "route": route, "ok": True,
            "resolved": resolved if isinstance(resolved, bool) else None, "error": None}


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
    parser.add_argument("threads", nargs="*")
    try:
        # Intermixed, so thread ids may follow --head and --api before Python 3.13 too.
        args = parser.parse_intermixed_args(argv[1:])
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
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
    results = [] if stale or api_mismatch else [resolve(t, api, pull) for t in args.threads]
    json.dump({"pr": url, "api": api, "head": head, "stale": stale, "api_mismatch": api_mismatch,
               "results": results}, sys.stdout, indent=2)
    print()
    if stale or api_mismatch:
        return 3
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
