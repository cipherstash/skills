<!-- Generated from templates/skills/review-fix/references/checks.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# The done bar and its baseline

Read this for step 3 of review-fix, which takes the baseline, and for step 5, which runs the done bar on the fixed tree.

## The rule

- Local checks cover the changed code and any commands the repository's checklist requires before a push.
- CI verifies the full suite on the pushed commit. A local full-suite run is needed only when the repository explicitly requires one.
- Report failing checks that remain open and name what CI left unverified when it ran only part of the suite or did not run.

For a failing CI check, run the command scoped to the failing test or package. If the command only runs the full suite, use the CI log for the checked-out commit as red evidence and report verification of the fix pending CI on the pushed commit.

## Baseline

Find the test command in the repo's `AGENTS.md` / `CLAUDE.md`, its CI config, or its build manifest. Use completed CI on the exact checked-out commit as the baseline wherever it covers the finding and the working tree matches that commit. Before editing, run a targeted test when needed to reproduce the defect or distinguish an existing failure. Record the evidence and its commit or working tree. If CI is still running on that commit, report the unfinished checks and continue with the available baseline. Preserve the pre-fix tree for comparison, including any uncommitted edits in a working-tree review.

If no local test covers the code, a new regression test can establish the local check by failing before the fix. If there is no applicable local check, regression test or CI check, stop and report where you looked and which findings lack verification. For a standalone run with no push, report which local checks verified the fixes. If none ran, mark the affected entries blocked and name the check needed to verify them.

## A new worktree

A new git worktree holds only tracked files: no installed dependencies, build outputs or local settings. Before the bar runs there, do what the repository's contributing guide or agent instructions say its checks need, such as installing dependencies without changing the lockfile (`npm ci`, `pnpm install --frozen-lockfile`), and record what you ran. Copy no secret or `.env` file from another worktree. A check that fails because something it needs is missing, not because of the code, is not a pre-existing failure: if it cannot be made to run, stop and say why.

A version manager such as mise can refuse to run there, because it does not trust the configuration file at the new path. Do not change a trust setting: run no `mise trust`, and set no variable that trusts the path. Run the repository's pinned versions directly instead. Read the pins from the repository's own file, such as `mise.toml` or `.tool-versions`. Find each installed version from a directory outside the worktree, for example with `mise where node@<version>`. Then put those versions' `bin` directories first on `PATH` for each check, and set any variables that the checks need and the file defines. Where a check is one of the manager's tasks, run the command that the task holds. Record the versions you ran. When a check needs a pinned version that is not installed, that check cannot be made to run: stop and name the missing version, and never use another version in its place.

## A later run

Run the local checks for all files the fixes changed, including the regression tests. If an existing test outside the original baseline now fails, compare that test on the pre-fix tree in a separate checkout with the original local changes restored there. Add a matching failure to the baseline. Rerun a new failure once; one that does not reproduce is flaky — report it, do not return it. A failure also present in the baseline is pre-existing: report it, do not return it.
