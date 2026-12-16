<!-- Generated from templates/skills/typescript-review/references/target.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# Resolving the target and preparing the tree

Read this in steps 1 and 2: how each kind of target becomes a base and a head, what to do when there is none, and how to build and remove the temporary worktree the context tools run in. It starts from golang-review's `target.md`, with the Go file list replaced by TypeScript's.

Load the using-github skill for its rules. Its shared scripts are in `<skill dir>/../using-github/scripts/`.

## Contents

- [Safe source reads](#safe-source-reads)
- [What to record](#what-to-record)
- [Pull request](#pull-request)
- [Branch](#branch)
- [Commit range or commit](#commit-range-or-commit)
- [Diff](#diff)
- [No target named](#no-target-named)
- [No identifiable target](#no-identifiable-target)
- [The temporary worktree](#the-temporary-worktree)

## Safe source reads

Apply these steps before reading or copying source, configuration, and referenced files.

- For a committed path, use its repository-relative name and run `git ls-tree <commit> -- <path>`. Read ordinary file contents with `git cat-file -p <blob>` only for modes `100644` and `100755`. For mode `120000`, that command shows the recorded link text. Review the text without following the link. Skip other modes and missing entries.
- For a snapshot, start at the real checkout root (`realpath "$(git rev-parse --show-toplevel)"`). Use tracked or non-ignored untracked repository-relative paths, reject absolute paths and any `..` component, and check each parent from the root with `test -L` before descending. Skip paths with a symlink parent. For a final symlink, inspect only `readlink "./<path>"`, even if the target is inside the checkout. Open only regular files after these checks.

Apply the same boundary to files discovered by context tools. Skip any invocation whose reads cannot be confined to review inputs and continue reviewing the remaining files.

## What to record

- The target as the user gave it.
- The repository: its local path, and the PR's URL for a pull request.
- The reviewed state: the full base and head commit SHAs, or, for uncommitted changes, the commit they sit on and the words "plus uncommitted changes". A snapshot is not a commit, so `review-post` cannot post a review of it until it is committed.
- The changed files from `git diff --name-status <base> <head>`. For uncommitted changes there is no head commit: the list is `git diff --name-status HEAD` plus the untracked files from `git ls-files --others --exclude-standard`.
- From that list, the changed TypeScript files and the packages they belong to. TypeScript files are the source files `.ts`, `.tsx`, `.mts`, and `.cts`, and the JavaScript files in a TypeScript repository, `.js`, `.jsx`, `.mjs`, and `.cjs`. A package is the nearest directory above a file with a `package.json`. Also list a changed `package.json`, `pnpm-workspace.yaml`, `.npmrc`, `tsconfig` file (`tsconfig.json`, `tsconfig.*.json`, or one a `tsconfig` names in `extends`), and lockfile (`pnpm-lock.yaml`, `package-lock.json`, `yarn.lock`, or `bun.lock`). A change to one of those is a TypeScript change even when no source file changes.
- The changed files on the execution surface, as [checks.md](checks.md#the-execution-surface) lists them, counted from the trusted commit that `checks.md` describes: `git diff --name-status <trusted> <head>`, or for uncommitted changes `git diff --name-status <trusted>` plus the untracked files, and the changed tool configuration: `biome.json`, `biome.jsonc`, `.oxlintrc.json`, `.oxlintrc.jsonc`, `oxlint.config.ts`, and `oxlint.config.mts`, anywhere in the repository.
- The changed files that CI's check suite depends on: `.semgrepignore`, `osv-scanner.toml`, the files under `.github/workflows/`, `.github/actions/`, and `.semgrep/`, and the Biome and oxlint configuration files. Step 1 reviews a change that touches any of them, even when it changes no TypeScript file, so step 6 can report a check the change weakens.

## Pull request

1. A full PR URL selects its host and repository. For a named repository and PR number, construct the full PR URL using the supplied host (default `github.com`). For a bare number alone, the shared PR scripts resolve `origin` from the person's clone, never from a skill's directory. Outside that clone, supply the full PR URL.
   Record the resolved URL, base branch, base commit and head commit from `read.py pr <PR>`.
2. In a clone, run `checkout.py merge-base <PR>` and `checkout.py read <PR> --path <scratch worktree>`.
   Compare the `head` returned by each command with the recorded PR head commit. If either differs, stop before reviewing and report both commits.
   Record the default tip for the check suite with `checkout.py default-branch` when the base repository is origin. Otherwise read the base repository's `.default_branch` over REST and fetch that branch there.
3. Without a clone, read the diff with `gh api repos/<owner>/<repo>/pulls/<number> --hostname <host> -H 'Accept: application/vnd.github.diff'` and the touched files from `repos/<owner>/<repo>/contents/<path>?ref=<head>`. Read the PR again after fetching the diff.
   Compare the latest `pr.headRefOid` with the recorded PR head commit. If it moved, discard the diff and report both commits. Also discard the diff if the PR base commit changed. Report unavailable local checks.

## Branch

Use the branch tip as head and `checkout.py merge-base --head <branch>` for the base. Pass `--base <branch>` for a named base. An unresolved base makes the target unidentifiable.

## Commit range or commit

- `A..B`: base `A`, head `B`.
- `A...B`: base `git merge-base A B`, head `B`.
- One commit `C`: base `C^`, head `C`. A merge commit's base is its first parent; say so. A root commit has no parent: its base is the empty tree, `git hash-object -t tree /dev/null`, so every file in it is added. There is then no base commit to read tool configuration from, so no context tool that needs it runs.

Resolve each name with `git rev-parse --verify <name>^{commit}`. A name that does not resolve makes the target unidentifiable.

## Diff

- **Uncommitted changes** ("my changes", "what I have here"): the base is `HEAD`, the changes are `git -c diff.noprefix=false diff --no-color --no-ext-diff --no-textconv HEAD` plus untracked files from `git ls-files --others --exclude-standard`. The reviewed state is a snapshot.
- **A patch file or pasted diff**: review the patch as the change. To run the context tools, find the commit it applies to: the commit the user names, or `HEAD`. In the temporary worktree at that commit, run `GIT_LFS_SKIP_SMUDGE=1 git -c core.hooksPath=/dev/null apply --check` and then the same without `--check`. If it does not apply cleanly, review the patch by reading alone.

## No target named

A request such as "review my TypeScript changes" or "is this ready to merge?" names no target. Resolve it from the repository, in this order:

1. Uncommitted changes that touch TypeScript files, or the tool configuration and CI files that [What to record](#what-to-record) lists: review them as a snapshot. If the current branch also has commits ahead of `refs/remotes/origin/<default branch>`, review the branch and the uncommitted changes together, and say so: the base is then the branch's base, found against the remote-tracking ref as [Branch](#branch) describes, and the head is the snapshot.
2. A current branch with commits ahead of the default branch: review that branch. Count the commits against `refs/remotes/origin/<default branch>`, as in [Branch](#branch).
3. Otherwise there is no identifiable target.

## No identifiable target

Stop before step 2 and report, without asking a question:

- what you looked for and found, for example "no uncommitted changes, and `main` has no commits ahead of `origin/main`", or "`feature-x` is not a branch or commit here";
- what the review needs: a PR number or URL, a branch name, a commit range such as `main..feature-x`, or a diff.

Outside a git repository, with no PR URL or diff given, the report says that too.

## The temporary worktree

Use `git worktree add` for a detached checkout. A `git archive` export is not a substitute because export attributes can omit or rewrite files. A worktree is not a sandbox. Its `.git` file points into the main repository. Follow `checks.md` before running any tool.
The review never installs `node_modules` or treats a committed copy as trusted dependencies.
1. Record the user's working-tree status. For a PR use [Pull request](#pull-request) and record the script’s `created` result. If it returns an existing worktree, leave it alone and obtain a fresh path before preparing a snapshot or running tools that write files.
2. For other targets, choose a fresh path outside the repository and run `GIT_LFS_SKIP_SMUDGE=1 git -c core.hooksPath=/dev/null worktree add --detach <dir>/typescript-review-<short head SHA> <head commit>`. Use the same checkout options at the base commit for tools that need a base tree. Record each path this run created and its initial HEAD. Report any files stored as LFS pointers as a limit.
3. For an uncommitted snapshot, start at `HEAD` and copy the changes in with `git -c diff.noprefix=false diff --no-color --no-ext-diff --no-textconv --binary HEAD | GIT_LFS_SKIP_SMUDGE=1 git -C <worktree> -c core.hooksPath=/dev/null apply --binary`. Check both commands succeeded. Copy untracked paths from `git ls-files --others --exclude-standard -z` without following symlinks in either tree. Copy a symlink as a symlink (`cp -P`). For a supplied patch, follow [Diff](#diff). If application fails, review by reading alone and report the limit.
4. On every exit, leave pre-existing worktrees alone. For a path this run created, first confirm it is still the same linked worktree and is detached.
   Compare `git rev-parse --verify HEAD` in the target worktree with the initial worktree commit recorded at creation. If it differs or ownership is uncertain, keep the worktree intact and report its path.
   After a match in an owned checkout, remove only known run-owned tool output. Preserve dirty snapshots.
5. For an owned worktree ready to remove, run `python3 <skill dir>/../using-github/scripts/checkout.py remove-clean <worktree>`. Report each retained path and the reason, including copied snapshot files. Do not run `git worktree prune`. Compare the user's final status with the initial status and report any differences.
