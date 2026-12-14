# Resolving the target and preparing the tree

Read this in steps 1 and 2: how each kind of target becomes a base and a head, what to do when there is none, and how to build and remove the temporary worktree the context tools run in.

Load the using-github skill for its rules. Its shared scripts are in `<skill dir>/../using-github/scripts/`.

## Contents

- [What to record](#what-to-record)
- [Pull request](#pull-request)
- [Branch](#branch)
- [Commit range or commit](#commit-range-or-commit)
- [Diff](#diff)
- [No target named](#no-target-named)
- [No identifiable target](#no-identifiable-target)
- [The temporary worktree](#the-temporary-worktree)

## What to record

- The target as the user gave it.
- The repository: its local path, and the PR's URL for a pull request.
- The reviewed state: the full base and head commit SHAs, or, for uncommitted changes, the commit they sit on and the words "plus uncommitted changes". A snapshot is not a commit, so `review-post` cannot post a review of it until it is committed.
- The changed files from `git diff --name-status <base> <head>`. For uncommitted changes there is no head commit: the list is `git diff --name-status HEAD` plus the untracked files from `git ls-files --others --exclude-standard`.
- From that list, the changed Go files and the packages they belong to. Go files are `go.mod`, `go.sum`, `go.work`, and every file the go command compiles into a package: `.go` files, plus, in a directory that holds Go files, cgo and assembly sources and headers (`.c`, `.h`, `.cc`, `.cpp`, `.cxx`, `.hh`, `.hpp`, `.hxx`, `.m`, `.s`, `.S`, `.sx`, `.f`, `.F`, `.for`, `.f90`), SWIG files (`.swig`, `.swigcxx`), and `.syso` objects. The go command compiles these with the package.
- The changed files that CI's check suite depends on. These are `.semgrepignore`, the files under `.github/workflows/`, `.github/actions/`, and `.semgrep/`, and golangci-lint configs, including one that a workflow passes with `--config`. Step 1 reviews a change that touches any of them, even when it changes no Go file.

{% set review_language = "golang" %}
{% include "includes/review-target-pr-and-branch.md" %}

## Commit range or commit

- `A..B`: base `A`, head `B`.
- `A...B`: base `git merge-base A B`, head `B`.
- One commit `C`: base `C^`, head `C`. A merge commit's base is its first parent; say so. A root commit has no parent: its base is the empty tree, `git hash-object -t tree /dev/null`, so every file in it is added. There is then no base commit to run context tools at.

Resolve each name with `git rev-parse --verify <name>^{commit}`. A name that does not resolve makes the target unidentifiable.

## Diff

- **Uncommitted changes** ("my changes", "what I have here"): the base is `HEAD`, the changes are `git -c diff.noprefix=false diff --no-color --no-ext-diff --no-textconv HEAD` plus untracked files from `git ls-files --others --exclude-standard`. The reviewed state is a snapshot.
- **A patch file or pasted diff**: review the patch as the change. To run the context tools, find the commit it applies to: the commit the user names, or `HEAD`. In the temporary worktree at that commit, run `GIT_LFS_SKIP_SMUDGE=1 git -c core.hooksPath=/dev/null apply --check` and then the same without `--check`. If it does not apply cleanly, review the patch by reading alone.

## No target named

A request such as "review my Go changes" or "is this ready to merge?" names no target. Resolve it from the repository, in this order:

1. Uncommitted changes that touch Go files: review them as a snapshot. If the current branch also has commits ahead of `refs/remotes/origin/<default branch>`, review the branch and the uncommitted changes together, and say so: the base is then the branch's base, found against the remote-tracking ref as [Branch](#branch) describes, and the head is the snapshot.
2. A current branch with commits ahead of the default branch: review that branch. Count the commits against `refs/remotes/origin/<default branch>`, as in [Branch](#branch).
3. Otherwise there is no identifiable target.

## No identifiable target

Stop before step 2 and report, without asking a question:

- what you looked for and found, for example "no uncommitted changes, and `main` has no commits ahead of `origin/main`", or "`feature-x` is not a branch or commit here";
- what the review needs: a PR number or URL, a branch name, a commit range such as `main..feature-x`, or a diff.

Outside a git repository, with no PR URL or diff given, the report says that too.

{% include "includes/review-target-worktree.md" %}
