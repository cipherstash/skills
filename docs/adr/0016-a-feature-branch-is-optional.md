# A feature branch is optional

Status: accepted, 2026-12-03. Amends [ADR 0015](0015-implement-tickets-builds-a-stack-on-a-feature-branch.md).

ADR 0015 made every spec with more than one ticket use a feature branch, with its feature PR at the bottom of the stack. Issue #260 asked for more ways to stack a spec's work.

We decided to keep it simple. A GitHub stack is the core. The feature branch is a convention, not a requirement. So a spec's stack is one of two:

```text
main ← PR 1 ← PR 2
main ← feature PR ← PR 1 ← PR 2
```

- **No feature branch.** The bottom ticket PR targets `main`. The bottom ticket PR has the version bump and the `Closes` lines for the spec and every ticket. Here it replaces two of ADR 0015's rules: only the feature PR bumps the version, and the feature PR opens first.
- **With a feature branch.** ADR 0015's stack, unchanged. The feature PR has the version bump and the `Closes` lines.

Either way, the person presses Merge on the top pull request, and the stack merges only from the top. The bottom pull request has the bump and every `Closes` line, so merging it alone would release a version, or close issues, without the rest.

implement-tickets keeps a feature branch by default. A `feature-branch off` argument builds the stack on `main`. Use it when the person does not want a separate pull request for the spec, such as for a small spec. Neither is built yet: #251 and #252 build ADR 0015's stack, and now also the argument.

ADR 0015 rejected supporting two shapes because the workflow, its tests, and its run report would have to handle both. The difference here is small: only whether a feature PR sits at the bottom, and which pull request has the bump and the `Closes` lines.

## Considered options

- **Require a feature branch for every spec.** Rejected: it adds a pull request that some work does not need.
- **Land the tickets on the feature branch first, with the feature PR outside the stack.** Rejected: it needs two merges, and no `Closes` line links while the stack's trunk is not the default branch.
