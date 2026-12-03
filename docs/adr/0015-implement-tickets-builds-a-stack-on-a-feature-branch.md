# implement-tickets builds a stack on a feature branch

Status: accepted, 2026-12-02. Amended 2026-12-03 by [ADR 0016](0016-a-feature-branch-is-optional.md): the feature branch is optional. Amended 2026-12-03: fixes move up the stack by rebase, not by merge.

The implement-tickets workflow built a chain: each ticket's pull request based on its first blocker's branch, with no GitHub stack. Every run with more than one ticket since 27 November 2026 was then rebuilt by hand into one shape: a feature PR into `main` at the bottom of a GitHub stack, and each ticket PR on the one below. The rebuilds cost retargeted pull requests, merges whose conflicts were resolved by hand, and reverted version bumps, and GitHub refuses to change the base of a pull request once it is in a stack. So we decided that, for every spec with more than one ticket, the workflow builds that shape itself: a feature branch, its feature PR into `main` at the bottom, and the ticket PRs stacked in one line above it (see **Feature branch**, **Feature PR** and **Trunk** in GLOSSARY). The person still marks pull requests ready and presses Merge.

How the workflow builds it:

- **One ticket, no stack.** A spec with one ticket gets one pull request into `main`, which carries the version bump.
- **Only the feature PR bumps the version.** Ticket PRs never change the plugin manifests. Every pull request in the stack lands in `main`, so one bump per spec is enough, and bumps on ticket PRs conflicted on every sync. If `main` releases past the bump before the stack merges, the feature branch is bumped again and the branches above are rebased onto the bump like any fix.
- **The feature PR opens first.** When the run starts, the workflow creates the feature branch with the version bump as its first commit, since GitHub opens no pull request without changes. It opens the feature PR as a draft before any ticket is built, listing the tickets it will hold. Every ticket branch inherits the bump, so each ticket PR is above `main`'s version for as long as the bump is.
- **Closes lines.** The feature PR closes the spec and every ticket. GitHub links a closing keyword only while a pull request targets the default branch, and a ticket PR merged with the whole stack is never retargeted first. Each ticket PR still keeps its own `Closes #N` and says that the feature PR closes it.
- **The whole stack merges together.** The person presses Merge on the top pull request once every pull request is reviewed and green, so the stack lands in `main` at once, with one merge commit per pull request, when the merge succeeds. A merge that fails partway stops at the failed pull request: the ones below it stay merged in `main`, and the failed one and those above it stay open. The person fixes the failed pull request and presses Merge on the top one again. GitHub cannot merge a pull request in the middle on its own. Merging the feature PR alone would release a version with no ticket in it, and a ticket PR retargeted to `main` afterwards would no longer be above `main`'s version. The run report says this.
- **One line.** A stack is a single line, so tickets that branch in the blocked-by graph are put in order: blockers first, then ticket number. Tickets still build in parallel from their real blocker. The Stack phase then rebases each branch onto the one below it, in that order, and stops on any conflict.
- **REST creates the stack.** On a first run, one `POST repos/{owner}/{repo}/stacks` call, at the end of the Stack phase, once every base is final. On a rerun, `POST repos/{owner}/{repo}/stacks/{n}/add` adds the new pull requests to the top of the existing stack instead. GitHub refuses to change the base of a pull request in a stack, and `gh stack` needs GraphQL, which cloud sessions cannot use. stacking-pull-requests describes this REST path beside `gh stack`, and the workflow points to it.
- **Fixes move up by rebase.** The branches above a fixed branch are rebased onto it, signed with the user's key, and pushed with `--force-with-lease`. A conflict stops the run and is reported, never resolved by an agent. GitHub's [page on managing stacked pull requests](https://docs.github.com/en/pull-requests/how-tos/create-pull-requests/managing-stacked-pull-requests) documents this way, and says to rebase locally when commits must be signed.
- **The person marks pull requests Ready**, from the bottom up, and the run report gives that order. The workflow still never marks a pull request Ready and never merges.
- **Reruns join the stack.** `base <branch>` names an existing feature branch. The run reuses its feature PR, updates ticket PRs already in the stack in place, and adds new ticket PRs to the top of its stack. It bumps the feature branch again only if the branch is no longer above `main`'s version.
- **"Chain" goes.** Nothing builds a chain after this, so the word leaves GLOSSARY, CONTRIBUTING, AGENTS.md, the README and the skills, and #140 is closed unmerged. "Integration branch" leaves the same files, and the comments in the version bump check script and its tests.
- **Order of work.** This lands after #220 and #225, which change the same workflow script, and after #247, which corrects stacking-pull-requests' facts about GitHub stacks.

## Considered options

- **Keep the chain** (#140, which names it a chain and forbids `gh stack`). Rejected: the output was not the shape anyone merged, so every run ended in a hand rebuild.
- **A stack only when the person asks for one.** Rejected: the workflow, its tests and its run report would have to support both shapes.
- **A bump on every ticket PR.** Rejected: the bumps conflict whenever fixes move up the stack.
- **Build each ticket on the one below it, one at a time.** Rejected: runs take longer, and parallel builds already work.
- **Create the stack with the first ticket PR and add to it.** Rejected: a base that must change later cannot change once the pull request is in a stack.
- **Merge one pull request at a time from the bottom.** Rejected: the first merge releases a bump with nothing in it, and later pull requests may need a second bump.
- **Closes lines only on the feature PR.** Rejected: #224 tells stacked pull requests to keep theirs, and a line that may do nothing costs nothing.
- **Rebase fixes up the stack.** Rejected on 2026-12-02, and chosen in the 2026-12-03 amendment.

## Considered options for the 2026-12-03 amendment

The first version of this ADR moved fixes up by merging each branch into the one above, so that "commits keep our signatures". An agent proposed that rule, first in building-language-skills (#78) and then in this ADR's grill (#254), and it was approved in review without a check of its reason. The reason does not hold: a local `git rebase` signs every commit it writes when `commit.gpgsign` is `true`, and GitHub tells repositories that require signed commits to rebase locally for that reason (#284).

- **Merge fixes up the stack.** Rejected: GitHub's stacked pull request pages describe only rebasing to update a stack, and point to a rebase to restore its "linear history". `gh stack modify` refuses a stack with merge commits, and GitHub rebases the rest of a stack itself after the bottom pull request merges. Merges also add a commit to every branch above each fix, and their conflicts were resolved by hand on branches that were already reviewed.
- **Rebase, and resolve conflicts in the run.** Rejected: an agent's conflict fix lands unreviewed on a pull request that may already be approved. A conflict stops the run instead.
