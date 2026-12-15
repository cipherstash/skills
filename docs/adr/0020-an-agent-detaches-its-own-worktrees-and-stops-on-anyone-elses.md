# An agent detaches its own worktrees and stops on anyone else's

Status: accepted, 2026-12-05. A stacking-pull-requests run that stopped on worktrees its own session had made. [ADR 0028](0028-a-single-ticket-run-may-adopt-a-worktree.md) allows a single-ticket run to adopt a linked worktree whose owner keeps it. Amended 2026-12-14 by [ADR 0029](0029-the-session-coordinates-ticket-builds-and-fix-loops.md): implement-tickets runs from the session, which records each worktree its agents leave in the run's progress file. Extended by [ADR 0031](0031-adopt-assigned-ticket-worktrees.md).

stacking-pull-requests stopped whenever another worktree had a stack branch checked out.
gh-stack rebases a branch that is checked out in another clean worktree. `git rebase --update-refs` leaves such a branch behind.
The stop protects whoever works in that worktree, but it did not ask who that was.

An agent had made worktrees for its own implementation subagents, and then stopped on them.
It got past the stop by rebasing from GitHub's commits in a new clone.
The stop protected nobody. The agent's own worktrees kept out-of-date branches, and the report did not name them.

So a skill decides whose worktree it is before it acts on one:

- **Yours** is a worktree this session created, for itself or for a subagent it started. Examples are an Agent call with worktree isolation and a workflow step with `isolation: 'worktree'`. The session has the path from its own command or from the subagent's result, including a workflow's `worktreesLeft` entry from an earlier run in the same session. A worktree is yours only once that subagent has returned.
- **Someone else's** is every other worktree: the person's, another session's, and one an earlier session created. A path such as `.claude/worktrees/` never makes a worktree yours, because other sessions use the same paths. Nor does a branch name.
- **Yours is detached, never removed.** `git -C <path> switch --detach` frees the branch. The worktree keeps its commit, its uncommitted changes, and its ignored files, so the detach loses nothing (ADR 0013). The skill records `git status --porcelain` first. It reports the path and the branch, and goes on in the same clone. It never removes, resets, cleans, or stashes the worktree. A failed detach, such as during a cherry-pick there, is a stop.
- **Someone else's is a stop**, as before. The report names the path, the branch, and the status. The run can go on once whoever works there detaches or removes the worktree. A request that says the worktree is the agent's to detach also lets it go on. A new clone or another directory is no way round the stop. The branch in that worktree would no longer match GitHub. Whoever works there would find out only when their next push fails.
- **A workflow hands its worktrees back.** Each implement-tickets agent that checks out a branch records where its worktree started. When its work ends, it puts the worktree back there, so the runtime removes it. A worktree with uncommitted changes is detached instead. The run report names each worktree that may remain, with its path. When a returned worker's path matches that record, stacking-pull-requests can detach it in a later run of the same session. An entry with no path cannot establish ownership. review-fix-loop's fix step already works this way (ADR 0014).

## Considered options

- **Keep one stop for every worktree.** Rejected: agents stopped on worktrees they made themselves. They then worked round the stop and left those worktrees out of date and unreported.
- **Remove your own worktrees.** Rejected: `git worktree remove` deletes ignored files such as `.env`. With `--force` it deletes uncommitted changes too. vanta-remediate's behaviour cases record the same hazard. A detach frees the branch, and the person can remove the worktree later.
- **Treat a worktree under `.claude/worktrees/`, or any clean worktree, as yours.** Rejected: another session or the person can have a worktree there. A clean worktree can still be someone's checkout. Only this session's own record makes a worktree its own.
- **Rebase from GitHub's commits in a new clone.** Rejected for stacking-pull-requests, because gh-stack works on local branches. The out-of-date branch stays in the worktree, and someone may push it. implement-tickets' Stack phase still rebases detached and pushes `HEAD` to the branch. It checks out no branch, so no worktree gets in its way.
- **Let the request name worktrees to detach.** Kept as what lets a stop go on, not as a gate. A request such as "detach the worktree at this path from yesterday's session" authorizes that detach.

## Consequences

stacking-pull-requests has one section, **Worktrees that are yours**. Its worktree checks in steps 2, 3, and 8 point to it, and so does the REST reference.
Its report names each worktree it detached.
implement-tickets' build and stack sync agents return their worktree's path, and say whether they left it.
The run report lists each worktree left.
GLOSSARY defines **Own worktree**.
