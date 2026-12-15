# In a workflow, the script starts every agent

Status: superseded by [ADR 0029](0029-the-session-coordinates-ticket-builds-and-fix-loops.md) on 2026-12-14. Accepted 2026-12-10. Amends [ADR 0019](0019-review-pr-is-the-shared-pull-request-review-skill.md). Issue #366, for spec #367. Amended 2026-12-13, for #327: `review-pr`'s workflow script (decision 2) is not built, because #397 retires the implement-tickets workflow that would have called it. implement-tickets' session runs `review-pr` from `SKILL.md` instead ([ADR 0019](0019-review-pr-is-the-shared-pull-request-review-skill.md#amendment-of-2026-12-13)).

ADR 0019 makes `review-pr` a regular skill. The agent that runs it coordinates from `SKILL.md`: it starts a reviewer per review area and a verifier per reviewer, then cross-checks and posts. Where it cannot delegate, it stops. ADR 0019 also has implement-tickets' Review phase invoke the skill, from "a context that can delegate".

implement-tickets is a workflow script. A workflow script is JavaScript that the Workflow tool runs in Claude Code. It starts workflow agents with `agent()`, runs them side by side with `parallel()` and `pipeline()`, and runs another workflow script as a nested workflow with `workflow()`, one level deep. implement-tickets already runs `review-fix-loop` that way.

A probe workflow started two workflow agents, one with `agentType: 'general-purpose'` and one with the default type. Neither had an `Agent` or `Task` tool, and in both, ToolSearch for `select:Agent,Task` returned "No matching deferred tools found". So no agent in implement-tickets' workflow can coordinate `review-pr` from `SKILL.md`: it would stop every time, before reviewing anything.

## Decision

1. **A workflow agent cannot start agents of its own.** In a workflow, the workflow script starts every agent. A skill that needs independent agents in a workflow gets them from a script.
2. **`review-pr` ships a workflow script beside its `SKILL.md`**, as `review-fix-loop` does, at `review-pr/workflows/<name>.js` (CONTRIBUTING's rule for publishing a workflow script). The script starts the scope agent, one reviewer per review area, one verifier per reviewer, the cross-check and the post. It uses the same reviewer mapping, briefs, settings and outcomes as `SKILL.md`.
3. **Each caller uses the route it can run.** A session with the Agent tool coordinates from `SKILL.md`, as ADR 0019 says. A workflow caller, such as implement-tickets, runs the script as a nested workflow with `workflow()`. ADR 0019's rule stands: where nothing can delegate, the review stops before reviewing or posting.
4. **`SKILL.md` and the script share one copy of the briefs and the mapping.** The reviewer mapping and each agent's brief live in the skill's reference files. `SKILL.md` points to them, and the script's agent prompts name them. Neither restates the other.
5. **A parent script that keeps its own `agents` limit reserves slots for a nested workflow.** A nested workflow shares only the runtime's concurrency cap with its parent, not any limit the parent script keeps for itself (ADR 0018). So the parent passes the nested workflow an `agents` number and holds that many of its own slots for the nested workflow's whole run. That is how implement-tickets shares its `agents` budget with the review, as ADR 0019 requires.

## Considered options

- **The implement-tickets script runs `review-pr`'s reviewers itself.** Rejected: implement-tickets would hold a second copy of the mapping, the briefs and the outcome checks, which would drift from `SKILL.md`, and the review routine and other callers could not use it.
- **An agent type that can delegate.** Rejected: the probe found none. Neither the `general-purpose` type nor the default type has an `Agent` or `Task` tool in a workflow, and a design that depends on an agent type no probe has found cannot be built or tested.
- **Let a workflow agent run `review-pr` whole, working through the review areas alone.** Rejected: one agent would raise the findings and also verify them, which ADR 0019 rules out, and nothing would run in parallel.

## Consequences

#327 builds `review-pr`'s workflow script and calls it from implement-tickets. Spec #367 applies the same rule to `review-fix-loop`, whose audit and fix steps each run as one workflow agent today. A skill whose `SKILL.md` delegates and which a workflow also runs needs a workflow script, and its reference files hold what both share. implement-tickets' queue changes from holding one slot for a nested workflow to holding as many as that nested workflow may run.
