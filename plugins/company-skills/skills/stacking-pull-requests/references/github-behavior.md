# What GitHub does with a stack

Read this when your report needs to explain a merge, a CI run, or GitHub's rebase.
Read it also when the local record of a stack and GitHub's record disagree.
The examples come from `cipherstash/stack` and are labelled with their dates.
Other repositories have their own rules, so check the repository's settings before you rely on an example.

## Contents

- [Setup](#setup)
- [Sources](#sources)
- [After the bottom pull request merges](#after-the-bottom-pull-request-merges)
- [`sync` pushes over GitHub's rebase](#sync-pushes-over-githubs-rebase)
- [Merging a group](#merging-a-group)
- [CI](#ci)
- [`init` records the local `<base>` commit](#init-records-the-local-base-commit)
- [Open questions](#open-questions)

## Setup

GitHub's documentation says that stacked pull requests need no setup.
GitHub announced the public preview on 30 July 2026, and general availability on 6 October 2026.
`gh api repos/{owner}/{repo}/stacks` lists a repository's stacks.

## Sources

The facts in this skill about what GitHub does were checked against these pages on 2 December 2026:

- [The gh-stack source code](https://github.com/github/gh-stack)
- [About stacked pull requests](https://docs.github.com/en/pull-requests/get-started/about-stacked-prs)
- [Stacked pull requests reference](https://docs.github.com/en/pull-requests/reference/stacked-pull-requests)
- [gh stack command reference](https://docs.github.com/en/pull-requests/reference/stacked-prs-cli-commands)
- [Managing stacked pull requests](https://docs.github.com/en/pull-requests/how-tos/create-pull-requests/managing-stacked-pull-requests)
- [Merging stacked pull requests](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/merging-stacked-pull-requests)
- [Troubleshooting stacked pull requests](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-stacked-pull-requests)
- [Optimizing CI for stacked pull requests](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/optimizing-ci-for-stacked-pull-requests)
- [Linking a pull request to an issue](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue)
- [GitHub's changelog of 6 October 2026](https://github.blog/changelog/2026-10-06-stacked-pull-requests-generally-available)

The pages do not always agree. Where they differ, this skill says so instead of choosing one.

## After the bottom pull request merges

Example: `cipherstash/stack` #1094 merged on 7 October 2026. GitHub then did these things:

1. GitHub changed the base of the next pull request, #1095, to `main`.
2. GitHub deleted the merged branch, because that repository deletes branches after a merge.
3. GitHub rebased the remaining branches and force-pushed them. GitHub was the committer, and marked the commits as verified.

The changelog of 6 October 2026 says GitHub signs the commits of this rebase when the branch rules require signed commits, or when any of the original commits was signed.

## `sync` pushes over GitHub's rebase

The gh-stack v0.3.0 source shows that `sync` replaces GitHub's rebased commits.

- In `cmd/sync.go`, `sync` force-pushes whenever it has rebased a branch.
- In `internal/git/gitops.go`, the lease for each branch is the commit that `sync` fetched immediately before the push.

So the lease always passes, and every remaining pull request gets new commits and a new CI run.
That finding comes from reading the source, not from a run.

## Merging a group

The reference page says that a merge with the merge-commit method makes one merge commit for each pull request in the group.
The changelog of 6 October 2026 says this replaced one merge commit for the whole group.

A run two days later found the old behaviour. A group merge in `cipherstash/stack` on 8 October 2026 made one merge commit, `6f388478c`, for four pull requests, and its title named only the top pull request, #1110.
No run since has checked which behaviour holds now.
To be sure of one merge commit for each pull request, merge them one at a time from the bottom.

Do not do that in a spec's main stack or feature stack where a version bump check runs. Only the bottom pull request has the bump, so the next one fails the check once it targets the default branch. Merge those stacks from the top.

GitHub's pages disagree on whether a group merge is all or nothing.
The reference page and the `gh stack` command reference call it a single operation.
The troubleshooting page says that a failure stops the merge at that pull request, and the pull requests below it that merged stay merged.
The command reference says that with a merge queue, the pull requests can land in separate groups rather than all at once.
So after a merge, check each pull request's state before you report it.

## CI

GitHub evaluates rules, required checks, and workflows for every pull request in a stack against the stack's trunk, which need not be the default branch.
So a workflow filtered to pull requests into the trunk runs for a pull request in the middle of a stack.

GitHub's page on CI for stacks names two fields for a workflow:

- `github.event.pull_request.base.ref` is the pull request's own base branch, the branch of the pull request below it. The page defines the lowest unmerged pull request as the one whose `stack.base.ref` equals its `base.ref`, so only that pull request targets the trunk.
- `github.event.pull_request.stack.base.ref` is the branch the whole stack targets, such as `main`.

Example: `cipherstash/stack` pull request #1580 was in the middle of a stack.
That repository's `codeql.yml` and `osv-scanner.yml` workflows start only for pull requests into `main`.
Both still ran for #1580 on 17 November 2026.

For pull requests that are not in a stack, GitHub matches the workflow filter against each pull request's own base branch.
So those workflows do not start for the upper pull requests.

## `init` records the local `<base>` commit

`init` records the commit of your local `<base>` as the base of the bottom branch.
`init` does this even when the bottom branch starts from a newer commit on `origin/<base>`.

Example, from a run on 20 November 2026:

- Local `main` was five commits behind `origin/main`.
- The bottom branch had been rebased onto `origin/main` before `init`.
- After `init`, `gh stack view --json` showed the local `main` commit as the bottom branch's `base`, with `"needsRebase": false`.
- The stack on GitHub showed the `origin/main` commit as the base of the bottom pull request.

An earlier version of this guide is in cipherstash/stack#1733.

A CodeRabbit review of it found a risk in gh-stack's source.
Sometimes gh-stack cannot find where a branch started.
In that case, gh-stack uses the recorded base as the starting point for a rebase.
With an out-of-date base, the rebase replays commits that `origin/<base>` already has.
The replay can stop on conflicts, or repeat work.

A test on 25 November 2026, with a local remote and no GitHub, found the risk is smaller:

- `init` recorded the old local commit, as above.
- The first `gh stack rebase` printed `Trunk main fast-forwarded to <commit>`, and recorded the new commit as the base.
- No `rebase` or `sync` replayed any commit from `main`.

The v0.3.0 source explains this. `cascadeRebase` in `cmd/utils.go` rebases the bottom branch with a plain `git rebase <base>`. That command does not use the recorded base.
The recorded base is used only after GitHub reports that it retargeted the stack.
Nobody has tested that case, because it needs GitHub.

Step 3 of SKILL.md updates the local `<base>` before `init`, so the record is right from the start.

## Open questions

Nobody had checked these in a run when this skill was written:

- After the resets in step 8 of SKILL.md, does `gh stack view --json` mark the merged branch as merged, once it has GitHub's data? Does it update the old commit IDs? A test without GitHub showed the merged branch still listed, with old commit IDs.
- `github.base_ref` is not named on GitHub's page on CI for stacks. It probably matches `github.event.pull_request.base.ref`, the pull request's own base, but no run has checked it.
- Does GitHub's API accept auto-merge for a stacked pull request yet? On 1 December 2026 it still refused it for a stacked pull request in `cipherstash/skills`, with "Auto-merge is not supported for stacked pull requests". The changelog of 6 October 2026 said the feature was rolling out.
- Does the **Rebase stack** button sign its commits? The pages disagree. The reference page says the rebase generates signed commits, and the merging page and the changelog of 6 October 2026 say GitHub creates signed replacement commits. The page on managing stacks says commits from a server-side rebase are not signed. Either way, GitHub's commits never carry the user's signature, so the boundaries in SKILL.md still rule out the button.
- When a merge from higher up lands several pull requests at once, do the `Closes` lines of the pull requests above the bottom close their issues?
- How does the ruleset setting `require_extra_approval_for_unattributed_changes` treat the rebase that GitHub runs after a merge?
- After GitHub retargets a stack, does an out-of-date recorded base make `rebase` or `sync` replay commits from `<base>`?

If a run answers one of these questions, say so in the report, so that someone can update this skill.
