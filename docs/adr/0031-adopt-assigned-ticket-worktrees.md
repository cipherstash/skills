# Adopt linked worktrees assigned to tickets

Status: accepted, 2026-12-14. Issue #421. Extends [ADR 0020](0020-an-agent-detaches-its-own-worktrees-and-stops-on-anyone-elses.md) and amends [ADR 0028](0028-a-single-ticket-run-may-adopt-a-worktree.md).

A person or tool can prepare a linked worktree for each ticket. A stack can include several of these branches, so the run needs to know which worktrees it may update and who keeps them.

## Decision

Accept explicit ticket assignments in plain language. This replaces ADR 0028's automatic adoption of the starting worktree. Create a worktree for each unassigned ticket. Keep ADR 0028's ownership and safety rules.

Validate all assignments before building. Record each canonical path, branch and starting commit for resume. An adopted worktree stays attached even when its ticket joins a stack. This replaces ADR 0028's stop for that case. Stop on any other person's unassigned worktree holding a stack branch.

Prepare stack rebases in detached worktrees the run creates. A dirty adopted worktree, unexpected branch or unpublished commit stops the stack before any rebase or push. After verifying the published heads, update each clean adopted branch from its recorded commit. Keep every adopted worktree even after failure and report its state without suggesting removal.

## Considered options

- **Infer an assignment from where the session starts.** That path alone cannot identify the ticket its owner intended.
- **Detach adopted worktrees during stacking.** The owner expects each worktree to stay on its branch.
