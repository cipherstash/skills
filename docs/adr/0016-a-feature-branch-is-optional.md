# A feature branch is optional

Status: accepted, 2026-12-03. Amends [ADR 0015](0015-implement-tickets-builds-a-stack-on-a-feature-branch.md). Amended 2026-12-09 by [ADR 0022](0022-releases-are-made-by-release-please.md): release-please makes releases, so neither the feature PR nor the bottom ticket PR carries a version bump. [ADR 0030](0030-allow-tickets-to-land-on-the-feature-branch-first.md) adds the two-stage merge. Amended 2026-12-14 by [ADR 0032](0032-close-tickets-after-verification.md) for issue references and closing lines. Amended 2026-12-15 by [#452](https://github.com/cipherstash/skills/issues/452).

Callers no longer select the layout. The run looks up the existing stack on GitHub even if local progress is missing. When no stack exists it uses the default branch.

ADR 0015 made every spec with more than one ticket use a feature branch, with its feature PR at the bottom of the stack. Issue #260 asked for more ways to stack a spec's work.

We decided to keep it simple. A GitHub stack is the core. The feature branch is a convention, not a requirement. So a spec's stack is one of two:

```text
main ← PR 1 ← PR 2
main ← feature PR ← PR 1 ← PR 2
```

- **No feature branch.** The bottom ticket PR targets `main` and carries the issue lines under [ADR 0032](0032-close-tickets-after-verification.md). Here it replaces ADR 0015’s rule that the feature PR opens first.
- **With a feature branch.** ADR 0015's stack, unchanged. The feature PR applies the same rule to each issue line.

Either way, the person presses Merge on the top pull request, and the stack merges only from the top. The bottom pull request carries all verified closing lines, so merging it alone would close issues without the rest.

implement-tickets keeps a feature branch by default. A `feature-branch off` argument builds the stack on `main`. Use it when the person does not want a separate pull request for the spec, such as for a small spec. Neither is built yet: #251 and #252 build ADR 0015's stack, and now also the argument.

ADR 0015 rejected supporting two shapes because the workflow, its tests, and its run report would have to handle both. The difference here is small: only whether a feature PR sits at the bottom, and which pull request has the `Closes` lines.

## Considered options

- **Require a feature branch for every spec.** Rejected: it adds a pull request that some work does not need.
- **Land the tickets on the feature branch first, with the feature PR outside the stack.** Rejected: it needs two merges, and no `Closes` line links while the stack's trunk is not the default branch.
