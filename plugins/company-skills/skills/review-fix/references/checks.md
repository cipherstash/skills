# The done bar and its baseline

Read this for step 3 of review-fix, which takes the baseline, and for step 5, which runs the done bar on the fixed tree.

## Baseline

For a fix-loop assignment with `checks: ci`, use the supplied CI results for the audited commit as the baseline. Record pending or missing results and proceed. Run only regression tests the round adds or changes, red before each fix and green afterwards. Report full-suite verification as pending CI on the pushed head. A finding with no test still needs the evidence and reason the fix brief requires.

For a standalone run or an assignment with local checks, fix the done bar: the checks the repo's `AGENTS.md` / `CLAUDE.md` names, or absent those, the test, lint, and type-check commands its CI config runs, or absent those, the test command its build manifest defines. Finding no check, stop: report that the run needs a check command, and where it looked — success over an empty bar proves nothing. Run the bar on the untouched tree and record each check's result and, for a red check, the individual failures it reports; with a pull request open, add the failures of the completed CI run for the checked-out commit — a run for an older commit, or one still in progress, is not a baseline.

## A new worktree

A new git worktree holds only tracked files: no installed dependencies, build outputs or local settings. Before the bar runs there, do what the repository's contributing guide or agent instructions say its checks need, such as installing dependencies without changing the lockfile (`npm ci`, `pnpm install --frozen-lockfile`), and record what you ran. Copy no secret or `.env` file from another worktree. A check that fails because something it needs is missing, not because of the code, is not a pre-existing failure: if it cannot be made to run, stop and say why.

## A later run

For CI assignments, confirm the round’s regression tests pass on the combined tree. For local checks, run the entire done bar. Rerun a new failure once; one that does not reproduce is flaky — report it, do not return it. A failure also present in the baseline is pre-existing: report it, do not return it.
