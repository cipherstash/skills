#!/usr/bin/env python3
"""Find review-pr's own earlier review of the pinned commit on a pull request, so a retry never posts twice.

Usage: gh api --paginate repos/<owner>/<repo>/pulls/<number>/reviews \\
         | python3 find_attestation.py --reviewed <pinned head sha> --login <posting login>

  Reads the pull request's reviews as JSON on stdin: the arrays `gh api --paginate` prints, one page after another.
  --reviewed  the pinned head, as a full 40-character sha.
  --login     the account the run posts as (`gh api user --jq .login`).

A review is review-pr's own review of the pinned commit when all of these hold:
  - its author is --login, and it is submitted, not PENDING;
  - its body has review-post's `## Review attestation` heading;
  - its `Reviewed `<sha>`` line names the pinned commit, by at least 7 characters of it. A summary-only
    attestation, posted when the head moved, names the pinned commit the same way;
  - its `Skills:` line names `review-pr`, which review-pr's handoff to review-post always lists. The name counts
    bare or as `company-skills:review-pr`, in backticks or not. Another plugin's `review-pr` does not count.

Output: JSON on stdout: {"found": false}, or {"found": true, "review": {id, html_url, login, commit_id, reviewed}}
for the earliest match. `reviewed` is the pinned commit; `commit_id` is the commit GitHub anchored the review to,
which is the head at posting time and differs from it for a summary-only attestation.

Exit status: 0 on success; 2 with a message on stderr for input that is not those JSON arrays of reviews or holds
none of them, a --reviewed that is not a full sha, or an empty --login. A pull request with no
reviews is the array `[]`. Never prints "not found" for input it could not read.
Standard library only: no network, no Git.
"""

from __future__ import annotations

import argparse
import json
import re
import sys

FULL_SHA = re.compile(r"[0-9a-f]{40}")
HEADING = re.compile(r"^## Review attestation\s*$", re.MULTILINE)
REVIEWED = re.compile(r"^Reviewed `([0-9a-f]{7,40})`", re.MULTILINE)
SKILLS = re.compile(r"^Skills: (.*)$", re.MULTILINE)
# review-pr as a whole name in the Skills line: bare or as `company-skills:review-pr`, in backticks or not, so
# `review-pr-lite`, `pre-review-pr`, or another plugin's `review-pr` never count.
REVIEW_PR = re.compile(r"(?:^|[\s,`])(?:company-skills:)?review-pr`?(?=$|[\s,`])")


class InputError(Exception):
    pass


def read_reviews(text: str) -> list[dict]:
    """Read the JSON arrays `gh api --paginate` prints, one page after another, as one list."""
    decoder = json.JSONDecoder()
    reviews: list[dict] = []
    pages = 0
    pos = 0
    while True:
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if pos == len(text):
            if not pages:
                raise InputError("the input holds no page of reviews")
            return reviews
        try:
            page, pos = decoder.raw_decode(text, pos)
        except json.JSONDecodeError as err:
            raise InputError(f"the reviews are not JSON: {err}") from None
        if not isinstance(page, list) or not all(isinstance(r, dict) for r in page):
            raise InputError("each page of reviews must be a JSON array of review objects")
        reviews.extend(page)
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reviewed", required=True, help="the pinned head, a full sha")
    parser.add_argument("--login", required=True, help="the account the run posts as")
    args = parser.parse_args(argv)
    reviewed = args.reviewed.strip().lower()
    login = args.login.strip().lstrip("@")
    try:
        if not FULL_SHA.fullmatch(reviewed):
            raise InputError(f"--reviewed must be a full 40-character sha, not {args.reviewed!r}")
        if not login:
            raise InputError("--login must name the posting account")
        reviews = read_reviews(sys.stdin.read())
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
                },
            }
            break
    json.dump(out, sys.stdout)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
