<!-- Generated from templates/skills/rust-review/references/target.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# Resolving the target and preparing the tree

Read this in steps 1 and 2: how each kind of target becomes a base and a head, what to do when there is none, and how to build and remove the temporary worktree the context tools run in. It starts from golang-review's `target.md`, with the Go file list replaced by Rust's.

Load the using-github skill for its rules. Its shared scripts are in `<skill dir>/../using-github/scripts/`.

## Contents

- [Git filter guard](#git-filter-guard)
- [Safe source reads](#safe-source-reads)
- [What to record](#what-to-record)
- [Pull request](#pull-request)
- [Branch](#branch)
- [Commit range or commit](#commit-range-or-commit)
- [Diff](#diff)
- [No target named](#no-target-named)
- [No identifiable target](#no-identifiable-target)
- [The temporary worktree](#the-temporary-worktree)

## Git filter guard

Before the first status, working-tree diff, or checkout, inspect effective Git configuration in the local clone. Use `git config --includes --name-only --get-regexp '^filter\..*\.(clean|smudge|process)$'`. Exit 1 with no matches and no error permits those operations. If a matching key exists or the query otherwise fails, use committed evidence only. A checkout can invoke an installed filter selected by the change's `.gitattributes`. Reading status or diffing a working tree can run clean filters too. Disabling hooks and skipping Git LFS downloads do not disable these commands. See [Git attributes](https://git-scm.com/docs/gitattributes#_filter).

In committed-only mode, compare commits with `git diff --no-ext-diff --no-textconv <base> <head>` and read objects as below. Do not run status, compare against the working tree, apply a patch, or create a worktree. Record the limit without quoting filter commands or settings. Review a supplied patch as text only. For an unnamed target, check the current branch's committed difference against the default and report that uncommitted changes could not be inspected. If the request needs a local snapshot, stop and report that the snapshot is unavailable.

## Safe source reads

Apply this rule from target resolution to the report, before inspecting a manifest, a toolchain file, source, configuration, or any other repository file. For committed content, check the entry at the relevant commit with `git --literal-pathspecs ls-tree <commit> -- <path>`. Read only regular blob modes `100644` and `100755` with `git show <commit>:<path>`. Do not follow symlink entries (`120000`) or enter submodules. When using GitHub tools, use the diff or verify that the file is a regular blob rather than following a content endpoint that may dereference a link.

For a snapshot, inspect the path and each parent without following symlinks. Read only regular files reached entirely through directories inside the snapshot. If you cannot verify a path, leave it unread. For skipped symlinks, list their paths under limits. Resolve links for classification only, as [the symlink scan](checks.md#symlinks) does, and never read the targets to classify them. This rule covers source reads even when no context tool runs.

## What to record

- The target as the user gave it.
- The repository: its local path, and the PR's URL for a pull request.
- The reviewed state: the full base and head commit SHAs, or, for uncommitted changes, the commit they sit on and the words "plus uncommitted changes". A snapshot is not a commit, so `review-post` cannot post a review of it until it is committed.
- The changed files from `git diff --name-status <base> <head>`. For uncommitted changes there is no head commit: the list is `git diff --name-status HEAD` plus the untracked files from `git ls-files --others --exclude-standard`.
- From that list, the changed Rust files and the crates they belong to. Rust files are the `.rs` source files, `build.rs` among them. A crate is the nearest directory above a file with a `Cargo.toml` that has a `[package]` table. Also list a changed `Cargo.toml` and `Cargo.lock`. A change to one of those is a Rust change even when no source file changes.
- The changed files on the execution surface, as [checks.md](checks.md#the-execution-surface) lists them, counted from the trusted commit that `checks.md` describes: `git diff --name-status <trusted> <head>`, or for uncommitted changes `git diff --name-status <trusted>` plus the untracked files. Also list the changed tool configuration: `rustfmt.toml`, `.rustfmt.toml`, `deny.toml`, the files under `.semgrep/`, and `.semgrepignore`, anywhere in the repository.
- The changed files that CI's check suite depends on: the files under `.github/workflows/`, `.github/actions/`, and `.semgrep/`, and `deny.toml`, `rustfmt.toml`, `.rustfmt.toml`, `clippy.toml`, `.clippy.toml`, `.config/nextest.toml`, `rust-toolchain.toml`, `rust-toolchain`, `.cargo/config.toml`, `.cargo/config`, `.semgrepignore`, and a `Cargo.toml` whose `[lints]`, `[workspace.lints]`, or `lints.workspace` the change edits. Step 1 reviews a change that touches any of them, even when it changes no Rust file, so step 6 can report a check the change weakens.

## Pull request

1. A full PR URL selects its host and repository. For a named repository and PR number, construct the full PR URL using the supplied host (default `github.com`). For a bare number alone, the shared PR scripts resolve `origin` from the person's clone, never from a skill's directory. Outside that clone, supply the full PR URL.
   Record the resolved URL, base branch, base commit and head commit from `read.py pr <PR>`.
2. Apply the [Git filter guard](#git-filter-guard) first. In committed-only mode, use commit objects or the GitHub diff and skip checkout. For a permitted checkout, follow [Safe source reads](#safe-source-reads). In a clone, run `checkout.py merge-base <PR>` and `checkout.py read <PR> --path <scratch worktree>`.
   Compare the `head` returned by each command with the recorded PR head commit. If either differs, stop before reviewing and report both commits.
   Record the default tip for the check suite with `checkout.py default-branch` when the base repository is origin. Otherwise read the base repository's `.default_branch` over REST and fetch that branch there.
3. Without a clone, read the diff with `gh api repos/<owner>/<repo>/pulls/<number> --hostname <host> -H 'Accept: application/vnd.github.diff'` and the touched files from `repos/<owner>/<repo>/contents/<path>?ref=<head>`. Read the PR again after fetching the diff.
   Compare the latest `pr.headRefOid` with the recorded PR head commit. If it moved, discard the diff and report both commits. Also discard the diff if the PR base commit changed. Report unavailable local checks.

## Branch

Use the branch tip as head and `checkout.py merge-base --head <branch>` for the base. Pass `--base <branch>` for a named base. An unresolved base makes the target unidentifiable.

## Commit range or commit

- `A..B`: base `A`, head `B`.
- `A...B`: base `git merge-base A B`, head `B`.
- One commit `C`: base `C^`, head `C`. A merge commit's base is its first parent; say so. An explicitly requested root commit has no parent: its base is the empty tree, `git hash-object -t tree /dev/null`, so every file in it is added. There is then no base commit to read tool configuration from, so no context tool that needs it runs.

Resolve each name with `git rev-parse --verify <name>^{commit}`. A name that does not resolve makes the target unidentifiable.

## Diff

- **Uncommitted changes** ("my changes", "what I have here"): the base is `HEAD`, the changes are `git -c diff.noprefix=false diff --no-color --no-ext-diff --no-textconv HEAD` plus untracked files from `git ls-files --others --exclude-standard`. The reviewed state is a snapshot.
- **A patch file or pasted diff**: review the patch as the change. To run the context tools, find the commit it applies to: the commit the user names, or `HEAD`. In the temporary worktree at that commit, run `GIT_LFS_SKIP_SMUDGE=1 git -c core.hooksPath=/dev/null apply --check` and then the same without `--check`. If it does not apply cleanly, review the patch by reading alone.

## No target named

A request such as "review my Rust changes" or "is this ready to merge?" names no target. Resolve it from the repository, in this order:

1. Uncommitted changes that touch Rust files, or the tool configuration and CI files that [What to record](#what-to-record) lists: review them as a snapshot. If the current branch also has commits ahead of `refs/remotes/origin/<default branch>`, review the branch and the uncommitted changes together, and say so: the base is then the branch's base, found against the remote-tracking ref as [Branch](#branch) describes, and the head is the snapshot.
2. A current branch with commits ahead of the default branch: review that branch. Count the commits against `refs/remotes/origin/<default branch>`, as in [Branch](#branch).
3. Otherwise there is no identifiable target. A clean checkout with no commits ahead of the default branch is not a change. Stop even when HEAD is the root commit. Do not substitute HEAD, its parent diff, the root commit against an empty tree, or a review of all files for an unnamed target.

## No identifiable target

Stop before step 2 and report, without asking a question:

- what you looked for and found, for example "no uncommitted changes, and `main` has no commits ahead of `origin/main`", or "`feature-x` is not a branch or commit here";
- what the review needs: a PR number or URL, a branch name, a commit range such as `main..feature-x`, or a diff.

Outside a git repository, with no PR URL or diff given, the report says that too.

## The temporary worktree

Use `git worktree add` for a detached checkout. A `git archive` export is not a substitute because export attributes can omit or rewrite files. A worktree is not a sandbox. Its `.git` file points into the main repository. Follow `checks.md` before running any tool.
Apply the [Git filter guard](#git-filter-guard) before status, diff, checkout or cleanup. In committed-only mode, skip the worktree entirely. The review never builds a `target/` directory or executes a committed build output.
1. Record the user's working-tree status. For a PR use [Pull request](#pull-request) and record the script’s `created` result. If it returns an existing worktree, leave it alone and obtain a fresh path before preparing a snapshot or running tools that write files.
2. For other targets, choose a fresh path outside the repository and run `GIT_LFS_SKIP_SMUDGE=1 git -c core.hooksPath=/dev/null worktree add --detach <dir>/rust-review-<short head SHA> <head commit>`. Use the same checkout options at the base commit for tools that need a base tree. Record each path this run created and its initial HEAD. Report any files stored as LFS pointers as a limit.
3. For an uncommitted snapshot, start at `HEAD` and copy the changes in with `git -c diff.noprefix=false diff --no-color --no-ext-diff --no-textconv --binary HEAD | GIT_LFS_SKIP_SMUDGE=1 git -C <worktree> -c core.hooksPath=/dev/null apply --binary`. Check both commands succeeded. Copy untracked paths from `git ls-files --others --exclude-standard -z` without following symlinks in either tree. Copy a symlink as a symlink (`cp -P`). For a supplied patch, follow [Diff](#diff). If application fails, review by reading alone and report the limit.
4. On every exit, leave pre-existing worktrees alone. For a path this run created, first confirm it is still the same linked worktree and is detached.
   Compare `git rev-parse --verify HEAD` in the target worktree with the initial worktree commit recorded at creation. If it differs or ownership is uncertain, keep the worktree intact and report its path.
   After a match in an owned checkout, remove only known run-owned tool output. Preserve dirty snapshots.
5. For an owned worktree ready to remove, run `python3 <skill dir>/../using-github/scripts/checkout.py remove-clean <worktree>`. Report each retained path and the reason, including copied snapshot files. Do not run `git worktree prune`. Compare the user's final status with the initial status and report any differences.
