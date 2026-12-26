#!/usr/bin/env python3
"""Read a pull request, or a repository's pull requests, from GitHub. Writes nothing to GitHub.

Usage:
  read.py pr <PR> [--fresh-base]          the pull request and optionally its live base branch tip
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
          baseRefName, baseRefOid, headRepo (owner/name, or null when the fork was deleted), and body.
          --fresh-base adds baseBranchOid from the current base ref of an open pull request.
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

Everything comes from REST except whether a review thread is resolved, which REST does not give. For that, feedback
tries GraphQL, and where the host refuses it, as Claude Code cloud sessions and routines do, the endpoint that Claude
Code's GitHub proxy adds. resolvedBy is null when the proxy answers. Every other field is the same on both routes.
When neither gives every thread's state, feedback fails.

feedback writes:
  fetchedAt when the fetch started, in UTC on this machine's clock, to the
            second (2026-12-10T04:05:06Z): a comment created after it may
            be one this fetch did not read
  pr        as under pr, without body
  threads   inline review threads: id (the REST id of the thread's first
            comment, which resolve_threads.py takes), path, line (null once
            outdated), originalLine and originalCommit (where the first comment was written), startLine,
            side (RIGHT: the PR's version; LEFT: a line the PR deleted, in
            the base), subject (LINE, or FILE for a whole-file comment with
            no line), diffHunk (the diff the first comment was written on,
            for when originalCommit is gone), resolved, resolvedBy,
            outdated, truncated (always false, since every comment is read),
            comments
  reviews   submitted reviews with a non-empty body: id, author, bot,
            state, body, url, submittedAt, commit
  comments  conversation comments: id, author, bot, body, url, createdAt
  pendingReview  true when the viewer has an unsubmitted review; its
            body and comments are excluded everywhere above

With --permissions, also:
  authors   one entry per author login above: permission (admin, write,
            read or none, from REST repos/<owner>/<name>/collaborators/
            <login>/permission; a 404 is none; null when the lookup
            failed), bot, and error (gh's error for a failed lookup, or
            null). A GitHub App (bot) is not a collaborator, so it is
            never looked up and has none. A deleted account ("ghost") is
            left out.
  unverified the logins whose permission is null

Each thread comment carries id (REST id, for replies), author, bot (true
for a GitHub App account), body, url, createdAt. A deleted account
appears as author "ghost".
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
from _github import (GhError, GraphQLRefused, Pull, Repo, get, get_list, get_pages, graphql_threads,  # noqa: E402
                     group_threads, origin, read_pull)


def is_bot(actor: dict | None) -> bool:
    """True for a GitHub App account: type Bot, or a [bot] login."""
    return bool(actor) and (actor.get("type") == "Bot" or str(actor.get("login", "")).endswith("[bot]"))


def login(actor: dict | None) -> str:
    return actor["login"] if actor else "ghost"


def pending(review: dict | None) -> bool:
    return bool(review) and review.get("state") == "PENDING"


def ccr_resolution(data) -> dict[int, tuple[bool, str | None]]:
    """Map proxy comment IDs to their thread's (resolved, resolvedBy).

    The observed response is a list of threads with resolved, outdated, path, line and comment_ids.
    The proxy omits the resolver. feedback fails if any thread's state is missing.
    """
    if not isinstance(data, list):
        raise GhError("unexpected response from the proxy's review_threads endpoint")
    status: dict[int, tuple[bool, str | None]] = {}
    for thread in data:
        if not isinstance(thread, dict):
            raise GhError("unexpected thread from the proxy's review_threads endpoint")
        resolved = thread.get("resolved")
        comment_ids = thread.get("comment_ids")
        if not isinstance(resolved, bool) or not isinstance(comment_ids, list):
            raise GhError("expected boolean resolved and a comment_ids list in the proxy's review thread")
        for comment_id in comment_ids:
            if type(comment_id) is not int:
                raise GhError("expected an integer comment ID in the proxy's review thread")
            status[comment_id] = (resolved, None)
    return status


def comment(node: dict) -> dict:
    return {
        "id": node["id"],
        "author": login(node.get("user")),
        "bot": is_bot(node.get("user")),
        "body": node.get("body") or "",
        "url": node.get("html_url"),
        "createdAt": node.get("created_at"),
    }


def thread_states(pull: Pull) -> dict[int, tuple[bool, str | None]]:
    """Each review thread's (resolved, resolvedBy), by the id of a comment in it."""
    try:
        return {key: (node["isResolved"], login(node["resolvedBy"]) if node["resolvedBy"] else None)
                for key, node in graphql_threads(pull).items()}
    except GraphQLRefused:
        states: dict[int, tuple[bool, str | None]] = {}
        try:
            for page in get_pages(pull.repo.host, f"{pull.path}/ccr/review_threads"):
                states.update(ccr_resolution(page))
        except GhError as exc:
            raise GhError("cannot read whether the review threads are resolved. GraphQL is refused here, and the "
                          f"endpoint that Claude Code's GitHub proxy adds failed: {exc}") from exc
        return states


def thread(thread_id: int, comments: list[dict], states: dict[int, tuple[bool, str | None]]) -> dict:
    first = comments[0]
    subject = (first.get("subject_type") or "line").upper()
    state = next((states[c["id"]] for c in comments if c["id"] in states), None)
    if state is None:
        raise GhError(f"GitHub did not say whether the review thread {first.get('html_url')} is resolved")
    resolved, by = state
    return {
        "id": thread_id,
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
        "comments": [comment(c) for c in comments],
    }


def review(node: dict) -> dict:
    return {
        "id": node["id"],
        "author": login(node.get("user")),
        "bot": is_bot(node.get("user")),
        "state": node["state"],
        "body": node.get("body") or "",
        "url": node.get("html_url"),
        "submittedAt": node.get("submitted_at"),
        "commit": node.get("commit_id"),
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
    access. A lookup that fails has permission None and the error. A GitHub App is not a collaborator,
    so it is never looked up."""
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
    return [comment(n) for n in get_list(pull.repo.host, f"{pull.repo.path}/issues/{pull.number}/comments")]


def inline_comments(pull: Pull, pending_ids: set[int]) -> list[dict]:
    """Every inline comment but those in the viewer's pending review."""
    return [c for c in get_list(pull.repo.host, f"{pull.path}/comments")
            if c.get("pull_request_review_id") not in pending_ids]


def read_pr(args: argparse.Namespace) -> dict:
    pull, node = read_pull(args.pr)
    record = {**pr_record(node), "baseRefOid": node["base"].get("sha"), "body": node.get("body") or ""}
    if args.fresh_base and record["state"] == "OPEN":
        branch = quote(record["baseRefName"], safe="/")
        ref = get(pull.repo.host, f"{pull.repo.path}/git/ref/heads/{branch}")
        target = ref["object"]
        sha = target["sha"]
        if target.get("type") != "commit" or not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise GhError("Expected a full commit SHA from the current base branch")
        current = pr_record(get(pull.repo.host, pull.path))
        if any(current[field] != record[field] for field in ("state", "baseRefName", "headRefOid")):
            raise GhError("Pull request changed while reading the current base branch")
        record["baseBranchOid"] = sha
    return {"pr": record}


def read_feedback(args: argparse.Namespace) -> dict:
    # Taken before the first read, so a comment created later is never counted as read.
    fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    pull, node = read_pull(args.pr)
    reviews, pending_ids = submitted(pull)
    # The states come after the comments, so that every thread the comments name has one.
    groups = group_threads(inline_comments(pull, pending_ids))
    states = thread_states(pull)
    data = {
        "fetchedAt": fetched_at,
        "pr": pr_record(node),
        "threads": [thread(key, comments, states) for key, comments in groups.items()],
        "reviews": [review(n) for n in reviews if (n.get("body") or "").strip()],
        "pendingReview": bool(pending_ids),
        "comments": conversation(pull),
    }
    if args.permissions:
        data["authors"] = {name: permission(pull.repo, name, bot) for name, bot in sorted(authors_of(data).items())}
        data["unverified"] = [name for name, got in data["authors"].items() if got["permission"] is None]
    return data


def read_reviews(args: argparse.Namespace) -> dict:
    pull, node = read_pull(args.pr)
    reviews, pending_ids = submitted(pull)
    return {"pr": pr_record(node), "reviews": [review(n) for n in reviews], "pendingReview": bool(pending_ids)}


def read_comments(args: argparse.Namespace) -> dict:
    pull, node = read_pull(args.pr)
    _, pending_ids = submitted(pull)
    inline = [{**comment(c), "path": c.get("path"), "line": c.get("line"),
               "originalLine": c.get("original_line"), "side": c.get("side"), "commit": c.get("commit_id"),
               "inReplyTo": c.get("in_reply_to_id")}
              for c in inline_comments(pull, pending_ids)]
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
    commands["pr"].add_argument("--fresh-base", action="store_true")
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
