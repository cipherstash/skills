# Close tickets after verification

Status: accepted, 2026-12-14. Issue #448. Amends [ADR 0015](0015-implement-tickets-builds-a-stack-on-a-feature-branch.md) and [ADR 0016](0016-a-feature-branch-is-optional.md).

A draft PR can describe work before the run has exercised the issue's acceptance criteria. Rebasing can also change the code after its first verification.

## Decision

Open each draft with `Refs #N` for its ticket. After verifying the final published stack, have authoring-pull-requests update the bottom PR into the default branch. Use `Closes #N` for each ticket whose evidence covers and meets every acceptance criterion. Keep `Refs #N` for partial tickets and name the unmet or untested criteria in the report. On a partial stack, reference the parent spec too. Close the spec only when the stack is complete and its evidence meets every spec criterion.

For a single PR, apply the same rule there. When tickets land on a feature branch first ([ADR 0030](0030-allow-tickets-to-land-on-the-feature-branch-first.md)), keep references on the ticket PRs and put closing lines only on the separate feature PR.

## Considered options

- **Add closing lines when drafts open.** A merge could close issues for work the run never verified.
- **Wait for the entire stack to pass before closing any ticket.** Verified tickets would stay open because another ticket was incomplete.
