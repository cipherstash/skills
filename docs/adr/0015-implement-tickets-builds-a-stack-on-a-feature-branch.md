# implement-tickets builds a stack on a feature branch

Status: accepted, 2026-12-02

The implement-tickets workflow built a chain: each ticket's pull request based on its first blocker's branch, with no GitHub stack. Every run with more than one ticket since 27 November was then rebuilt by hand into one shape: a feature PR into `main` at the bottom of a GitHub stack, and each ticket PR on the one below. The rebuilds cost retargeted pull requests, merges whose conflicts were resolved by hand, and reverted version bumps, and GitHub refuses to change the base of a pull request once it is in a stack. So we decided that, for every spec with more than one ticket, the workflow builds that shape itself: a feature branch, its feature PR into `main` at the bottom, and the ticket PRs stacked in one line above it (see **Feature branch**, **Feature PR** and **Trunk** in GLOSSARY). The person still marks pull requests ready and presses Merge.

How the workflow builds it:

- **One ticket, no stack.** A spec with one ticket gets one pull request into `main`, which carries the version bump.
- **Only the feature PR bumps the version.** Ticket PRs never change the plugin manifests. Every pull request in the stack lands in `main`, so one bump per spec is enough, and bumps on ticket PRs conflicted on every sync.
- **One line.** A stack is a single line, so tickets that branch in the blocked-by graph are put in order: blockers first, then ticket number. Tickets still build in parallel from their real blocker. The Stack phase then merges each branch into the one above it, in that order, and records any conflict.
- **REST creates the stack.** One `POST repos/{owner}/{repo}/stacks` call, at the end of the Stack phase, once every base is final. GitHub refuses to change the base of a pull request in a stack, and `gh stack` needs GraphQL, which cloud sessions cannot use. stacking-pull-requests describes this REST path beside `gh stack`, and the workflow points to it.
- **Fixes move up by merging.** A fixed branch is merged into the one above it. Nothing is rebased or force-pushed, so commits keep our signatures.
- **The person marks pull requests Ready**, from the bottom up, and the run report gives that order. The workflow still never marks a pull request Ready and never merges.
- **Reruns join the stack.** `base <branch>` names an existing feature branch. The run reuses its feature PR and adds new ticket PRs to the top of its stack.
- **"Chain" goes.** Nothing builds a chain after this, so the word leaves GLOSSARY, CONTRIBUTING and the skills, and #140 is closed unmerged.
- **Order of work.** This lands after #220 and #225, which change the same workflow script, and after #247, which corrects stacking-pull-requests' facts about GitHub stacks.

## Considered options

- **Keep the chain** (#140, which names it a chain and forbids `gh stack`). Rejected: the output was not the shape anyone merged, so every run ended in a hand rebuild.
- **A stack only when the person asks for one.** Rejected: the workflow, its tests and its run report would have to support both shapes.
- **A bump on every ticket PR.** Rejected: the bumps conflict whenever fixes are merged up the stack.
- **Build each ticket on the one below it, one at a time.** Rejected: runs take longer, and parallel builds already work.
- **Create the stack with the first ticket PR and add to it.** Rejected: a base that must change later cannot change once the pull request is in a stack.
- **Rebase fixes up the stack.** Rejected: it rewrites pushed branches and needs gh-stack or a force-push.
