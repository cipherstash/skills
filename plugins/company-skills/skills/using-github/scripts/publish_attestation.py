#!/usr/bin/env python3
"""Submit a review-pr attestation under GitHub's one-pending-review guard.

Return JSON with posted and reviews_before on success, draft_rejected on create HTTP 422,
or the blocking lookup result. An uncertain write exits 2 without repeating the write.
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _github import GhError, get, gh  # noqa: E402
from find_attestation import FULL_SHA, InputError, author, blocked, entries, lookup, main  # noqa: E402


def publish(pull, path, reviews, reviewed, base, login, request_left_out, kept):
    """Stage a private, exclusive GitHub pending review and submit it only after rechecking."""
    def find(items):
        return lookup(items, reviewed, base, login, request_left_out, kept, pull)

    def read_head():
        current = get(host, pull.path)
        head = current.get("head") if isinstance(current, dict) else None
        actual = head.get("sha") if isinstance(head, dict) else None
        if not isinstance(actual, str) or not FULL_SHA.fullmatch(actual):
            raise GhError("GitHub did not return a full PR head SHA")
        return actual

    earlier = find(reviews)
    if blocked(earlier):
        return earlier
    host = pull.repo.host
    endpoint = f"{pull.path}/reviews"
    path = Path(path)
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or payload.pop("event", None) != "COMMENT":
        raise InputError("Expected a COMMENT review payload")
    commit = payload.get("commit_id")
    if not isinstance(commit, str) or not FULL_SHA.fullmatch(commit):
        raise InputError("Expected a full commit_id in the review payload")
    draft_review = {"id": 0, "body": payload.get("body"), "user": {"login": login}}
    if not lookup([draft_review], reviewed, base, login, request_left_out, kept)["found"]:
        raise InputError("Review payload does not cover the requested comparison and dimensions")
    actual = read_head()
    if actual != commit:
        raise GhError(f"Expected PR head {commit}, got {actual}")
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent) as pending_payload:
        json.dump(payload, pending_payload)
        pending_payload.flush()
        try:
            draft = gh("api", "--method", "POST", endpoint, "--hostname", host, "--input", pending_payload.name)
        except GhError as err:
            # An uncertain create may have acquired the slot. Never retry it.
            if not re.search(r"\bHTTP 422\b", str(err)):
                raise
            earlier = find(entries(pull, "reviews"))
            if blocked(earlier):
                return earlier
            return {"found": False, "draft_rejected": str(err)}
    review_id = draft.get("id") if isinstance(draft, dict) else None
    if type(review_id) is not int or review_id <= 0 or draft.get("state") != "PENDING" or author(draft).lower() != login.lower():
        raise GhError("GitHub did not confirm the pending review; check the PR before another attempt")
    pending = f"{endpoint}/{review_id}"
    try:
        latest = entries(pull, "reviews")
        earlier = find(latest)
        actual = read_head() if not blocked(earlier) else commit
        if blocked(earlier) or actual != commit:
            gh("api", "--method", "DELETE", pending, "--hostname", host)
    except GhError as err:
        raise GhError(f"Pending review {review_id} was staged; inspect it in GitHub before retrying: {err}") from err

    if blocked(earlier):
        return earlier
    if actual != commit:
        raise GhError(f"Expected PR head {commit}, got {actual}")

    def submitted(value):
        return (isinstance(value, dict) and value.get("id") == review_id and value.get("state") == "COMMENTED"
                and author(value).lower() == login.lower() and value.get("commit_id") == commit
                and isinstance(value.get("html_url"), str) and bool(value["html_url"]))

    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent) as submission:
            json.dump({"body": payload["body"], "event": "COMMENT"}, submission)
            submission.flush()
            posted = gh("api", "--method", "POST", f"{pending}/events", "--hostname", host,
                        "--input", submission.name)
        if not submitted(posted):
            raise GhError("GitHub did not confirm submission")
    except GhError as err:
        try:
            posted = get(host, pending)
        except GhError as read_error:
            raise GhError(f"Cannot establish submission of review {review_id}: {err}; {read_error}") from err
        if not submitted(posted):
            raise GhError(f"Cannot establish submission of review {review_id}: {err}") from err
    return {"found": False, "posted": posted, "reviews_before": [
        item["id"] for item in latest if isinstance(item.get("id"), int) and item.get("state") != "PENDING"
    ]}


if __name__ == "__main__":
    sys.exit(main(publisher=publish, description=__doc__))
