#!/usr/bin/env python3
"""Summarize handoff timing between CI completion, the report, and resolver dispatch.

A trial's trace.jsonl holds rows of [monotonic_ns, phase, label, event]. Handoff
markers are rows with phase "handoff" and event "point". Each label is expected
once. A missing or repeated label is unknown, and so is every duration that needs
it. Report preparation may happen before or after resolver dispatch, or overlap it.
"""

import json
from pathlib import Path
import sys

PHASE = "handoff"
EVENT = "point"
LABELS = ("ci-complete", "coordinator-receipt", "report-start", "report-end", "resolver-dispatch")
NANOSECONDS = 1_000_000_000

# Each duration runs from the first label to the second and must not be negative.
DURATIONS = {
    "ci_complete_to_receipt": ("ci-complete", "coordinator-receipt"),
    "receipt_to_report_start": ("coordinator-receipt", "report-start"),
    "report_preparation": ("report-start", "report-end"),
    "receipt_to_resolver_dispatch": ("coordinator-receipt", "resolver-dispatch"),
    "ci_complete_to_resolver_dispatch": ("ci-complete", "resolver-dispatch"),
    "ci_complete_to_report_end": ("ci-complete", "report-end"),
}


def read_markers(path):
    """Return ({label: [timestamps]}, errors) for handoff rows in the trace."""
    found = {label: [] for label in LABELS}
    errors = []
    for number, line in enumerate(Path(path).read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            timestamp, phase, label, event = row
        except (json.JSONDecodeError, TypeError, ValueError):
            errors.append(f"line {number}: malformed row")
            continue
        if phase != PHASE:
            continue
        if not isinstance(timestamp, int) or isinstance(timestamp, bool):
            errors.append(f"line {number}: non-integer timestamp for {label!r}")
            if label in found:
                found[label].append(None)
            continue
        if label not in found:
            errors.append(f"line {number}: unknown handoff label {label!r}")
            continue
        if event != EVENT:
            errors.append(f"line {number}: {label} has event {event!r}, expected {EVENT!r}")
            found[label].append(None)
            continue
        found[label].append(timestamp)
    return found, errors


def summarize(path):
    """Return a JSON-safe summary of handoff durations in seconds; unknown values are None."""
    found, errors = read_markers(path)
    status = {}
    times = {}
    for label, stamps in found.items():
        if not stamps:
            status[label] = "missing"
        elif len(stamps) > 1 or stamps[0] is None:
            status[label] = "ambiguous"
        else:
            status[label] = "present"
            times[label] = stamps[0]

    durations = {}
    for name, (first, second) in DURATIONS.items():
        if first not in times or second not in times:
            durations[name] = None
            continue
        elapsed = times[second] - times[first]
        if elapsed < 0:
            errors.append(f"{name}: {second} precedes {first}")
            durations[name] = None
            continue
        durations[name] = elapsed / NANOSECONDS

    order = "unknown"
    gap = None
    if {"report-start", "report-end", "resolver-dispatch"} <= times.keys():
        start, end, dispatch = times["report-start"], times["report-end"], times["resolver-dispatch"]
        if end < start:
            pass
        elif end <= dispatch:
            order = "before_dispatch"
            gap = (dispatch - end) / NANOSECONDS
        elif start >= dispatch:
            order = "after_dispatch"
            gap = (start - dispatch) / NANOSECONDS
        else:
            order = "overlapping"
            gap = 0.0

    first_action = None
    if "coordinator-receipt" in times:
        actions = [times[label] for label in ("report-start", "resolver-dispatch") if label in times]
        # Both actions must be known, or the earliest one is not established.
        if len(actions) == 2 and min(actions) >= times["coordinator-receipt"]:
            first_action = (min(actions) - times["coordinator-receipt"]) / NANOSECONDS

    durations["receipt_to_first_action"] = first_action
    durations["report_dispatch_gap"] = gap
    return {
        "markers": status,
        "report_order": order,
        "durations": durations,
        "errors": errors,
    }


def main(argv):
    if len(argv) != 1:
        print("usage: handoff.py TRACE", file=sys.stderr)
        return 2
    print(json.dumps(summarize(Path(argv[0])), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
