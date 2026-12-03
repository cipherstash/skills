# A spec's stack takes one of three shapes

Status: accepted, 2026-12-02. Amends [ADR 0015](0015-implement-tickets-builds-a-stack-on-a-feature-branch.md).

ADR 0015 gave every spec with more than one ticket one shape. The feature PR into `main` is the bottom of a GitHub stack, and the ticket PRs sit above it. In that shape, Merge on any ticket PR also merges every pull request below it, including the feature PR. GitHub cannot merge a pull request in the middle of a stack on its own. So the person cannot land the reviewed tickets on the feature branch first, check them there, and release them to `main` later.

On the review-fix loop work (spec #194), the person asked for exactly that. We restacked the pull requests by hand. Stack 259 holds the ticket PRs #215 to #220, with `feat/review-fix-loop` as its trunk. The feature PR #233 sits outside the stack and merges afterwards. Nothing documented that shape, so the next run would build ADR 0015's shape again.

So a feature branch is valid but not required, and a spec's stack takes one of three shapes (see **Stack shape** in GLOSSARY):

- **Main stack.** No feature branch. The ticket stack's trunk is `main`. When the stack merges from the top, only the bottom ticket PR targets `main`. So that pull request has the version bump, and the `Closes` lines for the spec and every ticket. The run commits the bump as the bottom ticket branch's first commit, as it does on a feature branch. Build agents still never change the plugin manifests. One Merge on the top pull request lands everything in `main`. The stack merges only from the top. If the bottom ticket PR merges alone, or a merge stops partway, the next ticket PR targets `main` with no bump. The version bump check then fails it. That pull request then needs a bump of its own.
- **Feature stack.** ADR 0015's shape. The feature PR into `main` is the bottom of the stack, and the ticket PRs sit above it. One Merge on the top pull request lands everything in `main`.
- **Two-step stack.** The ticket stack's trunk is the feature branch. The feature PR into `main` sits outside the stack. The person first presses Merge on the top ticket PR. That lands every ticket on the feature branch. The person then merges the feature PR into `main` as an ordinary pull request.

How a run chooses:

- **implement-tickets takes a `shape` input**: `shape main`, `shape feature`, or `shape two-step`. With none, it builds a feature stack, as ADR 0015 does today. A spec with one ticket still gets one pull request into `main` and no stack, whatever the shape.
- **A rerun keeps the shape it finds.** With `base <branch>`, the run reads the shape from GitHub. A feature PR in a stack means a feature stack. A stack whose trunk is the feature branch means a two-step stack. A main stack has no feature branch, so a rerun of one names the bottom ticket branch as `base <branch>`. GitHub refuses to change the base of a pull request in a stack. So a `shape` input that differs from what GitHub shows is a stop, and the report names both shapes.
- **stacking-pull-requests describes all three shapes**, and gives each one's merge order.

What ADR 0015 decided still holds, in both shapes with a feature branch:

- **Only the feature PR bumps the version.** Ticket PRs never change the plugin manifests. In a two-step stack the ticket PRs target the feature branch. `scripts/check_version_bump.py` checks only pull requests into `main`, so they pass without a bump.
- **The feature PR has every `Closes` line.** In a two-step stack the trunk is not the default branch, so no `Closes` line inside the stack links, as stacking-pull-requests already says. Each ticket PR still keeps its own `Closes #N` and says that the feature PR closes it.
- **The feature PR opens first**, with the bump as the feature branch's first commit. Fixes move up the stack by merging, never by rebasing.

In a two-step stack, the feature PR never merges before the ticket stack. Merged alone, it would release a version with no ticket in it. ADR 0015 rejects that.

## Considered options

- **Keep one shape, the feature stack.** Rejected: the person cannot land tickets on the feature branch before `main`. Every two-step run would need a restack by hand.
- **Make the two-step stack the only shape.** Rejected: the person merges twice for every spec, even when one Merge into `main` is what they want.
- **Put the feature PR on top of the ticket stack.** Rejected: a pull request in a stack targets the branch below it. On top, the feature PR would target the top ticket branch, not `main`.
- **Choose the shape from the spec, such as its size.** Rejected: the choice is about how the person wants to merge. The spec does not say that.
- **Ask the person which shape to build.** Rejected: ADR 0013 says a skill never waits for a person. The default is ADR 0015's shape, and the input changes it.

## Consequences

In GLOSSARY, **Feature branch**, **Feature PR**, and **Trunk** no longer say that the feature PR is always at the bottom. **Stack shape** names the three shapes.

Tickets #251 and #252 build ADR 0015's shape into implement-tickets. They now also build the `shape` input and the main stack. For a two-step stack, the run report gives the Ready order and the merge order: Merge on the top ticket PR, then the feature PR. This decision does not change the version bump check or the CI workflows.

GitHub applies the trunk's rules and checks to every pull request in a stack, as stacking-pull-requests says. So the ticket PRs of a two-step stack get the feature branch's rules. CI still runs the `validate` workflow on every pull request. No run has yet shown whether a feature branch with no rules lets a ticket PR merge with failing checks.
