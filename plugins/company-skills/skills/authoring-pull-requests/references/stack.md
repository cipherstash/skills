<!-- Generated from templates/skills/authoring-pull-requests/references/stack.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# Stack operations

## Contents

- [What a stack is](#what-a-stack-is)
- [When to use a stack](#when-to-use-a-stack)
- [Never wait for a person](#never-wait-for-a-person)
- [Worktrees that are yours](#worktrees-that-are-yours)
- [Inputs](#inputs)
- [1. Check the tools](#1-check-the-tools)
- [2. Check before every rebase or push](#2-check-before-every-rebase-or-push)
- [3. Create the stack](#3-create-the-stack)
- [4. Add a branch](#4-add-a-branch)
- [5. Push and open the pull requests](#5-push-and-open-the-pull-requests)
- [6. Update the stack after a change lower down](#6-update-the-stack-after-a-change-lower-down)
- [7. Sync when the trunk moves](#7-sync-when-the-trunk-moves)
- [8. After the bottom pull request merges](#8-after-the-bottom-pull-request-merges)
- [9. Merge only when the request asks](#9-merge-only-when-the-request-asks)
- [Restructure a stack](#restructure-a-stack)
- [Report](#report)

## What a stack is

A stack is an object that GitHub stores.
The stack links two or more pull requests in a single line.
The bottom pull request targets the stack's trunk.
GitHub's [reference on stacked pull requests](https://docs.github.com/en/pull-requests/reference/stacked-pull-requests) says the trunk is the default branch unless you choose another, such as a release branch or a long-lived feature branch.
Each pull request above it targets the branch of the pull request below it.

Choose the trunk and membership from the request:

| Requested result | Stack from bottom to top | Merge order |
| --- | --- | --- |
| Land tickets directly on the default branch | Ticket PRs targeting the default branch, then one another | Merge the top ticket |
| Land the feature and tickets together | Feature PR targeting the default branch, then ticket PRs | Merge the top ticket |
| Collect tickets on the feature branch first | Ticket PRs with the feature branch as trunk. Keep its PR to the default branch outside the stack | Merge the top ticket, then the separate feature PR when ready |

For a spec, keep its closing lines on the PR into the default branch that delivers the work. With a feature branch, that is the feature PR.

When pull requests are in a stack, GitHub:

- shows a stack map on each pull request
- applies the trunk's rules and checks to every pull request in the stack, whatever branch the trunk is, as the [reference](https://docs.github.com/en/pull-requests/reference/stacked-pull-requests) says
- merges a pull request together with every unmerged pull request below it
- rebases the rest of the stack after the bottom pull request merges

For detail on merges, CI, and GitHub's rebase, read the [reference on what GitHub does with a stack](github-behavior.md).

## When to use a stack

Build a stack in these cases:

- The user asks for a stack, a "PR stack", or stacked pull requests.
- You split one change into several pull requests, and each needs the code in the pull request below it.

Open independent pull requests against the default branch instead, with authoring-pull-requests.
Each branch in a stack has one branch below it and at most one above it.
A branch might need the code from two other branches.
A stack cannot hold that branch, so stop before you create anything.
Report the branch and the two branches it needs.
Say that the work must form a single line before it can be stacked.
Do not choose a split yourself.
Every branch must be in the same repository, because GitHub does not support stacks across forks.

## Never wait for a person

Invoking this skill is the request for its outcome: a stack that is built, updated, or merged as the request says.
Never ask the user a question or wait for an answer. Behave the same whether or not a person is present.
Where this skill says to **stop**, take no further action.
Report what you found, what you had already done, and what would let the run go on.
Stop when a required input is missing.
Stop also when something is unexpected and you cannot settle it without losing work.
Where an action loses nothing, take it and report it.

## Worktrees that are yours

Git refuses to check out a branch that another worktree has checked out.
`git rebase --update-refs` leaves it behind, as the [REST reference](rest.md#before-changing-branches) says.
So when another worktree has a stack branch checked out, first decide whose worktree it is.

A worktree in the middle of a rebase or a bisect shows `(detached HEAD)` in `git worktree list`, but Git still holds the branch.
So run `git -C <path> status` in each other worktree that shows `(detached HEAD)`. A stack branch that it names as rebasing or bisecting counts as checked out there.

A worktree is yours when this session created it, either itself or for a subagent it started.
Examples are `git worktree add`, an Agent call with worktree isolation, and a workflow step with `isolation: 'worktree'`.
Match the path to your own command or a returned subagent's result. For a returned worker from an earlier implement-tickets run, rerun `python3 "<skill dir>/../implement-tickets/scripts/worktree_inventory.py" "<progress file>"` in the target clone immediately before relying on a `worktreesLeft` entry. Require that the live inventory verifies the recorded worker identity at that path. Leave uncertain checkouts attached.

When implement-tickets supplies a verified ticket-to-worktree assignment, keep that checkout attached. Use its Stack brief to prepare the rewrite detached and restore the assigned branch after publication. The assignment lasts for that ticket run only.

Every other worktree is someone else's.
That includes the person's, another session's, and one an earlier session created, even under `.claude/worktrees/`.
A worktree's path or branch name never makes it yours.

When a worktree of yours has a stack branch checked out, free the branch and go on:

1. Make sure the subagent that worked in it has returned. While an agent still works in a worktree, treat the worktree as someone else's.
2. Run `git -C <path> status --porcelain`, and keep its lines for the report.
3. Run `git -C <path> switch --detach`. The worktree stays on the same commit, and Git leaves its uncommitted and ignored files where they are, so the detach loses nothing. If it fails, such as during a cherry-pick or a rebase in that worktree, stop, and report the path, the branch, and Git's message. Never abort that cherry-pick or rebase, because it may contain resolved conflicts.
4. Leave the worktree in place. Never remove, reset, clean, or stash it. `git worktree remove` deletes ignored files such as `.env`, and the other commands can discard changes.
5. Report the path, the branch it had checked out, and the lines from item 2. Say that `checkout.py remove-clean <path>` removes it once nothing in it is needed.

When someone else's worktree has a stack branch checked out, stop before you rebase, sync, push, or reset any branch.
Report the worktree's path, its branch, and `git -C <path> status --porcelain`.
The run can go on once whoever works there detaches or removes it, or the request says the worktree is yours to detach.
Do not get past this stop by working from a fresh clone or another directory.
The branch in that worktree would no longer match GitHub.
Whoever works there would find out only when their next push fails.

## Inputs

- **The repository**: the user's clone, with `origin` on GitHub.
- **The work**: the change to split, or the branches that already exist, in order from the bottom. With no branches named and no change to split, stop and report that you need the branches, in order from the bottom.
- **An existing stack**, if any: a stack number, pull request number, or branch.
- **Draft or ready**: draft unless the person asks to open a pull request ready. A person marks an existing draft ready in GitHub.
- **The trunk**: the branch the bottom pull request targets. For an existing stack, it is the bottom pull request's base. For pull requests that exist but are not in a stack, it is the bottom one's current base, unless the request names a trunk. For a new stack, it is a branch the request calls the base, target, or trunk, such as "stack these with feat/42-parser as the base". For tickets landing on the feature branch first, use that branch as trunk and keep its PR outside the stack. With none named, it is the default branch.
- **Signatures after GitHub's rebase**: keep GitHub's commits. Re-sign with the user's key only when the request, the project's `AGENTS.md`, or its `CLAUDE.md` says so.

## 1. Check the tools

Git and authenticated `gh` are required. Use Git 2.38 or later for a rebase. Before any rebase, check `git config --type=bool --get commit.gpgsign` is `true`. Stop before changing any branch if the required tools or signing are unavailable.

From the target clone, run `python3 "<skill dir>/../using-github/scripts/checkout.py" origin`. Use the returned `host`, `owner` and `name` for that clone.
Keep `origin` as the Git remote, including when Git reaches it through the proxy. Set `GH_REPO` to the resolved `<owner>/<repo>` and use that host as `origin_host` in every REST command. Never select a repository from the current branch's push remote.

For a new stack without a named trunk, use using-github's `checkout.py default-branch`. For an existing stack, use its recorded trunk.

## 2. Check before every rebase or push

### Record the starting tips once

Fetch the trunk and each branch from origin. Pin the trunk commit. Create a private run directory under `.scratch/authoring-pull-requests/` at the worktree root, with `*` in its own `.gitignore`. Use it for the lease file and REST payloads. Remove the run's files on exit.

Before the first edit or rewrite, record the remote tips with `python3 "<skill dir>/../using-github/scripts/guard_push.py" record <branch> [<branch> ...] > '<lease file>'`. Keep these original leases through publication.
Record branches in stack order. For existing remote branches, first create any missing local tracking branches at their fetched tips.
Compare each existing branch’s fetched and local tips with its recorded lease. On mismatch stop before rewriting and report the branch and tips.
A proposed new branch needs an empty recorded tip. Keep the original leases through the push.

### Checks before each rebase or push

Follow [Worktrees that are yours](#worktrees-that-are-yours). Verify your local branch holds the corresponding recorded tip before rewriting. Before a rebase, check the replay range's author and subject log. Re-sign only commits the run is authorised to rewrite. Stop on another author's unsigned commit. Use a worktree the run owns. When a rewrite conflicts, abort the run's rebase and report the commits and paths. Push and change no bases after a conflict or a refused lease.

Before pushing, run `python3 "<skill dir>/../using-github/scripts/signatures.py" <prepared parent> <prepared head>` in the worktree. Stop on failure. Preserve `U` and `E` signatures and report `B`, `X`, `Y` or `R`.
Check each branch, using the pinned trunk as the bottom branch’s parent.

## 3. Create the stack

Prepare the branches from the bottom up. Start the first branch from the freshly fetched trunk, and each later branch from the one below. Keep the bottom branch as the base of the second pull request, and so on. Open the drafts, set existing pull request bases when needed, and create the GitHub stack with [Create a stack](rest.md#create-a-stack). Read the stack back before reporting it linked. When all the pull requests already exist, check their membership before changing any branch or base.

## 4. Add a branch

Read the existing stack first and use its actual top as the new branch's base. Follow [Add pull requests to the top](rest.md#add-pull-requests-to-the-top). A branch needed below the top requires the [restructuring procedure](restructuring.md#reorder-rename-or-remove-a-branch).

## 5. Push and open the pull requests

Use [Push rebased branches](rest.md#push-rebased-branches) to push a rewritten line together. New branches use explicit leases for absence. Each pull request has its own title and body. Read each position and the stack size from GitHub, and use those values when adding a stack note to a body. Add the spec's closing lines only in the pull request that is meant to close the spec.

## 6. Update the stack after a change lower down

Follow [Update the stack after a change lower down](rest.md#update-the-stack-after-a-change-lower-down). Use the original tips for forward rebases after a lower branch changes. Verify the whole line before the atomic push. Report checks for the new head separately from any review or check of the earlier commit.

## 7. Sync when the trunk moves

Read GitHub's current stack and remote tips before choosing a rewrite. When GitHub already rebased the stack, use [Keep GitHub's commits](#keep-githubs-commits). Otherwise use the trunk as the new base in the [update procedure](rest.md#update-the-stack-after-a-change-lower-down).

## 8. After the bottom pull request merges

GitHub rebases the remaining pull requests. Read back the remaining stack, its trunk, and each branch's new head before taking action. Stop on mixed or missing head values and report them.

### Keep GitHub's commits

Fetch the new remote tips. Compare old and new commits and the resulting diffs. If a local branch has unpublished work, keep it and report the divergence. For a branch checked against this run's recorded pre-merge tip, adopt GitHub's commit only after the worktree ownership check. Preserve the old tip in a temporary ref until the new branch and diff have been verified. This operation pushes nothing.

### Use the user's signatures

When the request or repository instructions require the user's signatures, first adopt the current GitHub commits. Then use the [stack re-signing procedure](restructuring.md#re-sign-a-branch-in-a-stack). Never re-publish the pre-merge stack commits.

## 9. Merge only when the request asks

For a merge request, report the top pull request's URL and have the person press **Merge** there once every pull request is reviewed and green. A draft must be marked **Ready for review** in order from the bottom. Check a merge or queue state over REST when asked, and report a queued pull request as queued until GitHub shows it merged.

## Restructure a stack

Use the [restructuring procedure](restructuring.md) for reordering, renaming, removing branches, or re-signing. Prepare a complete branch plan before unstacking.

## Report

Give the stack number, repository, trunk, and each pull request from the bottom up with its URL, base, position and draft state as GitHub reports them. Include each changed branch, check result, unresolved conflict or refusal, and retained worktree. When a write succeeded before a later stop, name what remains on GitHub. Give merge instructions only after reading back the intended complete stack.
