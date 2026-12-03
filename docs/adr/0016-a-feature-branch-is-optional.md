# A feature branch is optional

Status: accepted, 2026-12-03. Amends [ADR 0015](0015-implement-tickets-builds-a-stack-on-a-feature-branch.md).

A GitHub stack is the core. A spec's ticket PRs form one stack, and the person presses Merge on the top pull request to land everything in `main`. The feature branch is our convention for some work, not a requirement. So a spec's stack is one of two:

```text
main ← PR 1 ← PR 2
main ← feature PR ← PR 1 ← PR 2
```

- **No feature branch.** The bottom ticket PR targets `main`. It has the version bump and the `Closes` lines for the spec and every ticket, because it is the pull request that targets `main`.
- **With a feature branch.** ADR 0015's shape. The feature PR is the bottom of the stack. It has the version bump and the `Closes` lines.

implement-tickets builds a feature branch by default, as ADR 0015 says. `feature-branch off` builds the stack on `main` instead.

## Considered options

- **Require a feature branch for every spec.** Rejected: it adds a pull request that some work does not need.
- **Land the tickets on the feature branch first, with the feature PR outside the stack.** Rejected: it needs two merges and a second kind of stack, where one stack is enough.
