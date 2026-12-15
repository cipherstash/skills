#!/usr/bin/env python3
"""Find review-pr's own earlier review of the pinned commit on a pull request, so a retry never posts twice, and
name each of that review's replies that never reached the pull request.

Usage: gh api --paginate repos/<owner>/<repo>/pulls/<number>/reviews --hostname <host> > <reviews file>
       gh api --paginate repos/<owner>/<repo>/pulls/<number>/comments --hostname <host> > <comments file>
       python3 find_attestation.py --reviewed <pinned head sha> --login <posting login> \\
         --comments <comments file> < <reviews file>

  Reads the pull request's reviews as JSON on stdin: the arrays `gh api --paginate` prints, one page after another.
  --reviewed  the pinned head, as a full 40-character sha.
  --login     the account the run posts as (`gh api user --hostname <host> --jq .login`).
  --comments  a file holding the pull request's review comments, as the same kind of arrays. Read them after the
              reviews, so that no reply to a review in the first list is missed.

A review is review-pr's own review of the pinned commit when all of these hold:
  - its author is --login, and it is submitted, not PENDING;
  - its body has review-post's `## Review attestation` heading;
  - its `Reviewed `<sha>`` line names the pinned commit, by at least 7 characters of it. A summary-only
    attestation, posted when the head moved, names the pinned commit the same way;
  - its `Skills:` line names `review-pr`, which review-pr's handoff to review-post always lists. The name counts
    bare or as `company-skills:review-pr`, in backticks or not. Another plugin's `review-pr` does not count.

Output: JSON on stdout: {"found": false}, or {"found": true, "review": {id, html_url, login, commit_id, reviewed,
unposted_replies}} for the earliest match. `reviewed` is the pinned commit; `commit_id` is the commit GitHub anchored
the review to, which is the head at posting time and differs from it for a summary-only attestation.
`unposted_replies` has one line for each finding the review placed in reply that is not on the pull request, and is
empty when every reply posted. review-post posts the replies after the review, so the review cannot record one that
failed. It numbers them under the review's **In reply** heading, and ends each reply with `reply <n> of [review](<the
review's URL>)`. A reply counts as posted when --login wrote a comment ending with that number and this review's id. A
number that the **Findings** line counts and the list leaves out is reported as one whose finding is not known.

Exit status: 0 on success; 2 with a message on stderr for input that is not those JSON arrays or holds none of
them, a --comments file it cannot read, a --reviewed that is not a full sha, or an empty --login. A pull request with no
reviews is the array `[]`. Never prints "not found" for input it could not read.
Standard library only: no network, no Git.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

FULL_SHA = re.compile(r"[0-9a-f]{40}")
HEADING = re.compile(r"^## Review attestation\s*$", re.MULTILINE)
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
REPLY_FOOTER = re.compile(r"<sub>Source: .* · reply (\d+) of \[review\]\(\S*#pullrequestreview-(\d+)\)</sub>\s*$")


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


def unposted_replies(review: dict, comments: list[dict]) -> list[str]:
    """One line for each finding the review placed in reply that no reply on the pull request carries."""
    listed = listed_replies(review["body"])
    counted = COUNTED.search(review["body"])
    total = max([int(counted.group(1)) if counted else 0, *listed])
    posted = set()
    for comment in comments:
        footer = REPLY_FOOTER.search(str(comment.get("body") or ""))
        own = author(comment).lower() == author(review).lower()
        if footer and own and footer.group(2) == str(review.get("id")):
            posted.add(int(footer.group(1)))
    unlisted = "not found on the pull request, and the review does not list which finding it carries"
    return [f"reply {n} of {total}: {listed.get(n, unlisted)}" for n in range(1, total + 1) if n not in posted]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reviewed", required=True, help="the pinned head, a full sha")
    parser.add_argument("--login", required=True, help="the account the run posts as")
    parser.add_argument("--comments", required=True, help="a file holding the pull request's review comments")
    args = parser.parse_args(argv)
    reviewed = args.reviewed.strip().lower()
    login = args.login.strip().lstrip("@")
    try:
        if not FULL_SHA.fullmatch(reviewed):
            raise InputError(f"--reviewed must be a full 40-character sha, not {args.reviewed!r}")
        if not login:
            raise InputError("--login must name the posting account")
        reviews = read_pages(sys.stdin.read(), "reviews")
        try:
            comments_text = Path(args.comments).read_text(encoding="utf-8")
        except (OSError, ValueError) as err:
            raise InputError(f"--comments cannot be read: {err}") from None
        comments = read_pages(comments_text, "review comments")
    except InputError as err:
        print(f"find_attestation.py: {err}", file=sys.stderr)
        return 2
    out: dict = {"found": False}
    for review in reviews:
        if is_own_attestation(review, reviewed, login):
            out = {
                "found": True,
                "review": {
                    "id": review.get("id"),
                    "html_url": review.get("html_url"),
                    "login": author(review),
                    "commit_id": review.get("commit_id"),
                    "reviewed": reviewed,
                    "unposted_replies": unposted_replies(review, comments),
                },
            }
            break
    json.dump(out, sys.stdout)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
