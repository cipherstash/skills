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
