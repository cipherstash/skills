#!/usr/bin/env python3
"""Find review-pr's own earlier review of the pinned comparison on a pull request, so a retry never posts twice, and
name each of that review's replies that never reached the pull request.

Usage: python3 find_attestation.py --pr <PR URL> --reviewed <full head sha> --base <full base sha> [--reviewers <dimension,...>]

  With --pr, use authenticated gh 2.48+ to read the posting account and every page of reviews.
  Return the posting login as login even on a miss. Read comments only after a match. Return the matching review's body for the caller to assess.
  A failed account or reviews read exits 2. A failed comments read returns the match with
  review.comments_error and null unposted_replies. Without --reviewers require a whole review.

Offline usage: gh api --paginate repos/<owner>/<repo>/pulls/<number>/reviews --hostname <host> > <reviews file>
       python3 find_attestation.py --reviewed <pinned head sha> --base <pinned base sha> --login <posting login> \\
         [--reviewers <reviewer,...> | --left-out <reviewer,...>] [--comments <comments file>] < <reviews file>

  Reads the pull request's reviews as JSON on stdin: the arrays `gh api --paginate` prints, one page after another.
  --reviewed  the pinned head, as a full 40-character sha.
  --base      the pinned base branch tip, as a full 40-character sha.
  --login     the account the run posts as (`gh api user --hostname <host> --jq .login`).
  --reviewers the reviewers this run's request kept, such as the `dimension` of each `reviewers` entry of
              review-pr's select_reviewers.py, comma-separated, for a request narrowed with `only`. Leave it and
              --left-out out for a request for a whole review.
  --left-out  the reviewers this run's request left out, comma-separated. It cannot be given with --reviewers.
  --comments  a file holding the pull request's review comments, as the same kind of arrays, from
              `gh api --paginate repos/<owner>/<repo>/pulls/<number>/comments --hostname <host>`. Run the script
              without it first, and read the comments only when it finds a review, after the reviews, so that no
              reply to a review in the first list is missed. Then run it again with them.

A review covers review-pr's pinned comparison when all of these hold:
  - its author is --login, and it is submitted, not PENDING;
  - its body has review-post's `## Review attestation` heading;
  - its `Reviewed `<sha>`` line names the pinned commit, by at least 7 characters of it. A summary-only
    attestation, posted when the head moved, names the pinned commit the same way;
  - its `Reviewed base:` line gives the full pinned base SHA;
  - its `Skills:` line names `review-pr`, which review-pr's handoff to review-post always lists. The name counts
    bare or as `company-skills:review-pr`, in backticks or not. Another plugin's `review-pr` does not count;
  - it covers this run's request: its **Left out by request** section names none of --reviewers, or, without
    --reviewers, names only reviewers in --left-out. For --reviewers, a Reviewers: line must list each requested
    reviewer when present, and requests for generic dimensions require that line. A section that cannot be read,
    because its count differs from its
    `- `<name>`` bullets or a bullet names no reviewer, leaves the coverage unclear, so the review does not count.
    The section heading counts only at the start of a line, so a bullet that quotes it is not the section.

Output: JSON on stdout: {"found": false}, or {"found": true, "review": {id, html_url, login, commit_id, reviewed,
base, left_out, unposted_replies}} for a unique match. Multiple matches return `found: false` and an `ambiguous` list and must stop posting. `reviewed` is the pinned commit; `commit_id` is the commit GitHub
anchored the review to, which is the head at posting time and differs from it for a summary-only attestation.
A miss includes `unknown_coverage` with the first candidate review’s id, URL and login when its base
cannot be verified. This miss must not authorize another post. A definite match takes precedence.
`base` is the verified pinned base. `left_out` lists the reviewers the review's request left out.
`unposted_replies` is null without --comments. Otherwise it has one line for each finding the review placed in reply
that is not on the pull request, and is empty when every reply posted. review-post posts the replies after the
review, so the review cannot record one that failed. It numbers them under the review's **In reply** heading, with
the comment each adds to, and each reply's source line ends `reply <n> of [review](<the review's URL>)`. A reply
counts as posted when --login wrote a comment with that source line on a line of its own, carrying that number and
this review's id, on the thread of the comment the list gives for it, or on any thread when that comment is no longer
on the pull request. A number that the **Findings** line counts and the list leaves out is reported as one whose
finding is not known.

Exit status: 0 on success; 2 with a message on stderr for input that is not those JSON arrays or holds none of
them, a --comments file it cannot read, a --reviewed or --base that is not a full sha, an empty --login, a --reviewers that names
no reviewer, or --reviewers given with --left-out. A pull request with no
reviews is the array `[]`. Never prints "not found" for input it could not read.
Offline mode needs only the standard library.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _github import GhError, Pull, get, get_pages, pull_from_url  # noqa: E402

FULL_SHA = re.compile(r"[0-9a-f]{40}")
HEADING = re.compile(r"^## Review attestation\s*$", re.MULTILINE)
BASE_LINE = re.compile(r"^Reviewed base: (.*)$", re.MULTILINE)
REVIEWED = re.compile(r"^Reviewed `([0-9a-f]{7,40})`", re.MULTILINE)
SKILLS = re.compile(r"^Skills: (.*)$", re.MULTILINE)
# review-pr as a whole name in the Skills line: bare or as `company-skills:review-pr`, in backticks or not, so
# `review-pr-lite`, `pre-review-pr`, or another plugin's `review-pr` never count.
REVIEW_PR = re.compile(r"(?:^|[\s,`])(?:company-skills:)?review-pr`?(?=$|[\s,`])")
# review-post numbers the findings it places in reply under this heading, and ends each reply with its number and a
# link to the review, so a reply that never posted is the number no reply carries.
COUNTED = re.compile(r"^\*\*Findings \(\d+\):\*\*.*?\b(\d+) in reply\b", re.MULTILINE)
IN_REPLY = re.compile(r"\*\*In reply \(\d+\)")
IN_REPLY_ITEM = re.compile(r"(\d+)\. (.+)")
# review-post lists the reviewers a request left out under this heading, one `- `<name>`` bullet each.
LEFT_OUT = re.compile(r"^\*\*Left out by request \((\d+)\):\*\*", re.MULTILINE)
LEFT_OUT_ITEM = re.compile(r"- `([^`]+)`.*")
# The review comment a listed reply adds to, from its target URL.
TARGET = re.compile(r"#discussion_r(\d+)\)")
# The source line counts on a line of its own anywhere in the comment, because a host can add a line after it. A
# quoted copy starts with `>`, so it does not count.
REPLY_FOOTER = re.compile(
    r"^<sub>Source: .* · reply (\d+) of \[review\]\(\S*#pullrequestreview-(\d+)\)</sub>[ \t]*\r?$", re.MULTILINE)


class InputError(Exception):
    pass


def read_pages(text: str, kind: str) -> list[dict]:
    """Read the JSON arrays `gh api --paginate` prints, one page after another, as one list. Errors call them kind."""
    decoder = json.JSONDecoder()
    items: list[dict] = []
    pages = 0
    pos = 0
    while True:
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if pos == len(text):
            if not pages:
                raise InputError(f"the input holds no page of {kind}")
            return items
        try:
            page, pos = decoder.raw_decode(text, pos)
        except json.JSONDecodeError as err:
            raise InputError(f"the {kind} are not JSON: {err}") from None
        if not isinstance(page, list) or not all(isinstance(r, dict) for r in page):
            raise InputError(f"each page of {kind} must be a JSON array of objects")
        items.extend(page)
        pages += 1


def author(review: dict) -> str:
    user = review.get("user")
    return str(user.get("login") or "") if isinstance(user, dict) else ""


def is_own_attestation(review: dict, reviewed: str, login: str) -> bool:
    if author(review).lower() != login.lower() or review.get("state") == "PENDING":
        return False
    body = review.get("body")
    if not isinstance(body, str) or not HEADING.search(body):
        return False
    named = REVIEWED.search(body)
    skills = SKILLS.search(body)
    if not named or not reviewed.startswith(named.group(1)):
        return False
    return bool(skills) and bool(REVIEW_PR.search(skills.group(1)))


def listed_replies(body: str) -> dict[int, str]:
    """The findings the attestation lists under **In reply**, by their number."""
    listed: dict[int, str] = {}
    in_section = False
    for line in body.splitlines():
        item = IN_REPLY_ITEM.fullmatch(line.strip())
        if IN_REPLY.match(line):
            in_section = True
        elif in_section and item:
            listed[int(item.group(1))] = item.group(2)
        elif line.strip():
            in_section = False
    return listed


def left_out(body: str) -> list[str] | None:
    """The reviewers the review's Left out by request section names, or None when that section cannot be read."""
    headings = list(LEFT_OUT.finditer(body))
    if not headings:
        return []
    if len(headings) > 1:
        return None
    names: list[str] = []
    for line in body[headings[0].end():].splitlines()[1:]:
        line = line.strip()
        if not line:
            continue
        if not line.startswith("- "):
            break
        item = LEFT_OUT_ITEM.fullmatch(line)
        if not item:
            return None
        names.append(item.group(1).strip().lower())
    return names if len(names) == int(headings[0].group(1)) else None


def covers(review: dict, request_left_out: set[str], kept: set[str] | None = None) -> bool:
    """Whether the review left out no reviewer that this run's request kept.

    kept names those reviewers; without it, every reviewer outside request_left_out is kept.
    """
    names = left_out(review["body"])
    if names is None:
        return False
    if kept is None:
        return set(names) <= request_left_out
    selected = re.findall(r"^Reviewers: (.+)$", review["body"], re.MULTILINE)
    if len(selected) > 1:
        return False
    if selected:
        covered = {name.strip() for name in selected[0].split(",")}
        if not kept <= covered:
            return False
    elif any(name.startswith("generic-") for name in kept):
        return False
    return not set(names) & kept


def thread(comment_id: int, by_id: dict[int, dict]) -> int:
    """The id of the first comment of the thread holding comment_id: a reply's in_reply_to_id, else its own id."""
    first = by_id[comment_id].get("in_reply_to_id")
    return first if isinstance(first, int) else comment_id


def unposted_replies(review: dict, comments: list[dict]) -> list[str]:
    """One line for each finding the review placed in reply that no reply on the pull request carries.

    A reply counts only on the thread of the comment the review lists for it. One the list gives no target for counts
    on any thread.
    """
    listed = listed_replies(review["body"])
    counted = COUNTED.search(review["body"])
    total = max([int(counted.group(1)) if counted else 0, *listed])
    by_id = {c["id"]: c for c in comments if isinstance(c.get("id"), int)}
    targets = {n: int(t.group(1)) for n, text in listed.items() if (t := TARGET.search(text))}
    posted = set()
    for comment in comments:
        if author(comment).lower() != author(review).lower():
            continue
        for footer in REPLY_FOOTER.finditer(str(comment.get("body") or "")):
            number = int(footer.group(1))
            if footer.group(2) != str(review.get("id")):
                continue
            target = targets.get(number)
            # A target no longer on the pull request leaves its thread unknown, so the reply counts on any thread.
            if target is None or target not in by_id or comment.get("in_reply_to_id") == thread(target, by_id):
                posted.add(number)
    unlisted = "not found on the pull request, and the review does not list which finding it carries"
    return [f"reply {n} of {total}: {listed.get(n, unlisted)}" for n in range(1, total + 1) if n not in posted]


def entries(pull: Pull, kind: str) -> list[dict]:
    pages = get_pages(pull.repo.host, f"{pull.path}/{kind}")
    if not pages or not all(isinstance(page, list) for page in pages):
        raise GhError(f"Expected pages of {kind}")
    items = [item for page in pages for item in page]
    if not all(isinstance(item, dict) for item in items):
        raise GhError(f"Invalid entry in {kind}")
    return items


def lookup(reviews, reviewed, base, login, request_left_out, kept, pull=None, comments=None):
    out: dict = {"found": False}
    matches = {}
    for review in reviews:
        if not is_own_attestation(review, reviewed, login) or not covers(review, request_left_out, kept):
            continue
        base_lines = BASE_LINE.findall(review["body"])
        named_base = re.fullmatch(r"`([0-9a-f]{40})`[ \t]*\r?", base_lines[0]) if len(base_lines) == 1 else None
        if not named_base:
            out.setdefault("unknown_coverage", {
                "id": review.get("id"), "html_url": review.get("html_url"), "login": author(review),
            })
            continue
        if named_base.group(1) != base:
            continue

        matches[review.get("id")] = review
    if len(matches) > 1:
        return {"found": False, "ambiguous": [
            {"id": review["id"], "html_url": review.get("html_url"), "login": author(review)}
            for review in matches.values()
        ]}
    if not matches:
        return out
    review = next(iter(matches.values()))
    out = {
        "found": True,
        "review": {
            "id": review.get("id"),
            "html_url": review.get("html_url"),
            "login": author(review),
            "commit_id": review.get("commit_id"),
            "reviewed": reviewed,
            "base": base,
            "left_out": left_out(review["body"]),
            "unposted_replies": None if comments is None else unposted_replies(review, comments),
        },
    }
    if pull:
        out["review"]["body"] = review["body"]
        try:
            comments = entries(pull, "comments")
        except GhError as err:
            out["review"]["comments_error"] = str(err)
        else:
            out["review"]["unposted_replies"] = unposted_replies(review, comments)
    return out


def blocked(result):
    return result["found"] or "unknown_coverage" in result or "ambiguous" in result


def main(argv: list[str] | None = None, *, publisher=None, description=None) -> int:
    parser = argparse.ArgumentParser(description=description or " ".join(__doc__.split("\n\n", 1)[0].split()))
    parser.add_argument("--reviewed", required=True, help="the pinned head, a full sha")
    parser.add_argument("--base", required=True, help="the pinned base, a full sha")
    if publisher:
        parser.add_argument("--pr", required=True, help="the GitHub pull request URL")
        parser.add_argument("--payload", required=True, help="path to the prepared COMMENT review JSON")
    else:
        source = parser.add_mutually_exclusive_group(required=True)
        source.add_argument("--pr", help="read the PR URL with gh, including replies after a match")
        source.add_argument("--login", help="the account the run posts as")
        parser.add_argument("--comments", help="a file holding the pull request's review comments")
    parser.set_defaults(login=None, comments=None)
    narrowed = parser.add_mutually_exclusive_group()
    narrowed.add_argument("--reviewers",
                          help="the reviewers this run's request kept, comma-separated")
    narrowed.add_argument("--left-out", default="",
                          help="the reviewers this run's request left out, comma-separated; none for a whole review")
    args = parser.parse_args(argv)
    reviewed = args.reviewed.strip().lower()
    base = args.base.strip().lower()
    if args.pr is not None and args.comments is not None:
        parser.error("--comments is only for saved reviews with --login")
    pull = None
    try:
        if not FULL_SHA.fullmatch(reviewed):
            raise InputError(f"--reviewed must be a full 40-character sha, not {args.reviewed!r}")
        if not FULL_SHA.fullmatch(base):
            raise InputError(f"--base must be a full 40-character sha, not {args.base!r}")
        kept = None if args.reviewers is None else {n.strip().lower() for n in args.reviewers.split(",") if n.strip()}
        if kept is not None and not kept:
            raise InputError("--reviewers must name at least one reviewer")
        login = args.login
        if args.pr is not None:
            pull = pull_from_url(args.pr)
            account = get(pull.repo.host, "user")
            login = account.get("login") if isinstance(account, dict) else None
        if not isinstance(login, str) or not login.strip().lstrip("@"):
            raise InputError("Expected a posting login from GitHub or --login")
        login = login.strip().lstrip("@")
        reviews = entries(pull, "reviews") if pull else read_pages(sys.stdin.read(), "reviews")
        comments = None
        if args.comments is not None:
            try:
                comments_text = Path(args.comments).read_text(encoding="utf-8")
            except (OSError, ValueError) as err:
                raise InputError(f"--comments cannot be read: {err}") from None
            comments = read_pages(comments_text, "review comments")
    except (InputError, GhError) as err:
        print(f"{parser.prog}: {err}", file=sys.stderr)
        return 2
    request_left_out = {name.strip().lower() for name in args.left_out.split(",") if name.strip()}
    try:
        out = (publisher(pull, args.payload, reviews, reviewed, base, login, request_left_out, kept)
               if publisher else lookup(reviews, reviewed, base, login, request_left_out, kept, pull, comments))
    except (GhError, InputError, OSError, ValueError) as err:
        print(f"{parser.prog}: {err}", file=sys.stderr)
        return 2
    if pull:
        out["login"] = login
    json.dump(out, sys.stdout)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
