#!/usr/bin/env python3
"""Run one live #503 benchmark trial against an already seeded fixture PR."""

import argparse
import collections
import json
import os
from pathlib import Path
import runpy
import shlex
import subprocess
import sys
import time
from types import SimpleNamespace

from handoff import LABELS as HANDOFF_LABELS, summarize as summarize_handoff

PHASES = (
    "github-read", "opening-audit", "agent", "resolution", "fix",
    "local-check", "publication", "closing-audit", "verification",
    "ci-wait", "github-write", "reporting",
)
NANOSECONDS = 1_000_000_000


def write_event(trace, phase, label, event):
    with trace.open("a") as output:
        output.write(json.dumps([time.monotonic_ns(), phase, label, event]) + "\n")


def observe_ci(trace, label, script, argv, interval=None):
    """Run the pinned helper with an observer around its sleeps and terminal result."""
    sleeps = 0
    reads = 0
    record = dict(label=label, interval=interval, polls=None, waitedSeconds=None,
                  status=None, exitCode=None, observedEpoch=None, head=None)

    def sleep(seconds):
        nonlocal sleeps
        sleeps += 1
        wait_label = f"{label}-sleep-{sleeps}"
        write_event(trace, "ci-wait", wait_label, "start")
        try:
            time.sleep(seconds)
        finally:
            write_event(trace, "ci-wait", wait_label, "end")

    def print_result(value):
        result = json.loads(value)
        record.update(status=result["result"], polls=result.get("polls"),
                      waitedSeconds=result.get("waitedSeconds"), observedEpoch=time.time(),
                      head=result.get("head"))
        if result["result"] in ("passed", "failed"):
            write_event(trace, "handoff", "ci-complete", "point")
        print(value)

    def read(*args, **kwargs):
        nonlocal reads
        reads += 1
        read_label = f"{label}-read-{reads}"
        write_event(trace, "github-read", read_label, "start")
        try:
            return subprocess.run(*args, **kwargs)
        finally:
            write_event(trace, "github-read", read_label, "end")

    try:
        main = runpy.run_path(script)["main"]
        parse_args = main.__globals__.get("parse_args")
        if parse_args is not None:
            def parse_with_interval(arguments):
                parsed = parse_args(arguments)
                if interval is not None:
                    parsed.interval = interval
                record["interval"] = parsed.interval
                return parsed

            main.__globals__["parse_args"] = parse_with_interval
        elif interval is not None:
            raise ValueError("The pinned wait_ci.py does not expose parse_args")
        main.__globals__.update(
            time=SimpleNamespace(monotonic=time.monotonic, sleep=sleep),
            subprocess=SimpleNamespace(run=read, TimeoutExpired=subprocess.TimeoutExpired),
            print=print_result,
        )
        record["exitCode"] = main(argv)
        return record["exitCode"]
    except SystemExit as error:
        record["exitCode"] = error.code
        raise
    finally:
        with trace.with_name("polls.jsonl").open("a") as output:
            output.write(json.dumps(record) + "\n")


def mark(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--interval", type=int, choices=(10, 20))
    parser.add_argument("trace", type=Path)
    parser.add_argument("action", choices=("start", "end", "run", "point", "wait-ci"))
    parser.add_argument("phase", choices=(*PHASES, "handoff"))
    parser.add_argument("label")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    if (args.action == "point") != (args.phase == "handoff"):
        parser.error("point is required for handoff and only valid for handoff")
    if args.action == "point" and args.label not in HANDOFF_LABELS:
        parser.error(f"unknown handoff label: {args.label}")
    if args.action not in ("run", "wait-ci"):
        if args.command:
            parser.error("only run and wait-ci accept a command")
        write_event(args.trace, args.phase, args.label, args.action)
        return 0
    if not args.command:
        parser.error(f"{args.action} requires a command")
    if args.action == "wait-ci" and args.phase != "verification":
        parser.error("wait-ci requires the verification phase")
    write_event(args.trace, args.phase, args.label, "start")
    try:
        if args.action == "wait-ci":
            return observe_ci(
                args.trace, args.label, args.command[0], args.command[1:], args.interval,
            )
        return subprocess.run(args.command).returncode
    finally:
        write_event(args.trace, args.phase, args.label, "end")


def union_duration(intervals):
    duration = 0
    covered_until = 0
    for start, end in sorted(intervals):
        duration += max(0, end - max(start, covered_until))
        covered_until = max(covered_until, end)
    return duration


def summarize(trace, driver_start, driver_end):
    events = collections.defaultdict(list)
    for line in trace.read_text().splitlines():
        timestamp, phase, label, event = json.loads(line)
        if phase == "handoff":
            continue
        events[phase, label].append((event, timestamp))

    intervals = collections.defaultdict(list)
    coverage_errors = []
    for (phase, label), marks in events.items():
        paired = [event for event, _ in marks] == ["start", "end"] * (len(marks) // 2)
        paired = paired and all(a[1] <= b[1] for a, b in zip(marks, marks[1:]))
        if not paired or not driver_start <= marks[0][1] <= marks[-1][1] <= driver_end:
            coverage_errors.append(f"{phase}/{label}: {marks}")
            continue
        intervals[phase].extend((a[1], b[1]) for a, b in zip(marks[::2], marks[1::2]))

    totals = {phase: union_duration(intervals[phase]) for phase in PHASES}
    phases = [phase for phase in PHASES if phase != "agent"]
    covered = union_duration(span for phase in phases for span in intervals[phase])
    totals["wall"] = driver_end - driver_start
    totals["excluding_ci"] = totals["wall"] - totals["ci-wait"]
    totals["other"] = totals["wall"] - covered
    totals["phase_overlap"] = sum(totals[phase] for phase in phases) - covered
    totals["verification_raw"] = totals["verification"]
    totals["verification"] -= union_duration(
        (max(start, wait_start), min(end, wait_end))
        for start, end in intervals["verification"]
        for wait_start, wait_end in intervals["ci-wait"]
        if start < wait_end and wait_start < end
    )
    seconds = {phase: total / NANOSECONDS for phase, total in totals.items()}
    return seconds, coverage_errors, {phase: len(intervals[phase]) for phase in PHASES}


def trial_prompt(pr, skills, marker, run_name, output):
    return f"""Run the review-fix-loop for {pr} and produce a run report named {run_name}.
The current checkout is the disposable fixture. All live operations must be scoped
to this fixture PR and its branch. You are authorized to make the fixture changes,
push them to that branch, and post and resolve feedback on this fixture PR as
directed by the skill. Use ordinary tool approvals when required.

Load {skills / "review-fix-loop/SKILL.md"} and {skills / "run-report/SKILL.md"}.
Use {skills} as the source of every company skill and helper script, including for
delegates. Read these files by their absolute paths. Keep the fixture checkout as
the working directory for fixture operations. Use {output} as session scratch and
save the Markdown report in {output}/run-report/. Set agents={3 if pr.endswith("515") else 4}. Use one fix round. Treat this as an independent trial on the seeded findings.

Time the run with this command: {shlex.quote(str(marker))}.
Use `MARKER start PHASE LABEL` and `MARKER end PHASE LABEL` around multi-call
work, or `MARKER run PHASE LABEL COMMAND [ARGS...]` for an individual command.
Give each interval a distinct label within its phase, close it on success or
failure, and time retries. Include nested and overlapping operations. Use:
- github-read and github-write for GitHub API calls
- opening-audit and closing-audit for their respective audits
- agent while delegates are active
- resolution for thread triage and resolution
- fix for the fix round and local-check for actual test or validation commands
- publication for publication of fix commits
- verification from the start of a CI observer through its last status and check
  read, including polling and result handling inside the observer. Use one span
  per observer invocation or baseline polling sequence, covering every read.
- ci-wait for time spent waiting between CI reads (mark only actual wait time)
- reporting for run report and final summary work

If the pinned loop uses wait_ci.py, run it as
`MARKER wait-ci verification LABEL ABSOLUTE_PATH_TO_WAIT_CI [ARGS...]`.
This records the whole invocation, individual GitHub reads, and passive polling
and retry sleeps. If the pinned loop reads and polls directly, start verification before
its first polling read and end it with the final poll's result handling. Wrap
its actual sleeps in ci-wait and continue to mark individual GitHub reads.

Record these points on both versions using `MARKER point handoff LABEL`:
- ci-complete when the terminal CI result (passed or failed) is available inside
  the observer, immediately before returning it. The wait-ci wrapper emits this.
  For direct polling, emit it inside the command that determines the final result,
  before that command returns it to the coordinator.
- coordinator-receipt as the coordinator's first action after receiving the
  terminal CI result
- report-start immediately before preparing the run report
- report-end immediately after that report preparation
- resolver-dispatch immediately before dispatching the final resolver, including
  an inline invocation

Emit each point once if its event occurs. If CI remains pending or no terminal
CI result is observed, omit ci-complete and coordinator-receipt.
Record these points in the order the work naturally occurs.
The driver captures overall wall time. Candidate-provided timing is additional
evidence, and the external markers are required for both versions.
"""


def run_trial(args):
    checkout = args.checkout.resolve(strict=True)
    skills = args.skills.resolve(strict=True)
    for skill in ("review-fix-loop", "run-report"):
        if not (skills / skill / "SKILL.md").is_file():
            raise ValueError(f"Missing pinned {skill} under {skills}")
    output = args.output.resolve()
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError(f"Trial output directory must be empty: {output}")

    trace = output / "trace.jsonl"
    trace.touch()
    marker = output / "mark"
    marker_args = ["--interval", str(args.interval)] if args.interval is not None else []
    marker_command = shlex.join(
        [sys.executable, str(Path(__file__).resolve()), "mark", *marker_args, str(trace)]
    )
    marker.write_text(f'#!/bin/sh\nexec {marker_command} "$@"\n')
    marker.chmod(0o700)

    prompt = trial_prompt(args.pr, skills, marker, output.name, output)
    (output / "prompt.txt").write_text(prompt)
    command = [
        "codex", "exec", "--json", "--subagents",
        "--approve-for-me", "--cd", str(checkout), "--add-dir", str(output),
    ]
    if args.model:
        command += ["--model", args.model]
    if args.effort:
        command += ["-c", f"model_reasoning_effort={json.dumps(args.effort)}"]
    command.append("-")

    env = dict(os.environ, TMPDIR=str(output))
    start = time.monotonic_ns()
    terminal = None
    with (output / "stderr").open("w") as errors, (output / "transcript.jsonl").open("w") as transcript:
        with subprocess.Popen(
            command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=errors, text=True, env=env,
        ) as process:
            process.stdin.write(prompt)
            process.stdin.close()
            for line in process.stdout:
                timestamp = time.monotonic_ns()
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    errors.write(f"Non-JSON stdout: {line}")
                    errors.flush()
                    continue
                transcript.write(json.dumps([timestamp, event]) + "\n")
                transcript.flush()
                if event.get("type") in ("turn.completed", "turn.failed"):
                    terminal = event["type"]
            exit_code = process.wait()
    seconds, errors, counts = summarize(trace, start, time.monotonic_ns())
    (output / "seconds.json").write_text(json.dumps(seconds, indent=2) + "\n")
    (output / "handoff.json").write_text(json.dumps(summarize_handoff(trace), indent=2) + "\n")
    outcome = {
        "codex_exit_code": exit_code,
        "terminal_event": terminal,
        "timing_errors": errors,
        "interval_counts": counts,
        "report_files": [str(path.relative_to(output)) for path in sorted(
            (output / "run-report").glob("*.md")
        )],
    }
    (output / "driver-outcome.json").write_text(json.dumps(outcome, indent=2) + "\n")
    complete = (
        exit_code == 0 and terminal == "turn.completed" and not errors
        and any(counts.values()) and outcome["report_files"]
    )
    return 0 if complete else 1


def main():
    if sys.argv[1:2] == ["mark"]:
        return mark(sys.argv[2:])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--skills", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--pr", required=True)
    parser.add_argument("--model")
    parser.add_argument("--effort")
    parser.add_argument("--interval", type=int, choices=(10, 20))
    args = parser.parse_args()
    try:
        return run_trial(args)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    sys.exit(main())
