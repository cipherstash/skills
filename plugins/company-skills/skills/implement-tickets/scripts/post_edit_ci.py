#!/usr/bin/env python3
"""Classify a read of CI after a PR description edit. Read one JSON object on stdin."""

import json
import sys
from datetime import datetime


def timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def classify(data):
    if data["currentHead"] != data["head"]:
        return {"state": "unverified", "waitingFor": []}
    expected = data["expected"]
    if expected is None:
        return {"state": "unknown", "waitingFor": []}
    cutoff = timestamp(data["beforeWrite"])
    latest = {}
    for run in data["runs"]:
        check, run_id = run["check"], run["id"]
        created = timestamp(run["createdAt"])
        if run_id in data["baseline"].get(check, []) or created <= cutoff:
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
