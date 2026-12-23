"""Compare CI poll intervals on the issue #503 benchmark as Markdown.

Usage: python3 scripts/benchmark503/poll_report.py ROOT

ROOT holds six run directories, 516-baseline-1 to 516-baseline-3 and 516-candidate-1 to 516-candidate-3, in the
format the benchmark driver writes, and config.json. Both arms must be pinned to the same revision, so the poll
interval is the only intended difference. Run n of the candidate is paired with run n of the baseline.

Each run directory needs:
- verified.json, which must be {"complete": true}
- seconds.json, for "wall" and "excluding_ci"
- handoff.json, for durations.ci_complete_to_resolver_dispatch
- trace.jsonl, rows of [monotonic_ns, phase, label, "start" | "end" | "point"]

The observer is the "verification" span the CI wait ran in. Its GitHub requests are the "github-read" spans labelled
<observer label>-read-<n> inside it, as trial.py's wait-ci wrapper writes them. A run whose observer has no such
labels did not go through the wrapper, so its request count is reported as n/a, not 0. Sleep is the union of the
"ci-wait" spans inside the observer, and non-sleep time is the observer's elapsed time less its sleep.

The estimated detection lag uses the last required GitHub check completion and local observer result time.
Only the full polling experiment stores both timestamps.

It reads local files only. It makes no GitHub requests and no git changes.
"""

from datetime import datetime
import json
import math
from pathlib import Path
import re
import statistics
import sys


FIXTURE = "516"
ARMS = ("baseline", "candidate")
RUNS = (1, 2, 3)
COLUMNS = (
    ("observer_elapsed", "Observer elapsed (s)"),
    ("observer_sleep", "Sleep (s)"),
    ("observer_non_sleep", "Non-sleep (s)"),
    ("sleep_interval", "Median sleep (s)"),
    ("polls", "Polls"),
    ("lag", "Estimated detection lag (s)"),
    ("reads", "Observer requests"),
    ("wall", "Wall (s)"),
    ("excluding_ci", "Excluding CI (s)"),
    ("ci_to_dispatch", "CI to dispatch (s)"),
)


class ReportError(Exception):
    pass


def read_json(path):
    if not path.is_file():
        raise ReportError(f"{path}: missing")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ReportError(f"{path}: not readable JSON: {error}") from error


def seconds(path, value, key):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ReportError(f"{path}: {key!r} must be a non-negative number of seconds, got {value!r}")
    return float(value)


def read_trace(path):
    if not path.is_file():
        raise ReportError(f"{path}: missing")
    spans = []
    open_spans = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            time_ns, phase, label, event = json.loads(line)
        except (json.JSONDecodeError, ValueError, TypeError) as error:
            raise ReportError(f"{path}:{number}: not a [time, phase, label, event] row") from error
        if event == "start":
            open_spans[(phase, label)] = time_ns
        elif event == "end":
            start = open_spans.pop((phase, label), None)
            if start is None:
                raise ReportError(f"{path}:{number}: {phase} {label} ends without a start")
            spans.append((phase, label, start, time_ns))
    return spans


def union_seconds(intervals):
    total = 0
    last_end = None
    for start, end in sorted(intervals):
        if last_end is not None and start < last_end:
            if end > last_end:
                total += end - last_end
                last_end = end
            continue
        total += end - start
        last_end = end
    return total / 1e9


def inside(span, outer):
    return span[2] >= outer[2] and span[3] <= outer[3]


def observer_metrics(path, spans):
    observers = [span for span in spans if span[0] == "verification"]
    waits = [span for span in spans if span[0] == "ci-wait"]

    def clipped_waits(observer):
        return [(max(s, observer[2]), min(e, observer[3])) for _, _, s, e in waits if s < observer[3] and e > observer[2]]

    candidates = [observer for observer in observers if clipped_waits(observer)]
    if not candidates:
        raise ReportError(f"{path}: no verification span contains a ci-wait span")
    observer = max(candidates, key=lambda o: union_seconds(clipped_waits(o)))
    label = observer[1]

    read_label = re.compile(re.escape(label) + r"-read-\d+")
    reads = [span for span in spans
             if span[0] == "github-read" and read_label.fullmatch(span[1]) and inside(span, observer)]
    elapsed = (observer[3] - observer[2]) / 1e9
    sleep = union_seconds(clipped_waits(observer))
    lengths = [(e - s) / 1e9 for s, e in clipped_waits(observer)]
    return dict(
        observer_label=label,
        observer_elapsed=elapsed,
        observer_sleep=sleep,
        observer_non_sleep=elapsed - sleep,
        sleep_interval=statistics.median(lengths),
        sleeps=len(lengths),
        reads=len(reads) if reads else None,
    )


def load_run(run_dir):
    verified = read_json(run_dir / "verified.json")
    if not isinstance(verified, dict) or verified.get("complete") is not True:
        raise ReportError(f"{run_dir / 'verified.json'}: must record {{\"complete\": true}}, got {verified!r}")

    seconds_path = run_dir / "seconds.json"
    totals = read_json(seconds_path)
    if not isinstance(totals, dict):
        raise ReportError(f"{seconds_path}: must be a JSON object")
    values = {key: seconds(seconds_path, totals.get(key), key) for key in ("wall", "excluding_ci")}

    handoff_path = run_dir / "handoff.json"
    handoff = read_json(handoff_path)
    if not isinstance(handoff, dict) or not isinstance(handoff.get("durations"), dict):
        raise ReportError(f"{handoff_path}: must hold a durations object")
    if handoff.get("errors"):
        raise ReportError(f"{handoff_path}: records errors: {handoff['errors']!r}")
    key = "ci_complete_to_resolver_dispatch"
    values["ci_to_dispatch"] = seconds(handoff_path, handoff["durations"].get(key), key)

    values.update(observer_metrics(run_dir / "trace.jsonl", read_trace(run_dir / "trace.jsonl")))
    values.update(polls=None, lag=None)
    log = run_dir / "polls.jsonl"
    if log.exists():
        rows = [json.loads(line) for line in log.read_text().splitlines()]
        if len(rows) != 1 or rows[0]["label"] != values["observer_label"]:
            raise ReportError(f"{log}: expected one matching observer")
        row = rows[0]
        expected = 10 if "-baseline-" in run_dir.name else 20
        if row["interval"] != expected or row["status"] != "passed":
            raise ReportError(f"{log}: unexpected interval or outcome")
        times = read_json(run_dir / "check_times.json")
        required = ("validate", "go-check-suite", "rust-check-suite", "typescript-check-suite")
        completed = max(datetime.fromisoformat(times[name].replace("Z", "+00:00")).timestamp()
                        for name in required)
        values.update(polls=row["polls"], lag=row["observedEpoch"] - completed)
    return values


def check_revision(root):
    config = read_json(root / "config.json")
    revisions = config.get("revisions") if isinstance(config, dict) else None
    if not isinstance(revisions, dict) or not all(isinstance(revisions.get(arm), str) for arm in ARMS):
        raise ReportError(f"{root / 'config.json'}: must name a revision for each arm")
    if revisions["baseline"] != revisions["candidate"]:
        raise ReportError(
            f"{root / 'config.json'}: arms are on different revisions "
            f"({revisions['baseline']} and {revisions['candidate']}), so the interval is not the only difference"
        )
    return revisions["baseline"]


def load_runs(root):
    if not root.is_dir():
        raise ReportError(f"{root}: not a directory")
    revision = check_revision(root)
    names = [f"{FIXTURE}-{arm}-{run}" for arm in ARMS for run in RUNS]
    missing = [name for name in names if not (root / name).is_dir()]
    if missing:
        raise ReportError(f"{root}: missing run directories: {', '.join(missing)}")
    return revision, {name: load_run(root / name) for name in names}


def number(value):
    if value is None:
        return "n/a"
    return str(value) if isinstance(value, int) else f"{value:.1f}"


def median(values):
    present = [value for value in values if value is not None]
    return statistics.median(present) if present else None


def render(revision, runs):
    header = "| Run | Observer | " + " | ".join(title for _, title in COLUMNS) + " |"
    rule = "|" + "---|" * (len(COLUMNS) + 2)
    lines = [f"# CI poll interval comparison, #{FIXTURE}", "", f"Revision: `{revision}`", "", header, rule]
    for name, values in runs.items():
        cells = [number(values[key]) for key, _ in COLUMNS]
        lines.append(f"| {name} | `{values['observer_label']}` | " + " | ".join(cells) + " |")

    lines += ["", "## Medians", "", "| Measure | Baseline | Candidate | Candidate − baseline |", "|---|---|---|---|"]
    for key, title in COLUMNS:
        arm_medians = [median([runs[f"{FIXTURE}-{arm}-{run}"][key] for run in RUNS]) for arm in ARMS]
        delta = None if None in arm_medians else arm_medians[1] - arm_medians[0]
        lines.append(f"| {title} | {number(arm_medians[0])} | {number(arm_medians[1])} | {number(delta)} |")

    lines += [
        "",
        "Observer requests count github-read spans labelled `<observer>-read-<n>` inside the observer; n/a means the "
        "run's observer did not record them. Median sleep is the observed length of one ci-wait span, so it shows the "
        "interval each run actually used.",
        "",
        ("Detection lag is not measured without GitHub check timestamps."
         if any(v["lag"] is None for v in runs.values()) else
         "Estimated detection lag runs from the last required GitHub check completion to the local observer result. "
         "Clock skew, one-second timestamps and API visibility affect it. CI to dispatch starts at detection. "
         "Baseline uses 10 seconds and candidate uses 20 seconds."),
    ]
    return "\n".join(lines) + "\n"


def main(argv):
    if len(argv) != 1:
        print("usage: poll_report.py ROOT", file=sys.stderr)
        return 2
    try:
        revision, runs = load_runs(Path(argv[0]))
    except ReportError as error:
        print(f"poll_report.py: {error}", file=sys.stderr)
        return 1
    sys.stdout.write(render(revision, runs))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
