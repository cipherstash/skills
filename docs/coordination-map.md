# Coordination map

Some published skills coordinate other agents rather than doing all the work themselves. For each of them, this page shows who coordinates and which agents it starts. It also shows which agents run at the same time, and which work in a git worktree of their own.

The session that runs a skill coordinates it, in Claude Code and in Codex. A typed command and a request that selects the skill follow the same instructions. No published coordinating skill runs a workflow script: [ADR 0029](adr/0029-the-session-coordinates-ticket-builds-and-fix-loops.md) records why.

When a pull request changes which agents a coordinating skill starts, it updates that skill's diagram here, as [CONTRIBUTING.md](../CONTRIBUTING.md#contributing-skills) says.

## Contents

- [How to read the diagrams](#how-to-read-the-diagrams)
- [implement-tickets](#implement-tickets)
- [review-fix-loop](#review-fix-loop)
- [review-audit and review-fix](#review-audit-and-review-fix)
- [review-pr](#review-pr)

## How to read the diagrams

- A box is one agent. Its label names the skill or brief it follows.
- "own worktree" means the agent works in a git worktree of its own, made for it by the host or by the session.
- "× group" means one agent for each group, started at the same time, up to the agent cap.
- Arrows show order. Boxes with no arrow between them can run at the same time.

## implement-tickets

The session coordinates, as `implement-tickets/references/in-session.md` says, and gives each agent its step's brief from `references/agent-briefs.md`. At most `agents` agents are active at once (4 by default), over every phase, counting those that [review-pr](#review-pr) and [review-fix-loop](#review-fix-loop) start. The session can run the Plan, Pull request and Stack steps itself.

One exploration agent may read the code first and write notes for the builds. With subagents that run in the background, the session starts each build in its adopted worktree or a new one, up to `agents` at once. With subagents that run one at a time, it runs the tickets in line order. Without subagents, it runs every step itself except the review: `review-pr` needs independent agents, so it stops and the ticket is reported as not reviewed.

```mermaid
flowchart TD
  S["Session"] --> P["Plan"]
  P --> L["Verify existing stacks and feature PRs without changing them<br/>New stacks start on the default branch"]
  L -.-> EX["Exploration agent<br/>(optional, notes for the builds)"] -.-> B
  L --> B["Build agent per ready ticket, adopted or new worktree<br/>background, up to agents at once"]
  B --> PR["Pull request step per built ticket<br/>(opens or updates the draft PR)"]
  PR -->|tickets this one unblocks| B
  PR --> RV["Session runs review-pr, one PR at a time<br/>(starts its own reviewers and verifiers in the slots<br/>of agents that are free, and posts one review)"]
  RV --> W["Read CI once"]
  W --> FL["Session runs review-fix-loop, one PR at a time,<br/>after every build and review has returned<br/>(a fresh fix agent per round)"]
  FL --> SY["Stack step, own worktree<br/>(authoring-pull-requests, only with more than one PR)"]
  SY --> VH["For each head the rebase changed, one at a time:<br/>session runs review-audit, read-only, and reads preliminary CI"]
  VH --> CL["Prepare final issue lines and delegate only a changed description<br/>to authoring-pull-requests, then read it back"]
  CL --> FC["Read final-head CI and verify any edit-triggered runs<br/>with one shared wait"]
  FC --> RR["Run report"]
```

## review-fix-loop

The session coordinates the steps and gives the fix assignment to a separate agent, as the skill's "Running the rounds in this session" section says. The skills it runs start their own delegates, as shown under [review-audit and review-fix](#review-audit-and-review-fix). One budget covers every PR, including nested delegates, fixers, refutation checks and integration agents. The session publishes each round with one command, and starts an integration agent only when the branch moved or the push was refused. The coordinating session holds no slot. Each PR has its own round count and summary comment.

```mermaid
flowchart TD
  S["Requested PRs"] --> D["Run independent PRs in parallel and each stack bottom up"]
  D --> PI
  subgraph Round["Each round, run by the session"]
    PI["Session fetches feedback, checks out the head<br/>and reads the merge base and base tip"] --> A
    A["review-audit on the current head, with author permissions<br/>and the prepared inputs (verifies three or fewer entries itself,<br/>otherwise starts its own verify delegates)"] --> RS["review-resolve, on every audit, the first included"]
    RS --> RP["review-resolve replies once on trusted<br/>refuted threads, which stay open"]
    RP --> H["Session reads each trusted comment from GitHub<br/>and writes the assignment"]
    H --> FX["Separate fix agent: review-fix once, with the round's assignment,<br/>in a worktree detached at the audited head<br/>(starts its own verify and fix delegates)"]
    FX --> PC["If the fixer returns provisional refutations,<br/>one fresh audit agent checks them"]
    PC --> PU["Session runs publish_round.py<br/>signed commit, checks, push, read back"]
    PU -->|branch-moved or push-refused| IA["Integration agent: authoring-pull-requests<br/>checks each fix against the new tip, then pushes"]
    IA --> WT
    IA --> PA
    PU --> WT["CI and a review due from the push share a 15-minute deadline.<br/>A review due from another event gets up to 30 minutes from it.<br/>The first post-push deadline caps a still-applicable starting-head review"]
    PU --> PA["Audit the pushed head while CI runs"]
    PA --> RC["Reconcile audit, feedback, workflow trust and checks"]
    WT --> RC
    RC --> RS
  end
  PU -->|no push, checked refutation still pending| PI
  Round -->|stop| RR["Run report and per-PR summary comments"]
```

## review-audit and review-fix

The session starts one delegate per group with the Agent tool, at most three in one parallel batch, and fewer when a caller such as `review-fix-loop` names an agent limit. Then it checks their work.

### review-audit

`review-audit` verifies in a temporary worktree at the head. Its delegates share that worktree and only read. A caller such as `review-fix-loop` can hand it the feedback, the worktree, the merge base and the base tip, and then steps 1 and 2 only check them. With three or fewer entries, the session does the initial verification itself. A dispute can still require an independent verifier within the agent budget.

```mermaid
flowchart LR
  S["Session: fetch or check prepared inputs,<br/>tree at head, collate (steps 1 to 3)"] --> D1["Delegate, group 1<br/>(verify brief)"]
  S -->|three or fewer entries| L["Session verifies them itself<br/>(verify brief)"]
  L --> C
  S --> D2["Delegate, group 2"]
  S --> D3["Delegate, group 3"]
  D1 & D2 & D3 --> C["Session re-reads the evidence for each<br/>addressed and refuted verdict"]
  C -->|no disagreement| R["Session reports checked verdicts"]
  C -->|disputed technical verdict| A["Record both assessments and head evidence"]
  A -->|independent verifier available within budget| V["Verifier checks evidence at pinned head"]
  A -->|independent verifier unavailable| P["Retain supported verdict and report disagreement"]
  V -->|settled| R
  V -->|inconclusive| P
  P --> R
```

### review-fix

`review-fix`'s delegates share one working tree, so it starts two batches: a verify batch that writes verdicts and red tests, then a fix batch.

```mermaid
flowchart LR
  S["Session: ledger, groups, baseline<br/>(steps 1 to 3)"] --> V1["Verify delegate × group, at most 3<br/>(delegate brief)"]
  S -->|one assigned group| L["Lead verifies, writes red tests and fixes locally"]
  L --> T
  L --> P["Caller independently checks provisional refutations"]
  V1 --> RC["Session checks each refuted verdict's evidence<br/>(refuted-check.md)"]
  RC --> F1["Resume verifier or start replacement<br/>(delegate brief)"]
  F1 --> T["Fixer runs targeted and required local checks<br/>Session verifies CI on the pushed commit"]
```

## review-pr

`review-pr` follows [ADR 0019](adr/0019-review-pr-is-the-shared-pull-request-review-skill.md). The session starts every agent below with the Agent tool, or as a subagent in Codex, then runs `review-cross-check` and `review-post` itself. A session that cannot start agents stops before it reviews or posts.

At most `agents` of them are active at once (4 by default), and the verify delegates that `review-cross-check` starts count too. A caller such as implement-tickets passes the number of its own slots that it keeps for the review. Correctness and security each use one shared-skill reviewer and start no agents.

```mermaid
flowchart TD
  S["Session pins the base and head,<br/>and picks reviewers from the changed paths"] --> SC["Scope agent, own worktree<br/>(keeps fixed routes and adds each remaining language)"]
  SC --> R["Reviewer agent × review area, own worktree<br/>(correctness, standards and spec, specialist or generic per language, security)"]
  R --> V["Verifier agent × reviewer with findings, own worktree<br/>(tries to refute that reviewer's findings)"]
  R -->|a checklist area covered in part or not at all, once| G["Gap reviewer agent, own worktree<br/>(those areas only)"]
  G --> V
  V --> X["Session runs review-cross-check<br/>(starts at most 3 verify delegates, within agents)"]
  X --> PO["Session runs review-post<br/>(one review, even with no findings)"]
  PO --> RR["Run report, with the status<br/>and the coverage of each area"]
```
