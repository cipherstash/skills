#!/usr/bin/env python3
"""Resolve a pull request's review threads, one call per thread, after checking the PR's head.

Usage: resolve_threads.py <PR number | PR URL> --head <audited commit> --api <graphql | rest> [thread id ...]

Requires the GitHub CLI (`gh`), authenticated for the PR's host. A bare
number resolves against the repository of the current directory.

Thread ids are the ones review-audit's report gives, from pr_feedback.py:
  - a GraphQL node id (such as PRRT_kwDO...) is resolved with the
    resolveReviewThread mutation;
  - a number, the REST id of the thread's first comment, is resolved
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
           the response did not say), error (gh's message, or null)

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

URL_RE = re.compile(r"^https?://(?P<host>[^/]+)/(?P<owner>[^/]+)/(?P<name>[^/]+)/pull/(?P<number>\d+)")
GRAPHQL_REFUSED = "GraphQL is not available"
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


def hostname(host: str) -> list[str]:
    return [] if host == "github.com" else ["--hostname", host]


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
        node = gh("api", f"repos/{{owner}}/{{repo}}/pulls/{target}")
    else:
        raise GhError(f"GitHub GraphQL is unavailable here; pass a PR number or URL, not {target!r}")
    return "rest", node["html_url"], node["head"]["sha"]


def resolve(thread: str, host: str, owner: str, name: str, number: str) -> dict:
    route = "ccr" if thread.isdigit() else "graphql"
    try:
        if route == "graphql":
            out = gh("api", "graphql", *hostname(host), "-f", f"query={MUTATION}", "-f", f"id={thread}")
            resolved = (((out.get("data") or {}).get("resolveReviewThread") or {}).get("thread") or {}).get("isResolved")
        else:
            out = gh("api", *hostname(host), "-X", "POST",
                     f"repos/{owner}/{name}/pulls/{number}/ccr/comments/{thread}/resolve")
            resolved = next((out[k] for k in ("is_resolved", "isResolved", "resolved") if isinstance(out, dict) and k in out), None)
    except GhError as exc:
        return {"thread": thread, "route": route, "ok": False, "resolved": None, "error": str(exc)}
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
        args = parser.parse_args(argv[1:])
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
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
    results = [] if stale or api_mismatch else [
        resolve(t, match["host"], match["owner"], match["name"], match["number"]) for t in args.threads]
    json.dump({"pr": url, "api": api, "head": head, "stale": stale, "api_mismatch": api_mismatch,
               "results": results}, sys.stdout, indent=2)
    print()
    if stale or api_mismatch:
        return 3
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
