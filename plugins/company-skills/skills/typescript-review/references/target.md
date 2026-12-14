<!-- Generated from templates/skills/typescript-review/references/target.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# Resolving the target and preparing the tree

Read this in steps 1 and 2: how each kind of target becomes a base and a head, what to do when there is none, and how to build and remove the temporary worktree the context tools run in. It starts from golang-review's `target.md`, with the Go file list replaced by TypeScript's.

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
- From that list, the changed TypeScript files and the packages they belong to. TypeScript files are the source files `.ts`, `.tsx`, `.mts`, and `.cts`, and the JavaScript files in a TypeScript repository, `.js`, `.jsx`, `.mjs`, and `.cjs`. A package is the nearest directory above a file with a `package.json`. Also list a changed `package.json`, `pnpm-workspace.yaml`, `.npmrc`, `tsconfig` file (`tsconfig.json`, `tsconfig.*.json`, or one a `tsconfig` names in `extends`), and lockfile (`pnpm-lock.yaml`, `package-lock.json`, `yarn.lock`, or `bun.lock`). A change to one of those is a TypeScript change even when no source file changes.
- The changed files on the execution surface, as [checks.md](checks.md#the-execution-surface) lists them, counted from the trusted commit that `checks.md` describes: `git diff --name-status <trusted> <head>`, or for uncommitted changes `git diff --name-status <trusted>` plus the untracked files, and the changed tool configuration: `biome.json`, `biome.jsonc`, `.oxlintrc.json`, `.oxlintrc.jsonc`, `oxlint.config.ts`, and `oxlint.config.mts`, anywhere in the repository.
- The changed files that CI's check suite depends on: `.semgrepignore`, `osv-scanner.toml`, the files under `.github/workflows/`, `.github/actions/`, and `.semgrep/`, and the Biome and oxlint configuration files. Step 1 reviews a change that touches any of them, even when it changes no TypeScript file, so step 6 can report a check the change weakens.

## Pull request

1. Run `read.py pr <PR>` for the URL, base branch and head commit. Record the resolved URL.
2. Inside a clone, use `checkout.py merge-base <PR>` for the comparison, and `checkout.py read <PR> --path <scratch worktree>` for the detached review tree. Compare the returned head against the metadata. Stop if the head moved. Use `checkout.py default-branch` for the default tip when the pull request's base repository is at origin. For another base repository, read its `.default_branch` over REST and fetch the branch from that repository. Record the default tip for the check suite.
3. Without a clone, read the diff using `gh api repos/<owner>/<repo>/pulls/<number> --hostname <host> -H 'Accept: application/vnd.github.diff'` and the touched file contents from `repos/<owner>/<repo>/contents/<path>?ref=<head>`. Review from that evidence and report the unavailable local checks.

## Branch

The head is the branch's tip commit. Get the base with using-github's `checkout.py merge-base --head <branch>`. Pass `--base <branch>` when the user names a base. If the base cannot be resolved, treat the target as unidentifiable.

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

Context tools run in a worktree made with `git worktree add`, so that the user's working tree, index, and branch stay as they were. A `git archive` export, a copy of the files, or a checkout in the user's tree is not a substitute. An archive leaves out files marked `export-ignore` and rewrites `export-subst` ones. The tools would then not run on the reviewed commit. A checkout in the user's tree would change it.

The worktree is not a sandbox. Code run in it would run as the user and could write anywhere the user can. Writable places include the main repository's `.git` directory, named in the worktree's `.git` file. So the review runs none of the change's code. The rules in `checks.md` on what the review never runs, and on the TypeScript execution surface, are what protect the user.

Checking out the change's code must run none of it. Run every git command that checks out or updates files in the worktree (`worktree add`, and `apply` in it) with `GIT_LFS_SKIP_SMUDGE=1 git -c core.hooksPath=/dev/null …`. Without them, `worktree add` runs the repository's `post-checkout` hook, and any hook manager it starts, such as husky or lefthook, before the change has been read, and Git LFS downloads large files over the network. Files stored in LFS stay as pointer files; a tool that reads one sees only the pointer, which is a limit, not a finding.

The new worktree has no `node_modules`, and the review never installs one. A `node_modules` directory that the change commits is the change's code, never the change's installed dependencies.

1. Record `git status --porcelain` for the user's tree.
2. Choose a directory outside the repository: the host's scratch directory, or one from `mktemp -d`.
3. For a pull request, use the detached worktree made in [Pull request](#pull-request). For other targets, create the worktree at the head: `GIT_LFS_SKIP_SMUDGE=1 git -c core.hooksPath=/dev/null worktree add --detach <dir>/typescript-review-<short head SHA> <head commit>`. This adds a worktree record under `.git/worktrees/`.
4. For uncommitted changes, create it at `HEAD` instead. Then copy the changes in with `git -c diff.noprefix=false diff --no-color --no-ext-diff --no-textconv --binary HEAD | GIT_LFS_SKIP_SMUDGE=1 git -C <worktree> -c core.hooksPath=/dev/null apply --binary`, and copy each untracked file from `git ls-files --others --exclude-standard -z` to the same path in the worktree. The flags keep the user's git config, such as `diff.noprefix`, `color.diff`, an external diff tool or a `textconv` driver, out of the patch. A patch file is applied the same way. If `apply` fails, remove the worktree, review the snapshot by reading alone,.
5. Remove it on every exit from here on, including a stop: `git worktree remove --force <worktree>`. Do not run `git worktree prune`, which also deletes the records of the user's other worktrees whose directories are missing, such as ones on an unmounted drive. Remove a base worktree, if `context-tools.md` had you make one, the same way. Make a base worktree exactly as this one, at the base commit.
6. Before the report, run `git status --porcelain` again for the user's tree. Any difference from step 1 is reported, with the paths.
