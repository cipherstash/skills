# Issue #503 benchmark

The runner compares the pinned baseline and candidate skill revisions on
disposable PRs #515 and #516. It runs three pairs per fixture, alternating which
arm goes first in the second pair. Use `--multi-only` for #516 alone. Use
`--polling` to compare 10- and 20-second polling on #516 with both arms pinned
to the candidate revision.

Live trials require Python 3, Git, GitHub CLI authenticated to github.com, SSH
access to `cipherstash/skills`, and the Codex CLI used by `trial.py`. They
force-push the pinned seed to the disposable fixture branch and reopen the
fixture review threads before each trial. The runner checks the exact current
head before resetting and pushes with a lease. Coordinate exclusive use of the
fixture PRs for the duration of a run.

Start with a fresh output directory and supply each selected PR's full expected
current head SHA. Check the heads independently before authorizing those resets.

```sh
python3 scripts/benchmark503/run.py /path/to/new-output --live \
  --expected-tip 515="$FIXTURE_515_SHA" --expected-tip 516="$FIXTURE_516_SHA"
```

If a trial stops, check the current head of the first unfinished fixture and
supply that SHA to resume in the same directory. Repeat the original mode flags.
The runner retains the verified prefix, archives partial files for the first
unfinished trial, and retries that trial from the pinned seed. Fixtures that have
yet to start still use their original expected tips. Once all trials are
verified, rerun the reporter directly to regenerate a report.

```sh
python3 scripts/benchmark503/run.py /path/to/output --resume "$CURRENT_FIXTURE_SHA"
python3 scripts/benchmark503/report.py /path/to/output
python3 scripts/benchmark503/poll_report.py /path/to/polling-output
```

See the [measured results and limitations](results.md).

## Timing a run

Benchmarking is repository tooling only. The published `review-fix-loop` skill
records no timings, and `run.py` and `trial.py` do not write the input that
`timings.py` reads. To use `timings.py`, instrument the run yourself and write
`timings.json` in the format below:

```sh
python3 scripts/benchmark503/timings.py < timings.json
```

- `start` and `end` are the run's UTC epoch seconds. Start the clock when the PR
  run opens and stop it when the run prepares its outputs.
- `events` is an array of rows `[round, kind, start, end]`. Rounds are
  nonnegative integers, and round zero is setup. The kinds are `agent` for an
  agent launch, `read` and `write` for GitHub requests, `check` for a local
  check, `ci` and `review` for waits, and `audit`, `fix`, `verify` and `publish`
  for other work.
- Open a row before dispatch and fill its end on return, including failures.
  An unobserved boundary is `null`. When a phase has no instrumentation, enter a
  row with unknown boundaries.
- `unknownLaunchRounds` optionally lists the rounds whose launches were not
  fully observed. An observed launch counts even when both timestamps are
  unknown.
- Count only actual agent launches. Inline verification and a direct publication
  by `publish_round.py` add none. If recovery starts an integration agent, count
  it.
- For `wait_ci.py`, record only passive waits as `ci`. A `--once` snapshot adds
  no wait. Record the GitHub calls inside a command separately. When their
  boundaries are unavailable, mark them unknown. Never subtract the full command
  duration as a substitute.

The output gives whole-run seconds in `wall`, seconds with at least two
operations active in `overlap`, and wall seconds less the union of CI waits in
`excludingCI`. `rounds` maps each round number to its seconds per kind and its
agent count under `launches`. Phases without events are absent, and a value is
`null` when unknown. Concurrent or nested phase totals cannot be added. The
script exits unsuccessfully on malformed input.

## Repeatable baseline

Use two disposable matched PR fixtures, one with one independent fix group and
one with three independent groups. Save the starting head, findings, expected
outcomes, checks and group assignments. Replay each fixture from identical
initial state on the baseline revision and the candidate, with the same host,
model, concurrency limit, review settings and cache state. Instrument both with
the same clock boundaries. Run three paired repetitions per fixture. Keep
revisions, raw timings, group counts, launches and completion evidence.

Compare median wall seconds excluding CI separately for each fixture. Report
both medians and their ratio. Halving requires candidate / baseline at most 0.5
on both, equivalent completed outcomes and complete clocks. Missing or unmatched
samples leave the saving unmeasured.

## Tests

```sh
python3 -m unittest discover -s scripts/benchmark503
```
