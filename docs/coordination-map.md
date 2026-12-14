# Coordination map

Some published skills coordinate other agents rather than doing all the work themselves. For each of them, this page shows who coordinates and which agents it starts. It also shows which agents run at the same time, and which work in a git worktree of their own.

A skill can run by two routes:

- **Workflow route.** In Claude Code, a typed command starts a workflow script. The script is JavaScript that starts each workflow agent with `agent()`. A workflow agent cannot start agents of its own: it has no Agent tool. So in a workflow, only the script can run agents side by side.
- **In-session route.** Without the Workflow tool, as in Codex, or when the model picks the skill, the session runs the steps. A session with the Agent tool can start delegates itself.

[ADR 0025](adr/0025-in-a-workflow-the-script-starts-every-agent.md) records that in a workflow, the script starts every agent. Spec [#367](https://github.com/cipherstash/skills/issues/367) brought `review-fix-loop` in line with it.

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
- Arrows show order. Boxes with no arrow between them can run at the same time.

## Gaps between the current and target designs

| Gap | Issue |
| --- | --- |
| The implement-tickets workflow's review is one agent that runs each review skill whole. The in-session route runs `review-pr`. Retiring the workflow closes the gap. | [#397](https://github.com/cipherstash/skills/issues/397) |

## implement-tickets

### implement-tickets: workflow route

The script `implement-tickets/workflows/implement-tickets.js` coordinates. Tickets run at the same time, each after its blockers have a pull request, with at most `agents` agents active (4 by default). Fix loops run one at a time, because they share the clone's refs. Each fix loop's agents count toward `agents`: the script waits for a free slot, holds as many free slots as it can, up to 4, for the loop's whole run, and passes the loop that number as its own `agents` cap.

```mermaid
flowchart TD
  P["Plan agent"] --> FP["Feature PR agent, own worktree<br/>(only with a feature branch)"]
  FP --> T
  subgraph T["Each ticket, at the same time as the others"]
    B["Build agent, own worktree<br/>(test-driven development)"] --> PR["PR agent<br/>(opens or updates the draft PR)"]
    PR --> RV["Review agent, own detached worktree<br/>runs code-review and the language review skills whole,<br/>one after another, with no delegates"]
    RV --> PO["Post agent<br/>(review-post)"]
    PO --> W["Status agent reads CI on the head"]
    W --> FL[["workflow(): review-fix-loop<br/>one loop at a time, given agents j,<br/>keeps j slots (j = free slots, up to 4)"]]
  end
  T --> SY["Stack sync agent, own worktree<br/>(stacking-pull-requests, only with more than one PR)"]
  SY --> RR["Report agent<br/>(run-report)"]
```

The workflow keeps its own review agent and post agent, because a workflow agent cannot start the reviewers that `review-pr` needs. Issue [#397](https://github.com/cipherstash/skills/issues/397) retires this route. Only the in-session route runs `review-pr`.

### implement-tickets: in-session route

The session coordinates, as `implement-tickets/references/in-session.md` says. With subagents that run in the background, it starts each build in its own worktree, up to `agents` at once. With subagents that run one at a time, it runs the tickets in line order. Without subagents, it runs every step itself except the review: `review-pr` needs independent agents, so it stops and the ticket is reported as not reviewed. With one ticket to build, the session may write the code itself, and the build can run in an [adopted worktree](../GLOSSARY.md#pull-requests) instead of a new one ([ADR 0028](adr/0028-a-single-ticket-run-may-adopt-a-worktree.md)). `review-pr`'s agents still review it. The agents [review-pr](#review-pr) starts share the `agents` cap with the builds.

```mermaid
flowchart TD
  S["Session"] --> L["Open the run log<br/>(run-report)"]
  L --> P["Plan, then choose the worktree"]
  P --> FP["Feature PR, own worktree<br/>(only with a feature branch)"]
  FP -->|more than one ticket| B["Build agent per ready ticket, own worktree<br/>background, up to agents at once"]
  FP -->|one ticket| B1["Session or one build agent,<br/>adopted worktree or a new one"]
  B --> RV["Session runs review-pr, one PR at a time<br/>(starts its own reviewers and verifiers in the slots<br/>of agents that are free, and posts one review)"]
  B1 --> RV
  RV --> W["Read CI once"]
  W --> FL["review-fix-loop, in-session route<br/>run by the session, one PR at a time,<br/>after every build and review has returned"]
  FL --> UP["Session fast-forwards the adopted worktree,<br/>when there is one"]
  UP --> SY["Stack sync<br/>(stacking-pull-requests)"]
  SY --> RR["Run report"]
```

## review-fix-loop

### review-fix-loop: workflow route

The script `review-fix-loop/workflows/review-fix-loop.js` coordinates, as its own workflow or nested under implement-tickets. It starts every agent, and each agent holds one of the run's `agents` slots (4 by default) while it runs. Its prompts name the reference files of `review-audit` and `review-fix` by path, from the `skillsDir` it is given, and no agent runs either skill whole.

In the audit, the verify agents run at the same time, and a different agent checks the evidence behind each addressed and refuted verdict. A verdict whose evidence cites no head file:line goes back to a verify agent once first. In the fix step, a verify agent and a fix agent per group run side by side, and a different agent checks each refuted verdict. One whose evidence does not hold up goes to a person and to no later fixer. One the check gives no result for can go to a later round's fixer. A deferred entry, or a refutation that cites no file:line, goes back to its group's verify agent once first. These retries run one at a time so each group sees files claimed by earlier groups. An entry still deferred then, and an entry a fix agent defers, go to one more group whose agents own every file. Its verify agent runs after the others, and its fix agent works on top of the other groups' merged fixes once their checks pass, followed by one more merge checks agent. The groups pass their work on through scratch branches. A verify agent that commits no red test leaves its group's scratch branch for the fix agent to make. A group whose fix breaks a check goes back to its fix agent once. A group whose repair fails, fixes nothing, or still breaks a check is left out of the push, and its findings need a person, as is a group that breaks a check once another group was repaired. A fix agent names any change the repository requires alongside its fix, such as a changeset, and the combine agent makes it before checking and pushing. When all groups finish without deferring or breaking a check, that agent merges, checks, commits and pushes in one worktree. Once the push goes through, the push agent deletes the scratch branches of the groups it pushed and keeps the others.

After the audit, a resolve agent runs `review-resolve` on the threads it found addressed, when any may be resolved. A reply agent then runs `review-resolve`, asked to reply to the refuted threads, on the threads the audit refuted whose every comment is trusted, and starts only when there is one.

```mermaid
flowchart TD
  RD["PR agent<br/>(reads the PR)"] --> TR["Trust agent<br/>(automated reviewers at the base)"]
  TR --> RP["Permissions agent<br/>(the reviewer account, when needed)"]
  RP --> AG
  subgraph Round["Each round"]
    subgraph Audit["Audit"]
      AG["Gather agent<br/>(review-audit's collate.md: ledger and groups)"] --> AV["Verify agent × group, own worktree<br/>(review-audit's verify brief, at the head detached)"]
      AV -->|no verdict or no head file:line, once| AV2["Verify agent again × group, own worktree"]
      AV --> AR["Evidence check agent, own worktree<br/>(check-verdicts.md, each addressed and refuted verdict)"]
      AV2 --> AR
      AR --> A["Tally agent<br/>(sections.md: the audit result and the file review-resolve reads)"]
    end
    A --> PV["Provenance agent<br/>(comment authors and failing checks, when needed)"]
    PV --> PM["Permissions agent<br/>(new comment authors, when needed)"]
    PM --> CM["Comments agent<br/>(text of trusted comments, when needed)"]
    CM --> RS["Resolve agent<br/>(review-resolve on the addressed threads)"]
    RS --> RY["Reply agent<br/>(review-resolve, asked to reply to the refuted<br/>threads, when a trusted one is left to answer)"]
    RY --> FS
    subgraph Fix["Fix step"]
      FS["Setup agent, own worktree<br/>(review-fix's ledger.md and checks.md:<br/>ledger, groups and baseline)"] --> FV["Verify agent × group, own worktree<br/>(delegate brief, verify batch;<br/>red tests on the group's scratch branch)"]
      FV -->|deferred or refuted with no file:line, once| FV2["Verify agent again × group, own worktree"]
      FV --> FR["Refutation check agent<br/>(refuted-check.md, when a verdict is refuted)"]
      FV2 -->|still deferred| FU["Verify agent, own worktree<br/>(delegate brief, verify batch;<br/>owns every file)"]
      FV2 --> FR
      FU --> FR
      FR --> FF["Fix agent × group, own worktree<br/>(delegate brief, fix batch)"]
      FF --> FC["Combine agent, own worktree<br/>(commits the groups, checks the merged tree,<br/>pushes and cleans up when checks pass)"]
      FC -->|a group broke a check, once| FA
      FF -->|an entry still or newly deferred| FM["Merge checks agent, own worktree<br/>(merges the groups, runs the checks,<br/>confirms each red test passes)"]
      FM -->|a group broke a check, once| FA["Fix agent again × broken group"] --> FM
      FM -->|an entry still or newly deferred| FX["Fix agent, own worktree<br/>(delegate brief, fix batch; owns every file,<br/>on top of the other groups' fixes)"]
      FX --> FM2["Merge checks agent, own worktree<br/>(the other groups and this one)"]
      FM2 --> FC
      FM -->|push kept groups after repair| FC
    end
    FC --> WT["Status agent reads CI<br/>and any due review once"]
  end
  WT -->|next round| AG
  Round -->|stop| RR["Report agent (run-report)"]
  RR --> CC["Closing comment agent"]
```
Nested under implement-tickets, `review-fix-loop` is already one level down, so it cannot run another workflow. That is why its script, not a nested `review-audit` or `review-fix` workflow, starts these agents.

### review-fix-loop: in-session route

The session coordinates the steps and gives the fix assignment to a separate agent, as the skill's "Running the rounds in this session" section says. The skills it runs start their own delegates, as shown under [review-audit and review-fix](#review-audit-and-review-fix). The run never has more than `agents` agents active (4 by default), counting those delegates, the session when it leads the audit or does other step work, the separate fix agent leading `review-fix`, the fresh audit agent that checks provisional refutations, and the integration agent, as the skill's `references/refutations.md` says.

```mermaid
flowchart TD
  subgraph Round["Each round, run by the session"]
    A["review-audit on the current head, with author permissions<br/>(starts its own verify delegates)"] --> RS["review-resolve, on every audit, the first included"]
    RS --> RP["review-resolve replies once on trusted<br/>refuted threads, which stay open"]
    RP --> H["Session reads each trusted comment from GitHub<br/>and writes the assignment"]
    H --> FX["Separate fix agent: review-fix once, with the round's assignment,<br/>in a worktree detached at the audited head<br/>(starts its own verify and fix delegates)"]
    FX --> PC["With agents 1 only: one fresh audit agent checks<br/>the fixer's provisional refutations, after it returns"]
    PC --> PU["Integration agent: authoring-pull-requests<br/>checks, signed commits, push, read back"]
    PU --> WT["CI and any due review share a 15-minute deadline"]
  end
  WT -->|next round, on the new head| A
  PU -->|no push, checked refutation still pending| A
  Round -->|stop| RR["Run report, then the summary comment"]
```

## review-audit and review-fix

These skills have only the in-session route. The session starts one delegate per group with the Agent tool, at most three in one parallel batch, and fewer when a caller such as `review-fix-loop` names an agent limit. Then it checks their work. A workflow agent has no Agent tool, so the skill would work its groups in turn by itself. The workflow route of `review-fix-loop` runs neither skill whole, so it never takes that fallback.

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
  V1 --> RC["Session checks each refuted verdict's evidence<br/>(refuted-check.md)"]
  RC --> F1["Fix delegate × group, at most 3<br/>(delegate brief)"]
  F1 --> T["Session runs the checks on the tree, then reports"]
```

## review-pr

`review-pr` follows [ADR 0019](adr/0019-review-pr-is-the-shared-pull-request-review-skill.md) and has only the in-session route. The session starts every agent below with the Agent tool, or as a subagent in Codex, then runs `review-cross-check` and `review-post` itself. A session that cannot start agents stops before it reviews or posts.

At most `agents` of them are active at once (4 by default), and the verify delegates that `review-cross-check` starts count too. A caller such as implement-tickets passes the number of its own slots that it keeps for the review. A built-in review skill or command, such as `/code-review`, can start agents of its own beyond that number, and the report says so.

```mermaid
flowchart TD
  S["Session pins the base and head,<br/>and picks reviewers from the changed paths"] --> SC["Scope agent, own worktree<br/>(may add a reviewer, never drop one)"]
  SC --> R["Reviewer agent × review area, own worktree<br/>(correctness, standards and spec, each language, security)"]
  R --> V["Verifier agent × reviewer with findings, own worktree<br/>(tries to refute that reviewer's findings)"]
  R -->|a checklist area covered in part or not at all, once| G["Gap reviewer agent, own worktree<br/>(those areas only)"]
  G --> V
  V --> X["Session runs review-cross-check<br/>(starts at most 3 verify delegates, within agents)"]
  X --> PO["Session runs review-post<br/>(one review, even with no findings)"]
  PO --> RR["Run report, with the status<br/>and the coverage of each area"]
```
