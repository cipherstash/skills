# The done bar and its baseline

Read this for step 3 of review-fix, which takes the baseline, and for step 5, which runs the done bar on the fixed tree.

## Baseline

Fix the done bar: the checks the repo's `AGENTS.md` / `CLAUDE.md` names, or absent those, the test, lint, and type-check commands its CI config runs, or absent those, the test command its build manifest defines. Finding no check, stop: report that the run needs a check command, and where it looked — success over an empty bar proves nothing. Run the bar on the untouched tree and record each check's result and, for a red check, the individual failures it reports; with a pull request open, add the failures of the completed CI run for the checked-out commit — a run for an older commit, or one still in progress, is not a baseline.

## A new worktree

A new git worktree holds only tracked files: no installed dependencies, build outputs or local settings. Before the bar runs there, do what the repository's contributing guide or agent instructions say its checks need, such as installing dependencies without changing the lockfile (`npm ci`, `pnpm install --frozen-lockfile`), and record what you ran. Copy no secret or `.env` file from another worktree. A check that fails because something it needs is missing, not because of the code, is not a pre-existing failure: if it cannot be made to run, stop and say why.

A version manager such as mise can refuse to run there, because it does not trust the configuration file at the new path. Do not change a trust setting: run no `mise trust`, and set no variable that trusts the path. Run the repository's pinned versions directly instead. Read the pins from the repository's own file, such as `mise.toml` or `.tool-versions`. Find each installed version from a directory outside the worktree, for example with `mise where node@<version>`. Then put those versions' `bin` directories first on `PATH` for each check, and set any variables that the checks need and the file defines. Where a check is one of the manager's tasks, run the command that the task holds. Record the versions you ran. When a pinned version is not installed, never use another version in its place. Report each check that needs it as not run, and run the others. This is the one missing need that does not stop the run, unless it leaves no check that can run: then stop and say why.

## A later run

Run the done bar. Rerun a new failure once; one that does not reproduce is flaky — report it, do not return it. A failure also present in the baseline is pre-existing: report it, do not return it.
