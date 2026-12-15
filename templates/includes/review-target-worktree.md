## The temporary worktree

Use `git worktree add` for a detached checkout. A `git archive` export is not a substitute because export attributes can omit or rewrite files. A worktree is not a sandbox. Its `.git` file points into the main repository. Follow `checks.md` before running any tool.
{% if review_language == "rust" %}
Apply the [Git filter guard](#git-filter-guard) before status, diff, checkout or cleanup. In committed-only mode, skip the worktree entirely. The review never builds a `target/` directory or executes a committed build output.
{% elif review_language == "typescript" %}
The review never installs `node_modules` or treats a committed copy as trusted dependencies.
{% endif %}
1. Record the user's working-tree status. For a PR use [Pull request](#pull-request) and record the script’s `created` result. If it returns an existing worktree, leave it alone and obtain a fresh path before preparing a snapshot or running tools that write files.
2. For other targets, choose a fresh path outside the repository and run `GIT_LFS_SKIP_SMUDGE=1 git -c core.hooksPath=/dev/null worktree add --detach <dir>/{{ review_language }}-review-<short head SHA> <head commit>`. Use the same checkout options at the base commit for tools that need a base tree. Record each path this run created and its initial HEAD. Report any files stored as LFS pointers as a limit.
3. For an uncommitted snapshot, start at `HEAD` and copy the changes in with `git -c diff.noprefix=false diff --no-color --no-ext-diff --no-textconv --binary HEAD | GIT_LFS_SKIP_SMUDGE=1 git -C <worktree> -c core.hooksPath=/dev/null apply --binary`. Check both commands succeeded. Copy untracked paths from `git ls-files --others --exclude-standard -z` without following symlinks in either tree. Copy a symlink as a symlink (`cp -P`). For a supplied patch, follow [Diff](#diff). If application fails, review by reading alone and report the limit.
4. On every exit, leave pre-existing worktrees alone. For a path this run created, first confirm it is still the same linked worktree and is detached.
{% with observed='worktree', expected='the initial worktree commit recorded at creation', mismatch='If it differs or ownership is uncertain, keep the worktree intact and report its path.', prefix='   ' %}
{% include "includes/verify-head.md" %}
{% endwith %}
   After a match in an owned checkout, remove only known run-owned tool output. Preserve dirty snapshots.
5. For an owned worktree ready to remove, run `python3 <skill dir>/../using-github/scripts/checkout.py remove-clean <worktree>`. Report each retained path and the reason, including copied snapshot files. Do not run `git worktree prune`. Compare the user's final status with the initial status and report any differences.
