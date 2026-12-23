"""Summarize one PR run's timed events, reading and writing JSON on stdin/stdout."""
import json
import math
import sys
from collections import defaultdict


PHASES = {"agent", "read", "write", "check", "ci", "review", "audit", "fix", "verify", "publish"}


def duration(intervals, concurrency=1):
    points = defaultdict(int)
    for start, end in intervals:
        if start is None or end is None:
            return None
        if end < start:
            raise ValueError("event ends before it starts")
        points[start] += 1
        points[end] -= 1
    total = active = previous = 0
    for instant, change in sorted(points.items()):
        if active >= concurrency:
            total += instant - previous
        active += change
        previous = instant
    return total


def validate_round(number):
    if type(number) is not int or number < 0:
        raise ValueError("round must be a nonnegative integer")


def validate_timestamp(value):
    if value is not None and (type(value) not in (int, float) or not math.isfinite(value)):
        raise ValueError("timestamp must be a finite number or null")


def summarize(run):
    validate_timestamp(run["start"])
    validate_timestamp(run["end"])
    groups = defaultdict(lambda: defaultdict(list))
    work = []
    waits = []
    unknown = run.get("unknownLaunchRounds", [])
    if not isinstance(unknown, list) or not isinstance(run["events"], list):
        raise ValueError("events and unknownLaunchRounds must be arrays")
    for number in unknown:
        validate_round(number)
    unknown_launch_rounds = set(unknown)
    for number, kind, start, end in run["events"]:
        validate_round(number)
        if kind not in PHASES:
            raise ValueError(f"unknown phase: {kind}")
        for boundary in (start, end):
            validate_timestamp(boundary)
            if boundary is None:
                continue
            if run["start"] is not None and boundary < run["start"]:
                raise ValueError("event boundary precedes run start")
            if run["end"] is not None and boundary > run["end"]:
                raise ValueError("event boundary follows run end")
        if start is not None and end is not None and end < start:
            raise ValueError("event ends before it starts")
        interval = (start, end)
        groups[number][kind].append(interval)
        work.append(interval)
        if kind == "ci":
            waits.append(interval)
    wall = duration([(run["start"], run["end"])])
    ci = duration(waits)
    rounds = {number: {"launches": None} for number in unknown_launch_rounds}
    for number, phases in groups.items():
        row = {kind: duration(times) for kind, times in phases.items()}
        row["launches"] = None if number in unknown_launch_rounds else len(phases["agent"])
        rounds[number] = row
    return dict(wall=wall, overlap=duration(work, 2), rounds=rounds,
                excludingCI=None if wall is None or ci is None else wall - ci)


if __name__ == "__main__":
    print(json.dumps(summarize(json.load(sys.stdin)), allow_nan=False))
