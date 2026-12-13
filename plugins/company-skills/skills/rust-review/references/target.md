<!-- Generated from templates/skills/rust-review/references/target.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# Resolving the target and preparing the tree

Read this in steps 1 and 2: how each kind of target becomes a base and a head, what to do when there is none, and how to build and remove the temporary worktree the context tools run in. It starts from golang-review's `target.md`, with the Go file list replaced by Rust's.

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

1. Read the PR's URL, base branch, and head commit with the GitHub tools the host has. With the GitHub MCP server, use `pull_request_read` with method `get` (`html_url`, `base.ref`, `head.sha`). With `gh`, use `gh pr view <PR> --json url,baseRefName,headRefOid`. Where `gh` refuses GraphQL, use `gh api repos/<owner>/<repo>/pulls/<number>`. Parse the host, owner, repository, and number from the URL and use them for every later call. A bare number resolves against the current repository's default remote, so name the resolved PR in the report.
2. In a local clone of that repository, fetch the head and the base tip from the PR's own repository, since `origin` may be a fork. Fetch them one at a time and read each SHA straight after its fetch, because `FETCH_HEAD` keeps only the last fetch: `git fetch https://<host>/<owner>/<repo>.git pull/<number>/head`, then `git rev-parse FETCH_HEAD^{commit}` for the head; the same with `<base branch>` for the base tip. Then read the repository's default branch: `base.repo.default_branch` in the `pull_request_read` or `gh api repos/<owner>/<repo>/pulls/<number>` response, or `gh api repos/<owner>/<repo> --jq .default_branch`. Fetch it the same way for the default tip. `checks.md` reads the review's own inputs where the base meets the default tip. When the base branch is the default branch, the default tip is the base tip. Fetching writes only to `.git`, not the working tree. Check that the fetched head equals the head commit; if it does not, the PR moved during the fetch, so read it again.
3. The base is `git merge-base <head commit> <base tip SHA>`, which gives the same diff GitHub shows.
4. Without a local clone, read the diff (`pull_request_read` method `get_diff`, or `gh pr diff <url>`) and the head versions of the files it touches (`get_file_contents` at the head SHA). Review from those alone, and cite head-commit CI evidence only for findings.

## Branch

The head is the branch's tip commit. The base is `git merge-base refs/remotes/origin/<base branch> <branch>`, written with the full remote-tracking ref, not the bare branch name: a bare `main` names the local branch, which can be behind the remote, so the diff would count other people's commits as part of the change, and a clone may have no local `main` at all. Use the local branch only when `git rev-parse --verify refs/remotes/origin/<base branch>` fails, and record which ref the base came from. The base branch is the one the user named, or else the default branch, found by the first of these that works:

1. `git symbolic-ref --short refs/remotes/origin/HEAD`, with `origin/` stripped. It fails with `not a symbolic ref` when `origin/HEAD` was never set, as in a repository that added its remote after `git init`.
2. The `HEAD branch:` line of `git remote show origin`, which asks the remote.
3. A local `main` or `master`, whichever exists.

If none of these gives a branch, treat the target as unidentifiable.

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

Context tools run in a worktree made with `git worktree add`, so that the user's working tree, index, and branch stay as they were. A `git archive` export, a copy of the files, or a checkout in the user's tree is not a substitute. An archive leaves out files marked `export-ignore` and rewrites `export-subst` ones. The tools would then not run on the reviewed commit. A checkout in the user's tree would change it.

The worktree is not a sandbox. Code run in it would run as the user and could write anywhere the user can. Writable places include the main repository's `.git` directory, named in the worktree's `.git` file. So the review runs none of the change's code. The rules in `checks.md` on what the review never runs, and on the Rust execution surface, are what protect the user.

Checking out the change's code must run none of it. Run every git command that checks out or updates files in the worktree (`worktree add`, and `apply` in it) with `GIT_LFS_SKIP_SMUDGE=1 git -c core.hooksPath=/dev/null …`. Without them, `worktree add` runs the repository's `post-checkout` hook before the change has been read, and Git LFS downloads large files over the network. Files stored in LFS stay as pointer files; a tool that reads one sees only the pointer, which is a limit, not a finding.

The new worktree has no `target/` directory, and the review never builds one. A `target/` or vendored directory that the change commits is the change's code, never a build output to run.

1. Apply the [Git filter guard](#git-filter-guard). Proceed only when it permits a worktree. Use the status recorded at target resolution.
2. Choose a directory outside the repository: the host's scratch directory, or one from `mktemp -d`.
3. Create the worktree at the head: `GIT_LFS_SKIP_SMUDGE=1 git -c core.hooksPath=/dev/null worktree add --detach <dir>/rust-review-<short head SHA> <head commit>`. This writes only under `.git/worktrees/`.
4. For uncommitted changes, create it at `HEAD` instead. Then copy the changes in with `git -c diff.noprefix=false diff --no-color --no-ext-diff --no-textconv --binary HEAD | GIT_LFS_SKIP_SMUDGE=1 git -C <worktree> -c core.hooksPath=/dev/null apply --binary`, and copy each untracked file from `git ls-files --others --exclude-standard -z` to the same path in the worktree, copying a symlink as a symlink (`cp -P`), never the file it points to. The flags keep the user's git config, such as `diff.noprefix`, `color.diff`, an external diff tool or a `textconv` driver, out of the patch. A patch file is applied the same way. If `apply` fails, remove the worktree, review the snapshot by reading alone and report why the patch did not apply.
5. Remove it on every exit from here on, including a stop: `git worktree remove --force <worktree>`. Do not run `git worktree prune`, which also deletes the records of the user's other worktrees whose directories are missing, such as ones on an unmounted drive. Remove the temporary directory from `checks.md` with it.
6. Before the report, run `git status --porcelain` again for the user's tree. Any difference from step 1 is reported, with the paths.
