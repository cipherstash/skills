# A single-ticket run may adopt a worktree it did not create

Status: accepted, 2026-12-13. Adds to [ADR 0020](0020-an-agent-detaches-its-own-worktrees-and-stops-on-anyone-elses.md). Issue #420. Amended 2026-12-14 by [ADR 0031](0031-adopt-assigned-ticket-worktrees.md) for ticket assignments and stack updates.

`implement-tickets` gives every build a new worktree. Tools such as Orca make one worktree per ticket and start an agent inside it, before the skill loads. A run started that way could not follow the skill as written. It left the prepared worktree unused, or built there and reported a departure.

[ADR 0020](0020-an-agent-detaches-its-own-worktrees-and-stops-on-anyone-elses.md) has two kinds of worktree: your own, and someone else's, which a run stops on. It has no rule for someone else's worktree that a run was given to work in.

## Decision

These rules cover the in-session path of `implement-tickets`, for a run that builds one ticket.

1. **The run may adopt a worktree that already exists.** It uses the one the request assigns. With none assigned, it uses the one it starts in when that is a linked worktree, is clean, is on a branch other than the default one, and has no commits of its own, unless the branch is the head of the ticket's open pull request. Otherwise it creates a worktree, as before. It never adopts the main checkout.
2. **The run builds on the branch already checked out there.** The branch must start from the ticket's base: its HEAD is the base's tip or an ancestor of it. If not, the run stops before it writes and reports both commits. An assigned worktree also stops the run when origin has a branch of the same name with commits the base lacks and the ticket has no open pull request from it. When that pull request is open, its head takes the place of the base.
3. **Adopting gives permission to build, not ownership.** The run may commit to the branch, push it and fast-forward it. It never removes, resets, cleans, stashes or detaches the worktree, and it never advises anyone to remove it. To every other skill, the worktree is still someone else's under ADR 0020.
4. **The run leaves the worktree current.** The fix loop pushes from worktrees of its own, so the adopted one falls behind. After the loop, or on a resume that keeps a completed fix, the run fast-forwards it when it is clean and no ignored file would be replaced. Otherwise the run leaves it alone and reports that it is behind.
5. **The session may write the code.** The review must be independent, not the build. With a separate reviewer, a session that builds its one ticket has followed the skill. Without one, the run records a departure.
6. **The run's files can live in the adopted worktree.** Review findings and fix loop records always go under its `.scratch/`. The shared git directory of a linked worktree is inside the main checkout. A request or a host rule can keep the run's own files out of the main checkout while Git can still write there. The progress file then goes under `.scratch/implement-tickets/` in the adopted worktree. A repeated request looks there in every worktree of the clone, so it finds the file from any of them, and later runs keep writing it. When Git itself cannot write the shared git directory, the run stops before it writes: a linked worktree keeps its index, refs and objects there, so no commit could succeed.

## Considered options

- **Always create a new worktree.** Rejected: the prepared worktree goes unused. The tool that made it shows a branch with no work on it, while the work is on another branch.
- **Treat an adopted worktree as the session's own.** Rejected: an own worktree may be detached, and the report says how to remove it. A tool that manages the worktree still expects it to be there, on its branch.
- **Adopt any worktree the session starts in.** Rejected: one with uncommitted changes or commits of its own holds someone's work, which the run would mix into the ticket's pull request.
- **Build elsewhere when an assigned worktree fails a check.** Rejected: the request named the place. A run that quietly builds somewhere else leaves the person looking at an empty branch.
- **Reset a branch that starts from the wrong base.** Rejected: a reset can discard commits. The run cannot tell a mistake from work it was not told about.

## Consequences

An assigned worktree with commits that the base does not have is a stop, unless its branch is the head of the ticket's open pull request or the run's own progress file records it. The run cannot tell whose commits they are.

A resumed run continues from the commits in a worktree that its progress file records, and names them in the report. Uncommitted changes are different. Before the build is recorded, the run continues from them only when the same session or its build agent made them, or the request says to. Otherwise it stops, changes nothing and names the files. The worktree's owner may have made them, and nothing in Git says who did: an uncommitted edit does not move HEAD. A new session therefore also stops on changes that an interrupted session left, until the person says to continue from them.

A run with one ticket can still add its pull request to an existing stack. The run then adopts a worktree only when the request assigns it, and the stack step stops on it, as ADR 0020 says. #421 covers worktrees prepared for a stack.

The workflow script is unchanged. The runtime gives its agents worktrees of their own.
