<!-- Generated from templates/skills/review-fix/references/checks.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# The done bar and its baseline

Read this for step 3 of review-fix, which takes the baseline, and for step 5, which runs the done bar on the fixed tree.

## The rule

- Run the local tests for the code you changed.
- Verify the full suite with CI after the push. Do not run it locally.
- If CI fails, fix it or report it as open. If CI did not run, or runs only some checks, say what is unverified.

The done bar is the local tests for the changed code. For a failing CI check, run the command scoped to the failing test or package. If the command only runs the full suite, use the CI log as baseline evidence and verify the fix in CI on the pushed commit.

## Baseline

Find the test command in the repo's `AGENTS.md` / `CLAUDE.md`, its CI config, or its build manifest. Before any fix, run the tests that cover the files the findings name, and record the failures. With a pull request open, add the failures of the completed CI checks for the checked-out commit. When no test covers the code, say so in the report and go on.

## A new worktree

A new git worktree holds only tracked files: no installed dependencies, build outputs or local settings. Before the bar runs there, do what the repository's contributing guide or agent instructions say its checks need, such as installing dependencies without changing the lockfile (`npm ci`, `pnpm install --frozen-lockfile`), and record what you ran. Copy no secret or `.env` file from another worktree. A check that fails because something it needs is missing, not because of the code, is not a pre-existing failure: if it cannot be made to run, stop and say why.

A version manager such as mise can refuse to run there, because it does not trust the configuration file at the new path. Do not change a trust setting: run no `mise trust`, and set no variable that trusts the path. Run the repository's pinned versions directly instead. Read the pins from the repository's own file, such as `mise.toml` or `.tool-versions`. Find each installed version from a directory outside the worktree, for example with `mise where node@<version>`. Then put those versions' `bin` directories first on `PATH` for each check, and set any variables that the checks need and the file defines. Where a check is one of the manager's tasks, run the command that the task holds. Record the versions you ran. When a check needs a pinned version that is not installed, that check cannot be made to run: stop and name the missing version, and never use another version in its place.

## A later run

Run the done bar. Rerun a new failure once; one that does not reproduce is flaky — report it, do not return it. A failure also present in the baseline is pre-existing: report it, do not return it.
