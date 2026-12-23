"""Report the issue #503 review-fix-loop benchmark as Markdown.

Usage: python3 scripts/benchmark503/report.py ROOT

ROOT holds one directory per run, named <fixture>-<arm>-<n>: fixtures 515 and 516, arms baseline and candidate, and
runs 1 to 3, so twelve in all. Each holds seconds.json, an object whose "wall" and "excluding_ci" values are seconds,
and verified.json, which must be {"complete": true}. The report refuses to print anything unless all twelve runs are
present and valid.

For each fixture and measure it prints the baseline and candidate medians, the ratio of those medians, and the median
of the per-pair ratios, where run n of the candidate is paired with run n of the baseline. A ratio below 0.5 means the
candidate took less than half the baseline's time.

It reads local files only. It makes no GitHub requests and no git changes.
"""

import json
import math
from pathlib import Path
import statistics

from receipt import measure
import sys


FIXTURES = ("515", "516")
ARMS = ("baseline", "candidate")
RUNS = (1, 2, 3)
MEASURES = ("wall", "excluding_ci")


class ReportError(Exception):
    pass


def run_names(fixtures=FIXTURES):
    return [f"{fixture}-{arm}-{run}" for fixture in fixtures for arm in ARMS for run in RUNS]


def read_json(path):
    if not path.is_file():
        raise ReportError(f"{path}: missing")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ReportError(f"{path}: not readable JSON: {error}") from error


def seconds_value(path, data, key):
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ReportError(f"{path}: {key!r} must be a number of seconds, got {value!r}")
    if not math.isfinite(value) or value <= 0:
        raise ReportError(f"{path}: {key!r} must be finite and greater than zero, got {value!r}")
    return float(value)


def load_run(run_dir):
    verified_path = run_dir / "verified.json"
    verified = read_json(verified_path)
    if not isinstance(verified, dict) or verified.get("complete") is not True:
        raise ReportError(f"{verified_path}: must record {{\"complete\": true}}, got {verified!r}")

    seconds_path = run_dir / "seconds.json"
    seconds = read_json(seconds_path)
    if not isinstance(seconds, dict):
        raise ReportError(f"{seconds_path}: must be a JSON object")
    values = {key: seconds_value(seconds_path, seconds, key) for key in MEASURES}
    if values["excluding_ci"] > values["wall"]:
        raise ReportError(
            f"{seconds_path}: excluding_ci ({values['excluding_ci']}) is greater than wall ({values['wall']})"
        )
    return values


def load_runs(root, fixtures=FIXTURES):
    if not root.is_dir():
        raise ReportError(f"{root}: not a directory")
    missing = [name for name in run_names(fixtures) if not (root / name).is_dir()]
    if missing:
        raise ReportError(f"{root}: missing run directories: {', '.join(missing)}")
    errors = []
    runs = {}
    for name in run_names(fixtures):
        try:
            runs[name] = load_run(root / name)
        except ReportError as error:
            errors.append(str(error))
    if errors:
        raise ReportError("\n".join(errors))
    return runs


def seconds(value):
    return f"{value:.1f}"


def ratio(value):
    return f"{value:.3f}"


def render(runs, fixtures=FIXTURES):
    lines = [
        "# Issue #503 benchmark",
        "",
        "Medians of three runs per arm, in seconds. Ratios are candidate over baseline; run n of each arm is a pair.",
        "",
        "| Fixture | Measure | Baseline median | Candidate median | Ratio of medians | Median paired ratio |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for fixture in fixtures:
        for measure in MEASURES:
            baseline = [runs[f"{fixture}-baseline-{run}"][measure] for run in RUNS]
            candidate = [runs[f"{fixture}-candidate-{run}"][measure] for run in RUNS]
            baseline_median = statistics.median(baseline)
            candidate_median = statistics.median(candidate)
            paired = statistics.median(c / b for b, c in zip(baseline, candidate))
            lines.append(
                f"| {fixture} | {measure} | {seconds(baseline_median)} | {seconds(candidate_median)} "
                f"| {ratio(candidate_median / baseline_median)} | {ratio(paired)} |"
            )
    lines += [
        "",
        "## Runs",
        "",
        "| Fixture | Run | Baseline wall | Candidate wall | Wall ratio "
        "| Baseline excluding CI | Candidate excluding CI | Excluding CI ratio |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for fixture in fixtures:
        for run in RUNS:
            base = runs[f"{fixture}-baseline-{run}"]
            cand = runs[f"{fixture}-candidate-{run}"]
            lines.append(
                f"| {fixture} | {run} | {seconds(base['wall'])} | {seconds(cand['wall'])} "
                f"| {ratio(cand['wall'] / base['wall'])} | {seconds(base['excluding_ci'])} "
                f"| {seconds(cand['excluding_ci'])} | {ratio(cand['excluding_ci'] / base['excluding_ci'])} |"
            )
    return "\n".join(lines) + "\n"


def render_timing(root, runs):
    if not any((root/name/"handoff.json").exists() for name in runs):
        return ""
    lines = [
        "", "## Verification and handoff seconds", "",
        "Verification excludes overlapping passive CI waits. Handoff starts when the final check observes completion. Return is the observer command completion in the CLI transcript. Next action is the following tool or delegate invocation. Report preparation can follow dispatch.", "",
        "| Run | Raw verification | Verification | CI to return | Return to action | Return to dispatch | CI to dispatch | Report prep |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name in runs:
        metrics = read_json(root/name/"seconds.json")
        path = root/name/"handoff.json"
        durations = read_json(path)["durations"] if path.exists() else {}
        row = [metrics.get("verification_raw"), metrics.get("verification")]
        receipt = measure(root/name) if (root/name/"transcript.jsonl").exists() else {}
        row.extend(receipt.get(k) for k in ("completion_to_return", "return_to_next_action", "return_to_dispatch"))
        row.extend(durations.get(k) for k in ("ci_complete_to_resolver_dispatch", "report_preparation"))
        cells = ["unknown" if v is None else seconds(v) for v in row]
        lines.append("| " + " | ".join([name, *cells]) + " |")
    return "\n".join(lines) + "\n"


def main(argv):
    if len(argv) != 2:
        print("usage: report.py ROOT", file=sys.stderr)
        return 2
    try:
        root = Path(argv[1])
        config = root / "config.json"
        fixtures = ("516",) if config.exists() and read_json(config)["fixtures"] == [516] else FIXTURES
        runs = load_runs(root, fixtures)
    except ReportError as error:
        print(f"report.py: {error}", file=sys.stderr)
        return 1
    sys.stdout.write(render(runs, fixtures) + render_timing(root, runs))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
