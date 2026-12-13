#!/usr/bin/env python3
"""Read a pull request, or a repository's pull requests, from GitHub. Writes nothing to GitHub.

Usage:
  read.py pr <PR>                         the pull request
  read.py prs [--repo [HOST/]OWNER/NAME] [--state open|closed|all] [--head BRANCH] [--base BRANCH]
              [--mentions PACKAGE]        a repository's pull requests
  read.py feedback <PR> [--permissions]   review threads, review bodies and conversation comments
  read.py reviews <PR>                    every submitted review, with or without a body
  read.py comments <PR>                   conversation comments, and inline comments as a flat list
  read.py checks <PR> [--commit SHA]      the check runs on the pull request's head, or on SHA

<PR> is a number or a URL. A number means the repository at the clone's `origin` remote; a URL overrides it. Every
call names its host. Needs an authenticated GitHub CLI, `gh` 2.48 or later, and Python 3.9 or later.

A result is complete or absent. Each list is read to its last page, and JSON goes to stdout only once every call
has succeeded. Otherwise stdout stays empty and the error goes to stderr. A call that fails for a temporary reason,
such as a 5xx or a network error, is tried once more. Exits 0 on success, 1 when a call failed, 2 on bad usage.

pr        {pr}: number, url, title, author, state (OPEN, CLOSED or MERGED), isDraft, headRefName, headRefOid,
          baseRefName, headRepo (owner/name, or null when the fork was deleted), and body.
prs       a list of {number, state (open or closed), merged_at, title, head, headRepo, base, user, draft, url}.
          --state defaults to open. --head takes a branch of the repository itself, never a fork's. --mentions
          keeps those whose title or head branch names the package. It matches the whole name, ignoring case, as
          written, without its leading @, or as a slug with / turned into -. OWNER/NAME with no host is on
          github.com. With no --repo, it is the repository at origin.
reviews   {pr, reviews, pendingReview}. A review is as under feedback.
comments  {pr, conversation, inline}. An inline comment also has path, line, originalLine, side, commit and
          inReplyTo, the id of the thread's first comment, or null when it is the first.
checks    {pr, commit, checkRuns}. A check run is {id, name, status, conclusion, app, url, startedAt, completedAt}.
          It covers check runs alone, not the older commit statuses.

pr, reviews, comments and checks use REST. feedback reads over GraphQL, because REST gives no thread resolution and
no minimized reviews. Where GraphQL is refused, as Claude Code cloud sessions and scheduled tasks do, it reads over
REST, with the proxy's route pulls/<n>/ccr/review_threads for thread resolution.

feedback writes:
  fetchedAt when the fetch started, in UTC on this machine's clock, to the
            second (2026-12-10T04:05:06Z): a comment created after it may
            be one this fetch did not read
  api       "graphql", or "rest" after the fallback; it decides how a
            thread is resolved (see id)
  pr        as under pr, without body
  threads   inline review threads: id (for resolving: under graphql the
            thread's node id, for the resolveReviewThread mutation; under
            rest the first comment's REST id, for POST
            pulls/<n>/ccr/comments/<id>/resolve),
            path, line (null once outdated), originalLine and
            originalCommit (where the first comment was written), startLine,
            side (RIGHT: the PR's version; LEFT: a line the PR deleted, in
            the base), subject (LINE, or FILE for a whole-file comment with
            no line), diffHunk (the diff the first comment was written on,
            for when originalCommit is gone), resolved, resolvedBy,
            outdated, truncated (always false, since every comment is read),
            comments
  reviews   submitted reviews with a non-empty body: id, author, bot,
            state, body, url, submittedAt, commit, minimized
  comments  conversation comments: id, author, bot, body, url, createdAt,
            minimized
  pendingReview  true when the viewer has an unsubmitted review; its
            body and comments are excluded everywhere above

With --permissions, also:
  authors   one entry per author login above: permission (admin, write,
            read or none, from REST repos/<owner>/<name>/collaborators/
            <login>/permission; a 404 is none; null when the lookup
            failed), bot, and error (gh's error for a failed lookup, or
            null). A GitHub App (bot) is never looked up and has none,
            since under graphql its login has no [bot] suffix and could
            name a user account. A deleted account ("ghost") is left out.
  unverified the logins whose permission is null

Each thread comment carries id (REST id, for replies), author, bot (true
for a GitHub App account), body, url, createdAt, minimized. A deleted
account appears as author "ghost". minimized is null over REST.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlencode

sys.dont_write_bytecode = True  # The installed plugin's directory is not this script's to write in.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _github import (GhError, GraphQLRefused, Pull, Repo, get, get_list, get_pages, graphql, origin,  # noqa: E402
                     read_pull)

COMMENT = "databaseId author { login __typename } body url createdAt isMinimized"
THREAD_COMMENT = f"{COMMENT} originalCommit {{ oid }} diffHunk pullRequestReview {{ state }}"
THREAD_REPLIES = f"""query($id: ID!, $cursor: String) {{ node(id: $id) {{ ... on PullRequestReviewThread {{
  comments(first: 100, after: $cursor) {{ pageInfo {{ hasNextPage endCursor }} nodes {{ {THREAD_COMMENT} }} }}
}} }} }}"""
QUERIES = {
    "reviewThreads": f"""query($owner: String!, $name: String!, $number: Int!, $cursor: String) {{
  repository(owner: $owner, name: $name) {{ pullRequest(number: $number) {{
    reviewThreads(first: 50, after: $cursor) {{
      pageInfo {{ hasNextPage endCursor }}
      nodes {{
        id path line originalLine startLine diffSide subjectType isResolved isOutdated resolvedBy {{ login }}
        comments(first: 100) {{ pageInfo {{ hasNextPage endCursor }} nodes {{ {THREAD_COMMENT} }} }}
      }}
    }}
  }} }}
}}""",
    "reviews": """query($owner: String!, $name: String!, $number: Int!, $cursor: String) {
  repository(owner: $owner, name: $name) { pullRequest(number: $number) {
    reviews(first: 100, after: $cursor) {
      pageInfo { hasNextPage endCursor }
      nodes { databaseId author { login __typename } state body url submittedAt isMinimized commit { oid } }
    }
  } }
}""",
    "comments": f"""query($owner: String!, $name: String!, $number: Int!, $cursor: String) {{
  repository(owner: $owner, name: $name) {{ pullRequest(number: $number) {{
    comments(first: 100, after: $cursor) {{
      pageInfo {{ hasNextPage endCursor }}
      nodes {{ {COMMENT} }}
    }}
  }} }}
}}""",
}


def paged(pull: Pull, connection: str) -> list[dict]:
    """Every node of one of the pull request's GraphQL connections."""
    nodes: list[dict] = []
    cursor = None
    while True:
        answer = graphql(pull.repo.host, QUERIES[connection], owner=pull.repo.owner, name=pull.repo.name,
                         number=pull.number, cursor=cursor)
        try:
            page = answer["data"]["repository"]["pullRequest"][connection]
            nodes += page["nodes"]
            more, cursor = page["pageInfo"]["hasNextPage"], page["pageInfo"]["endCursor"]
        except (KeyError, TypeError) as exc:
            raise GhError(f"unexpected GraphQL response for {connection}") from exc
        if not more:
            return nodes


def complete(pull: Pull, node: dict) -> dict:
    """A review thread with every comment, past the 100 that came with it."""
    comments = list(node["comments"]["nodes"])
    info = node["comments"]["pageInfo"]
    while info["hasNextPage"]:
        answer = graphql(pull.repo.host, THREAD_REPLIES, id=node["id"], cursor=info["endCursor"])
        try:
            page = answer["data"]["node"]["comments"]
            comments += page["nodes"]
            info = page["pageInfo"]
        except (KeyError, TypeError) as exc:
            raise GhError(f"unexpected GraphQL response for the comments of thread {node['id']}") from exc
    return {**node, "comments": {"nodes": comments}}


def is_bot(actor: dict | None) -> bool:
    """True for a GitHub App account: GraphQL's Bot type, REST's type Bot, or a [bot] login."""
    if not actor:
        return False
    return (actor.get("__typename") == "Bot" or actor.get("type") == "Bot"
            or str(actor.get("login", "")).endswith("[bot]"))


def login(actor: dict | None) -> str:
    return actor["login"] if actor else "ghost"


def pending(review: dict | None) -> bool:
    return bool(review) and review.get("state") == "PENDING"


def comment(node: dict) -> dict:
    return {
        "id": node["databaseId"],
        "author": login(node["author"]),
        "bot": is_bot(node["author"]),
        "body": node["body"],
        "url": node["url"],
        "createdAt": node["createdAt"],
        "minimized": node["isMinimized"],
    }


def thread(node: dict) -> dict:
    comments = node["comments"]
    first = comments["nodes"][0] if comments["nodes"] else None
    submitted = [c for c in comments["nodes"] if not pending(c.get("pullRequestReview"))]
    return {
        "id": node["id"],
        "path": node["path"],
        "line": node["line"],
        "originalLine": node["originalLine"],
        "startLine": node["startLine"],
        "side": node["diffSide"],
        "subject": node["subjectType"],
        "diffHunk": first["diffHunk"] if first else None,
        "resolved": node["isResolved"],
        "resolvedBy": login(node["resolvedBy"]) if node["resolvedBy"] else None,
        "outdated": node["isOutdated"],
        "originalCommit": first["originalCommit"]["oid"] if first and first["originalCommit"] else None,
        "truncated": False,
        "comments": [comment(c) for c in submitted],
    }


def review(node: dict) -> dict:
    return {
        "id": node["databaseId"],
        "author": login(node["author"]),
        "bot": is_bot(node["author"]),
        "state": node["state"],
        "body": node["body"],
        "url": node["url"],
        "submittedAt": node["submittedAt"],
        "commit": node["commit"]["oid"] if node["commit"] else None,
        "minimized": node["isMinimized"],
    }


def first_key(obj: dict, *keys: str):
    return next((obj[k] for k in keys if k in obj), None)


def ccr_resolution(data) -> dict[int, tuple[bool, str | None]]:
    """Map every comment id the CCR review_threads response names to its
    thread's (resolved, resolvedBy)."""
    if isinstance(data, dict):
        data = first_key(data, "review_threads", "reviewThreads", "threads", "nodes") or []
    if not isinstance(data, list):
        raise GhError("unexpected CCR review_threads response")
    status: dict[int, tuple[bool, str | None]] = {}
    for t in data:
        resolved = first_key(t, "is_resolved", "isResolved", "resolved")
        if resolved is None:
            continue
        by = first_key(t, "resolved_by", "resolvedBy")
        by = by.get("login") if isinstance(by, dict) else by
        comments = first_key(t, "comments") or []
        if isinstance(comments, dict):
            comments = first_key(comments, "nodes") or []
        ids = [first_key(c, "id", "database_id", "databaseId") for c in comments if isinstance(c, dict)]
        ids += first_key(t, "comment_ids", "commentIds") or []
        ids.append(first_key(t, "comment_id", "first_comment_id", "root_comment_id", "databaseId"))
        for i in ids:
            if isinstance(i, int):
                status[i] = (bool(resolved), by)
    return status


def rest_comment(node: dict) -> dict:
    return {
        "id": node["id"],
        "author": login(node.get("user")),
        "bot": is_bot(node.get("user")),
        "body": node.get("body") or "",
        "url": node.get("html_url"),
        "createdAt": node.get("created_at"),
        "minimized": None,
    }


def rest_threads(pull: Pull, pending_ids: set[int]) -> list[dict]:
    raw = [c for c in get_list(pull.repo.host, f"{pull.path}/comments")
           if c.get("pull_request_review_id") not in pending_ids]
    status: dict[int, tuple[bool, str | None]] = {}
    for page in get_pages(pull.repo.host, f"{pull.path}/ccr/review_threads"):
        status.update(ccr_resolution(page))
    by_id = {c["id"]: c for c in raw}

    def root(c: dict) -> int:
        seen = set()
        while c.get("in_reply_to_id") in by_id and c["id"] not in seen:
            seen.add(c["id"])
            c = by_id[c["in_reply_to_id"]]
        return c.get("in_reply_to_id") or c["id"]

    groups: dict[int, list[dict]] = {}
    for c in raw:
        groups.setdefault(root(c), []).append(c)
    threads = []
    for root_id, comments in groups.items():
        comments.sort(key=lambda c: (c.get("created_at") or "", c["id"]))
        first = by_id.get(root_id, comments[0])
        subject = (first.get("subject_type") or "line").upper()
        resolved, by = next((status[c["id"]] for c in [first, *comments] if c["id"] in status),
                            (None, None))
        threads.append({
            "id": root_id,
            "path": first.get("path"),
            "line": first.get("line"),
            "originalLine": first.get("original_line"),
            "startLine": first.get("start_line"),
            "side": first.get("side"),
            "subject": subject,
            "diffHunk": first.get("diff_hunk"),
            "resolved": resolved,
            "resolvedBy": by if resolved else None,
            "outdated": first.get("line") is None and subject != "FILE",
            "originalCommit": first.get("original_commit_id"),
            "truncated": False,
            "comments": [rest_comment(c) for c in comments],
        })
    return threads


def rest_review(node: dict) -> dict:
    return {
        "id": node["id"],
        "author": login(node.get("user")),
        "bot": is_bot(node.get("user")),
        "state": node["state"],
        "body": node.get("body") or "",
        "url": node.get("html_url"),
        "submittedAt": node.get("submitted_at"),
        "commit": node.get("commit_id"),
        "minimized": None,
    }


def authors_of(data: dict) -> dict[str, bool]:
    """Every author but a deleted account ("ghost"), and whether it is a GitHub App."""
    items = [c for t in data["threads"] for c in t["comments"]] + data["reviews"] + data["comments"]
    authors: dict[str, bool] = {}
    for item in items:
        authors[item["author"]] = authors.get(item["author"], False) or item["bot"]
    authors.pop("ghost", None)
    return authors


def pr_record(node: dict) -> dict:
    return {
        "number": node["number"],
        "url": node["html_url"],
        "title": node.get("title"),
        "author": login(node.get("user")),
        "state": "MERGED" if node.get("merged_at") else str(node.get("state", "")).upper(),
        "isDraft": bool(node.get("draft")),
        "headRefName": node["head"]["ref"],
        "headRefOid": node["head"]["sha"],
        "baseRefName": node["base"]["ref"],
        "headRepo": (node["head"].get("repo") or {}).get("full_name"),
    }


def permission(repo: Repo, login: str, bot: bool) -> dict:
    """One author's permission, as GitHub's collaborator permission API gives it. A 404 means no
    access. A lookup that fails has permission None and the error. A GitHub App is not a collaborator
    and is never looked up: GraphQL drops its [bot] suffix, so the lookup could read a user account of
    the same name."""
    if bot:
        return {"permission": "none", "bot": True, "error": None}
    try:
        answer = get(repo.host, f"{repo.path}/collaborators/{quote(login, safe='')}/permission")
    except GhError as exc:
        if "HTTP 404" in str(exc):
            return {"permission": "none", "bot": False, "error": None}
        return {"permission": None, "bot": False, "error": str(exc)}
    if isinstance(answer, dict) and isinstance(answer.get("permission"), str):
        return {"permission": answer["permission"], "bot": False, "error": None}
    return {"permission": None, "bot": False, "error": "GitHub's answer had no permission"}


def submitted(pull: Pull) -> tuple[list[dict], set[int]]:
    """Every submitted review over REST, and the ids of the viewer's pending ones."""
    raw = get_list(pull.repo.host, f"{pull.path}/reviews")
    return [r for r in raw if not pending(r)], {r["id"] for r in raw if pending(r)}


def conversation(pull: Pull) -> list[dict]:
    return [rest_comment(n) for n in get_list(pull.repo.host, f"{pull.repo.path}/issues/{pull.number}/comments")]


def feedback_rest(pull: Pull) -> dict:
    reviews, pending_ids = submitted(pull)
    return {
        "api": "rest",
        "threads": rest_threads(pull, pending_ids),
        "reviews": [rest_review(n) for n in reviews if (n.get("body") or "").strip()],
        "pendingReview": bool(pending_ids),
        "comments": conversation(pull),
    }


def feedback_graphql(pull: Pull) -> dict:
    reviews = paged(pull, "reviews")
    threads = [thread(complete(pull, n)) for n in paged(pull, "reviewThreads")]
    return {
        "api": "graphql",
        "threads": [t for t in threads if t["comments"]],
        "reviews": [review(n) for n in reviews if n["body"].strip() and not pending(n)],
        "pendingReview": any(pending(n) for n in reviews),
        "comments": [comment(n) for n in paged(pull, "comments")],
    }


def read_pr(args: argparse.Namespace) -> dict:
    _, node = read_pull(args.pr)
    return {"pr": {**pr_record(node), "body": node.get("body") or ""}}


def read_feedback(args: argparse.Namespace) -> dict:
    # Taken before the first read, so a comment created later is never counted as read.
    fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    pull, node = read_pull(args.pr)
    try:
        found = feedback_graphql(pull)
    except GraphQLRefused:
        found = feedback_rest(pull)
    data = {"fetchedAt": fetched_at, "api": found.pop("api"), "pr": pr_record(node), **found}
    if args.permissions:
        data["authors"] = {name: permission(pull.repo, name, bot) for name, bot in sorted(authors_of(data).items())}
        data["unverified"] = [name for name, got in data["authors"].items() if got["permission"] is None]
    return data


def read_reviews(args: argparse.Namespace) -> dict:
    pull, node = read_pull(args.pr)
    reviews, pending_ids = submitted(pull)
    return {"pr": pr_record(node), "reviews": [rest_review(n) for n in reviews], "pendingReview": bool(pending_ids)}


def read_comments(args: argparse.Namespace) -> dict:
    pull, node = read_pull(args.pr)
    _, pending_ids = submitted(pull)
    inline = [{**rest_comment(c), "path": c.get("path"), "line": c.get("line"),
               "originalLine": c.get("original_line"), "side": c.get("side"), "commit": c.get("commit_id"),
               "inReplyTo": c.get("in_reply_to_id")}
              for c in get_list(pull.repo.host, f"{pull.path}/comments")
              if c.get("pull_request_review_id") not in pending_ids]
    return {"pr": pr_record(node), "conversation": conversation(pull), "inline": inline}


def read_checks(args: argparse.Namespace) -> dict:
    pull, node = read_pull(args.pr)
    commit = args.commit or node["head"]["sha"]
    pages = get_pages(pull.repo.host, f"{pull.repo.path}/commits/{quote(commit, safe='')}/check-runs")
    try:
        runs = [run for page in pages for run in page["check_runs"]]
        total = pages[-1]["total_count"] if pages else 0
    except (KeyError, TypeError) as exc:
        raise GhError("unexpected REST response for the check runs") from exc
    if len(runs) < total:
        raise GhError(f"GitHub listed {len(runs)} of {total} check runs on {commit}")
    return {"pr": pr_record(node), "commit": commit, "checkRuns": [
        {"id": run["id"], "name": run["name"], "status": run["status"], "conclusion": run.get("conclusion"),
         "app": (run.get("app") or {}).get("slug"), "url": run.get("html_url"),
         "startedAt": run.get("started_at"), "completedAt": run.get("completed_at")} for run in runs]}


def names_package(text: str, package: str) -> bool:
    bare = package.lstrip("@")
    names = "|".join(re.escape(n) for n in (package, bare, bare.replace("/", "-")))
    return re.search(rf"(?<![a-z0-9])(?:{names})(?![a-z0-9])", text, re.I) is not None


def read_prs(args: argparse.Namespace) -> list[dict]:
    repo = args.repo or origin()[0]
    query = {"state": args.state}
    if args.head:
        query["head"] = f"{repo.owner}:{args.head}"
    if args.base:
        query["base"] = args.base
    return [{"number": pr["number"], "state": pr["state"], "merged_at": pr["merged_at"], "title": pr["title"],
             "head": pr["head"]["ref"], "headRepo": (pr["head"].get("repo") or {}).get("full_name"),
             "base": pr["base"]["ref"], "user": (pr["user"] or {}).get("login"), "draft": bool(pr.get("draft")),
             "url": pr["html_url"]}
            for pr in get_list(repo.host, f"{repo.path}/pulls?{urlencode(query)}")
            if not args.mentions
            or names_package(pr["title"], args.mentions) or names_package(pr["head"]["ref"], args.mentions)]


def repo_argument(text: str) -> Repo:
    if not re.fullmatch(r"(?:[\w.-]+/)?[\w.-]+/[\w.-]+", text):
        raise argparse.ArgumentTypeError(f"{text!r} must be [HOST/]OWNER/NAME")
    return Repo(*(["github.com"] + text.split("/"))[-3:])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="read.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    commands = {}
    for name, run in (("pr", read_pr), ("feedback", read_feedback), ("reviews", read_reviews),
                      ("comments", read_comments), ("checks", read_checks), ("prs", read_prs)):
        commands[name] = sub.add_parser(name)
        commands[name].set_defaults(run=run)
        if name != "prs":
            commands[name].add_argument("pr", metavar="PR")
    commands["feedback"].add_argument("--permissions", action="store_true")
    commands["checks"].add_argument("--commit")
    commands["prs"].add_argument("--repo", type=repo_argument)
    commands["prs"].add_argument("--state", choices=("open", "closed", "all"), default="open")
    for option in ("--head", "--base", "--mentions"):
        commands["prs"].add_argument(option)
    args = parser.parse_args(argv)
    try:
        result = args.run(args)
    except GhError as exc:
        print(f"read.py {args.command}: {exc}", file=sys.stderr)
        return 1
    except (KeyError, TypeError, AttributeError) as exc:
        print(f"read.py {args.command}: unexpected response from GitHub: {exc!r}", file=sys.stderr)
        return 1
    json.dump(result, sys.stdout, indent=2)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
