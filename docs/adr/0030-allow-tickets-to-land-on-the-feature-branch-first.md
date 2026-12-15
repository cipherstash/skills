# Allow tickets to land on the feature branch first

Status: accepted, 2026-12-14. Issue #260. Amends [ADR 0016](0016-a-feature-branch-is-optional.md) for existing stacks. Amended 2026-12-15 by [#452](https://github.com/cipherstash/skills/issues/452).

The two-stage merge applies only when resuming an existing stack on a feature branch. Keep its trunk, PRs and bases, including the separate feature PR. New runs never create one.

Some stacks already target a feature branch so a person can review the combined changes before they land on the default branch. Moving the feature PR into that stack would remove the separate review step.

## Decision

On resume, verify and preserve the existing stack's trunk, pull requests and bases. Stop if the request conflicts with that layout.

When the trunk is a feature branch, the feature PR stays outside the ticket stack. The person merges the top ticket into the feature branch, then the feature PR into the default branch. With one ticket, verify that its PR still targets the feature branch before giving that instruction. When the trunk is the default branch, the person merges the stack from the top in one step.

## Considered options

- **Always move the tickets to the default branch.** This loses the separate review of their combined changes.
- **Always put the feature PR outside the stack.** This changes existing bases and adds a second merge to stacks that already land together.
