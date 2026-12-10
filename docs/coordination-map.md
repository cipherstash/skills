# Coordination map

Some published skills coordinate other agents rather than doing all the work themselves. For each of them, this page shows who coordinates and which agents it starts. It also shows which agents run at the same time, and which work in a git worktree of their own.

A skill can run by two routes:

- **Workflow route.** In Claude Code, a typed command starts a workflow script. The script is JavaScript that starts each workflow agent with `agent()`. A workflow agent cannot start agents of its own: it has no Agent tool. So in a workflow, only the script can run agents side by side.
- **In-session route.** Without the Workflow tool, as in Codex, or when the model picks the skill, the session runs the steps. A session with the Agent tool can start delegates itself.

[ADR 0023](adr/0023-in-a-workflow-the-script-starts-every-agent.md) records that in a workflow, the script starts every agent. Spec [#367](https://github.com/cipherstash/skills/issues/367) brings `review-fix-loop` in line with it.

When a pull request changes which agents a coordinating skill starts, it updates that skill's diagram here, as [CONTRIBUTING.md](../CONTRIBUTING.md#contributing-skills) says.

## Contents

- [How to read the diagrams](#how-to-read-the-diagrams)
- [Gaps between the current and target designs](#gaps-between-the-current-and-target-designs)
- [implement-tickets](#implement-tickets)
- [review-fix-loop](#review-fix-loop)
- [review-audit and review-fix](#review-audit-and-review-fix)
- [review-pr](#review-pr)

## How to read the diagrams

- A box is one agent. Its label names the skill or brief it follows.
- A box with double side bars is a nested workflow: another workflow script that the script runs with `workflow()`. A nested workflow cannot run another one: nesting goes one level only.
- "own worktree" means the agent works in a git worktree of its own, made for it by the workflow runtime or by the session.
- "× group" means one agent for each group, started at the same time, up to the agent cap.
- A box with a dashed red border is not built yet. Its label names the issue that builds it.
- Arrows show order. Boxes with no arrow between them can run at the same time.

## Gaps between the current and target designs

| Gap | Issue |
| --- | --- |
| `review-fix` does not check the evidence behind a delegate's "refuted" verdict. | [#346](https://github.com/cipherstash/skills/issues/346) |
| implement-tickets' review is one agent that runs each review skill whole. It should run `review-pr`'s workflow script ([ADR 0023](adr/0023-in-a-workflow-the-script-starts-every-agent.md)). | [#327](https://github.com/cipherstash/skills/issues/327) |

## implement-tickets

### implement-tickets: workflow route, current

The script `implement-tickets/workflows/implement-tickets.js` coordinates. Tickets run at the same time, each after its blockers have a pull request, with at most `agents` agents active (4 by default). Fix loops run one at a time, because they share the clone's refs. Each fix loop's agents count toward `agents`: the script waits for a free slot, holds as many free slots as it can, up to 4, for the loop's whole run, and passes the loop that number as its own `agents` cap.

```mermaid
flowchart TD
  P["Plan agent"] --> FP["Feature PR agent, own worktree<br/>(only with a feature branch)"]
  FP --> T
  subgraph T["Each ticket, at the same time as the others"]
    B["Build agent, own worktree<br/>(test-driven development)"] --> PR["PR agent<br/>(opens or updates the draft PR)"]
    PR --> RV["Review agent<br/>runs code-review and the language review skills whole,<br/>one after another, with no delegates"]
    RV --> PO["Post agent<br/>(review-post)"]
    PO --> W["Wait agent, up to waitRounds times<br/>(CI on the head)"]
    W --> FL[["workflow(): review-fix-loop<br/>one loop at a time, given agents j,<br/>keeps j slots (j = free slots, up to 4)"]]
  end
  T --> SY["Stack sync agent, own worktree<br/>(stacking-pull-requests, only with more than one PR)"]
  SY --> RR["Report agent<br/>(run-report)"]
```

### implement-tickets: workflow route, target

The script still coordinates. The review runs as `review-pr`'s workflow. That workflow starts its own reviewers and verifiers. Each nested workflow is given a share of the `agents` cap and the script keeps that many slots for it, as it already does for `review-fix-loop`.

```mermaid
flowchart TD
  P["Plan agent"] --> FP["Feature PR agent, own worktree<br/>(only with a feature branch)"]
  FP --> T
  subgraph T["Each ticket, at the same time as the others"]
    B["Build agent, own worktree<br/>(test-driven development)"] --> PR["PR agent"]
    PR --> RV[["workflow(): review-pr<br/>#327"]]
    RV --> W["Wait agent, up to waitRounds times"]
    W --> FL[["workflow(): review-fix-loop<br/>given agents j, keeps j slots"]]
  end
  T --> SY["Stack sync agent, own worktree"]
  SY --> RR["Report agent (run-report)"]
  classDef gap stroke:#d33,stroke-width:2px,stroke-dasharray:5 3
  class RV gap
```

`review-pr`'s workflow posts the review itself, so the separate post agent goes. Its diagram is under [review-pr](#review-pr).

### implement-tickets: in-session route

The session coordinates, as `implement-tickets/references/in-session.md` says. With subagents that run in the background, it starts each build in its own worktree, up to `agents` at once. With subagents that run one at a time, it runs the tickets in line order. Without subagents, it runs every step itself.

```mermaid
flowchart TD
  S["Session"] --> P["Plan"]
  P --> FP["Feature PR, own worktree"]
  FP --> B["Build agent per ready ticket, own worktree<br/>background, up to agents at once"]
  B --> RV["Review agent<br/>(did not build the ticket)"]
  RV --> PO["Post with review-post"]
  PO --> W["Wait for CI"]
  W --> FL["review-fix-loop, in-session route<br/>run by the session, one PR at a time,<br/>after every build has returned"]
  FL --> SY["Stack sync<br/>(stacking-pull-requests)"]
  SY --> RR["Run report"]
```

## review-fix-loop

### review-fix-loop: workflow route, current

The script `review-fix-loop/workflows/review-fix-loop.js` coordinates, as its own workflow or nested under implement-tickets. Each agent holds one of the run's `agents` slots (4 by default) while it runs. The audit starts its own agents, following review-audit's steps and verify brief: the verify agents run at the same time, and a different agent checks the evidence behind each addressed and refuted verdict. The fix step's agents follow parts of `review-fix`, and the script starts them: a verify agent and a fix agent per group, side by side, and a different agent that checks each refuted verdict. The groups pass their work on through scratch branches. A group whose fix breaks a check goes back to its fix agent once.

```mermaid
flowchart TD
  RD["PR agent<br/>(reads the PR)"] --> TR["Trust agent<br/>(automated reviewers at the base)"]
  TR --> RP["Permissions agent<br/>(the reviewer account, when needed)"]
  RP --> A
  subgraph Round["Each round"]
    subgraph Audit["Audit"]
      AG["Gather agent<br/>(review-audit's fetch and collate steps, and its groups)"] --> AV["Verify agent × group, own worktree<br/>(review-audit's verify brief, at the head detached)"]
      AV --> AR["Evidence check agent, own worktree<br/>(re-reads each addressed and refuted verdict's head lines)"]
      AR --> A["Tally agent<br/>(the audit result and the report review-resolve reads)"]
    end
    A --> PV["Provenance agent<br/>(comment authors and failing checks, when needed)"]
    PV --> PM["Permissions agent<br/>(new comment authors, when needed)"]
    PM --> CM["Comments agent<br/>(text of trusted comments, when needed)"]
    CM --> RS["Resolve agent<br/>(review-resolve, after a round that pushed)"]
    RS --> FS
    subgraph Fix["Fix step"]
      FS["Setup agent, own worktree<br/>(review-fix's ledger, groups and baseline)"] --> FV["Verify agent × group, own worktree<br/>(delegate brief, verify batch;<br/>red tests on the group's scratch branch)"]
      FV --> FR["Refutation check agent<br/>(review-fix step 4, when a verdict is refuted)"]
      FR --> FF["Fix agent × group, own worktree<br/>(delegate brief, fix batch)"]
      FF --> FM["Merge checks agent, own worktree<br/>(merges the groups, runs the checks)"]
      FM -->|a group broke a check, once| FA["Fix agent again × broken group"] --> FM
      FM --> FC["Push agent, own worktree<br/>(commits each group, pushes,<br/>deletes the scratch branches)"]
    end
    FC --> WT["Wait agent, repeated<br/>(CI and the automated review)"]
  end
  WT -->|next round| AG
  Round -->|stop| RR["Report agent (run-report)"]
  RR --> CC["Closing comment agent"]
```

### review-fix-loop: workflow route, target

The script starts every agent. The audit and fix steps each fan out, one agent per group, and a different agent checks each "refuted" verdict. Every agent counts against the loop's `agents` cap.

```mermaid
flowchart TD
  RD["PR agent"] --> TR["Trust agent"] --> RP["Permissions agent, when needed"]
  RP --> AG
  subgraph Round["Each round"]
    subgraph Audit["Audit"]
      AG["Gather agent<br/>(review-audit's fetch and collate steps)"] --> AV["Verify agent × group, own worktree<br/>(review-audit's verify brief)"]
      AV --> AR["Evidence check agent, own worktree<br/>(addressed and refuted verdicts)"]
      AR --> AT["Tally agent<br/>(the audit result the loop uses)"]
    end
    AT --> PV["Provenance, permissions and comments agents, when needed"]
    PV --> RS["Resolve agent (review-resolve)"]
    RS --> FS
    subgraph Fix["Fix (#370)"]
      FS["Setup agent<br/>(review-fix's ledger, groups and baseline)"] --> FV["Verify agent × group, own worktree<br/>(review-fix's delegate brief, verify batch)"]
      FV --> FR["Refuted-evidence check agent<br/>(#346's rule)"]
      FR --> FF["Fix agent × group, own worktree<br/>(delegate brief, fix batch)"]
      FF --> FC["Combine agent, own worktree<br/>(merges the groups, runs the checks, commits and pushes)"]
    end
    FC --> WT["Wait agent, repeated"]
  end
  WT -->|next round| AG
  Round -->|stop| RR["Report agent"] --> CC["Closing comment agent"]
  classDef gap stroke:#d33,stroke-width:2px,stroke-dasharray:5 3
```

Nested under implement-tickets, `review-fix-loop` is already one level down, so it cannot run another workflow. That is why its script, not a nested `review-audit` or `review-fix` workflow, starts these agents.

### review-fix-loop: in-session route

The session runs each step itself, as the skill's "Running the rounds in this session" section says. The skills it runs start their own delegates, as shown under [review-audit and review-fix](#review-audit-and-review-fix).

```mermaid
flowchart TD
  subgraph Round["Each round, run by the session"]
    A["review-audit<br/>(starts its own verify delegates)"] --> H["Session reads each trusted comment from GitHub<br/>and writes the handoff"]
    H --> FX["review-fix, in a worktree the session makes<br/>(starts its own verify and fix delegates)"]
    FX --> PU["Session commits and pushes"]
    PU --> WT["Session waits for CI and the review"]
    WT --> A2["review-audit on the new head"]
    A2 --> RS["review-resolve"]
  end
  RS -->|next round| H
  Round -->|stop| RR["Run report, then closing comment"]
```

## review-audit and review-fix

These skills have only the in-session route. The session starts one delegate per group with the Agent tool, at most three in one parallel batch. Then it checks their work. A workflow agent has no Agent tool, so the skill would work its groups in turn by itself. `review-fix-loop`'s audit no longer runs `review-audit` whole, so it never takes that fallback; [#370](https://github.com/cipherstash/skills/issues/370) does the same for its fix step.

### review-audit

`review-audit` verifies in a temporary worktree at the head. Its delegates share that worktree and only read.

```mermaid
flowchart LR
  S["Session: fetch, tree at head, collate<br/>(steps 1 to 3)"] --> D1["Delegate, group 1<br/>(verify brief)"]
  S --> D2["Delegate, group 2"]
  S --> D3["Delegate, group 3"]
  D1 & D2 & D3 --> C["Session re-reads the evidence for each<br/>addressed and refuted verdict, then reports"]
```

### review-fix

`review-fix`'s delegates share one working tree, so it starts two batches: a verify batch that writes verdicts and red tests, then a fix batch.

```mermaid
flowchart LR
  S["Session: ledger, groups, baseline<br/>(steps 1 to 3)"] --> V1["Verify delegate × group, at most 3<br/>(delegate brief)"]
  V1 --> RC["Session checks each refuted verdict's evidence<br/>#346"]
  RC --> F1["Fix delegate × group, at most 3<br/>(delegate brief)"]
  F1 --> T["Session runs the checks on the tree, then reports"]
  classDef gap stroke:#d33,stroke-width:2px,stroke-dasharray:5 3
  class RC gap
```

## review-pr

`review-pr` is planned in [ADR 0019](adr/0019-review-pr-is-the-shared-pull-request-review-skill.md) and not built yet. [ADR 0023](adr/0023-in-a-workflow-the-script-starts-every-agent.md) amends that ADR so `review-pr` comes with a workflow script. Issue [#327](https://github.com/cipherstash/skills/issues/327) builds the script and runs it from implement-tickets. The diagram below is the planned workflow route. In a session, the session starts the same agents with the Agent tool.

```mermaid
flowchart TD
  SC["Scope agent<br/>(may add a reviewer, never drop one)"] --> R["Reviewer agent × review area, own worktree<br/>(correctness, standards and spec, each language, security)"]
  R --> V["Verifier agent × reviewer, own worktree<br/>(tries to refute that reviewer's findings)"]
  V --> X["Cross-check agent<br/>(review-cross-check)"]
  X --> PO["Post agent<br/>(review-post)"]
  classDef gap stroke:#d33,stroke-width:2px,stroke-dasharray:5 3
  class SC,R,V,X,PO gap
```
