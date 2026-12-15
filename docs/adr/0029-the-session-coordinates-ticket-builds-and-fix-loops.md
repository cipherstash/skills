# The session coordinates ticket builds and fix loops

Status: accepted, 2026-12-14. Issue #397. Supersedes [ADR 0025](0025-in-a-workflow-the-script-starts-every-agent.md) and the parts of [ADR 0018](0018-workflow-scripts-take-their-limits-from-the-request.md) about scripts, queues and resumes. Amends ADRs [0014](0014-the-fix-loop-acts-only-on-trusted-feedback.md), [0015](0015-implement-tickets-builds-a-stack-on-a-feature-branch.md), [0019](0019-review-pr-is-the-shared-pull-request-review-skill.md), [0020](0020-an-agent-detaches-its-own-worktrees-and-stops-on-anyone-elses.md) and [0024](0024-the-fix-loop-composes-the-published-review-skills.md).

`implement-tickets` and `review-fix-loop` each had two routes. A typed command in Claude Code started a JavaScript workflow script. Every other request, and Codex, ran the same steps from the session. The two routes gave different outcomes, and each fix had to be made twice. An agent that a workflow script starts cannot start agents of its own, so the scripts also held second copies of what `review-audit`, `review-fix` and `review-pr` do (ADR 0025). The installed scripts had to be copied into the project before the Workflow tool would read them.

## Decision

1. **The session coordinates both skills.** The typed command, a request that selects the skill, and the Codex invocation follow the same `SKILL.md` and reference files. Both workflow scripts and the staging helper are gone. A person who types the command or asks for the outcome has asked for the run, so no route needs a further opt-in (ADR 0013).
2. **Briefs are text and the line is a script.** Each step's instructions are in `implement-tickets/references/agent-briefs.md`. What has one right answer moved to `implement-tickets/scripts/ticket_line.py`, with tests: the line's order, the refusal of a cycle or an unverified stack, each ticket's base, the stack's entries, the merge instruction, and the heads a rebase changed. It reads the progress file, and never writes it or calls GitHub.
3. **One `agents` number covers the whole ticket run.** Builds, the review's agents, the fix loop's agents and the last audits all count. The run passes each review and fix loop a number within it, and passes the fix loop the round cap. When an agent that a step must have cannot run, the report names the phase and the pull request, and the run is partial.
4. **A head the stack changes is verified again.** The fix loop finishes before the Stack step rebases the line, so a rebased head had no known CI and no audit. After Stack, the run compares each changed pull request's patch before and after, runs `review-audit` read-only on the new head, and reads CI there. All those waits share one 15-minute deadline, and only with a wait the host cancels. The step makes no fix, because a fix would change the heads again.
5. **The ticket run's progress file stays in the shared git directory**, at `<git common dir>/implement-tickets/`. A run must resume from any worktree of the clone, and `.scratch/` belongs to one worktree. CONTRIBUTING.md already keeps state that is shared across worktrees apart from `.scratch/`. #350 proposed to move it out. This decision replaces that part of #350, whose other two items, the script's findings file and the staged scripts, no longer exist.

## Considered options

- **Keep the scripts for the typed command.** Rejected: two routes to one outcome drift apart, as the list of differences in `review-fix-loop` showed.
- **Keep the scripts and have them run the published skills.** Rejected: the agents a script starts cannot start the reviewers, verifiers and fixers those skills need.
- **Leave the line's rules as text for the session to work out.** Rejected: they were tested code. A wrong base or a wrong merge instruction costs a rebuilt stack, or closes issues with none of their work merged.
- **Run a fix loop again after the Stack step.** Rejected: its push would leave the pull requests above out of date, and need another rebase.
- **Move the progress file to `.scratch/`.** Rejected: a resume from another worktree would not find it.

## Consequences

A run uses the session's context for coordination, so it can be compacted partway. The progress file and the run logs carry the state across. The limits of the workflow runtime, such as its cap of 1,000 agents, no longer apply, and neither does its replay of saved results. Nothing outside the session keeps running when a person interrupts it.

`plugins/code-improver` is vendored and keeps its own workflow scripts.
