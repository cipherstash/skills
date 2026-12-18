#!/usr/bin/env python3
"""Classify a read of CI after a PR description edit. Read one JSON object on stdin."""

import json
import re
import sys
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime


def timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def classify(data):
    if data["currentHead"] != data["head"]:
        return {"state": "unverified", "waitingFor": []}
    expected = data["expected"]
    if expected is None:
        return {"state": "unknown", "waitingFor": []}
    if "providerDate" in data:
        cutoff = parsedate_to_datetime(data["providerDate"])
        if cutoff.tzinfo is None:
            raise ValueError("providerDate must include a timezone")
    else:
        cutoff = timestamp(data["beforeWrite"])
    latest = {}
    for run in data["runs"]:
        check, run_id = run["check"], run["id"]
        created_at = run["createdAt"]
        created = timestamp(created_at)
        fraction = re.search(r"[.,](\d+)", created_at)
        digits = len(fraction[1]) if fraction else 0
        # The provider can truncate a run created just after the checkpoint.
        resolution = timedelta(microseconds=10 ** max(0, 6 - digits))
        if run_id in data["baseline"].get(check, []) or cutoff - created >= resolution:
            continue
        if check not in latest or (created, run_id) > latest[check][0]:
            latest[check] = ((created, run_id), run)

    if not expected and not latest:
        return {"state": "not triggered", "waitingFor": []}
    waiting = set(expected) | latest.keys()
    failed = False
    for check, (_, run) in latest.items():
        if run["status"] == "completed":
            waiting.discard(check)
            failed |= run["conclusion"] not in ("success", "neutral", "skipped")
    state = "failed" if failed else "pending" if waiting else "passed"
    return {"state": state, "waitingFor": sorted(waiting)}


def main():
    try:
        result = classify(json.load(sys.stdin))
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        print(f"post_edit_ci.py: invalid CI evidence: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
