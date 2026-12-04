# review-pr is the one review workflow

Status: proposed, 2026-12-04. Grill of #117, PR #34, PR #48 and PR #118.

Three earlier attempts tried to give a pull request a full review. PR #34 added a `review-code` entry point with its own language reviewers. PR #48 added `review-assessment`, which picks reviewers from changed file paths. PR #118 added a `review-pr` workflow script. None merged. The language reviewers in PR #34 are now replaced by the `<lang>-review` skills, and PR #118 predates ADRs 0013, 0014, 0017 and 0018. implement-tickets meanwhile runs its own single review agent.

So we decided that one workflow, `review-pr`, reviews a pull request, and every caller uses it.

## What it is

- A workflow skill that a person starts with `/company-skills:review-pr <PR>`. It ships inside its skill, like `review-fix-loop`, and follows CONTRIBUTING's rules for workflow skills. In Codex it says that workflows need Claude Code, and stops.
- implement-tickets' Review phase runs it as a nested workflow on each pull request, in place of its own review and post-review agents. The Claude review routine is not changed: it runs from the shared `cipherstash/workflows` repository.
- It starts its script the way the fix for #293 decides for `review-fix-loop` and `implement-tickets`, including when nested.

## Who reviews

- One reviewer per dimension, each in its own agent:
  - correctness: Claude Code's built-in `code-review`, at `high`;
  - standards and spec: `mattpocock-skills:code-review`, against the pull request's linked issue;
  - each language the change touches: that language's `<lang>-review` skill;
  - security: Claude Code's built-in `security-review`, when the change is security sensitive.
- The script picks reviewers from the changed file paths with a fixed mapping, so the same change always gets the same reviewers. A scope agent may add a reviewer, with a reason, but never drop one (#36).
- A reviewer whose skill is not installed is a limit of the review, never a silent gap.
- Every reviewer runs none of the change's code and quotes CI's results (ADR 0017).
- Each reviewer and each verifier works in its own worktree (`isolation: 'worktree'`), on the pinned head commit, detached. The person's checkout is never switched (as in ADR 0014).

## How findings are checked

- A separate agent, which did not raise the findings, tries to refute each reviewer's findings at the pinned head.
- `review-cross-check` then merges duplicates across dimensions and matches each finding against the feedback already on the pull request.
- The script checks that every raw finding ends in exactly one outcome. A finding a step dropped is listed as a limit.
- The run does not audit the feedback already on the pull request. The fix loop does that every round (ADR 0014).

## What it leaves

- It posts one review with `review-post` by default, with an attestation even when there are no findings (ADR 0013). A `draft` setting writes only the run report.
- When the pull request's head moved during the run, it posts `review-post`'s summary-only attestation for the reviewed commit, and the findings go in the run report.
- When the counts do not reconcile, it posts the verified findings and lists the findings with no outcome as a limit.
- It ends with a run report. It never pushes, edits code, resolves threads, approves or merges.

## Settings

`<PR number or URL>`, `draft`, `only <reviewer,...>` and `agents <n>` (ADR 0018, default 4). A missing pull request is a stop that names it (ADR 0013).

## Considered options

- **Keep `review-code` (PR #34) as a skill that the session runs.** Rejected: the session may review by itself instead of delegating, and PR #48 found that rule can only be an instruction. A workflow script enforces it in code.
- **Name it `code-review`.** Rejected: it clashes with Claude Code's built-in `code-review` (review of PR #34).
- **Add a review step to `review-fix-loop`.** Rejected: ADR 0014 already rejected a second review design inside the fix loop.
- **Pick reviewers by an agent's judgement alone** (PR #118). Rejected: two runs on one change can pick differently, and a missed reviewer goes unseen (#36).
- **A separate `review-assessment` skill and a curated heuristics file** (PR #48, #39 to #45). Deferred: the mapping lives in the script and its tests first. The heuristics file, the Codex rows and the tally stay open as later work.
- **Test-gap and infrastructure reviewers from PR #34.** Deferred: they are not on main, and each needs its own ticket under the authoring rules.
- **Audit existing feedback in the same run** (PR #118). Rejected: the fix loop audits it each round.
- **Post only when the request says `post`** (PR #118). Rejected: ADR 0013 rejected "draft unless the request says publish".
- **Skip posting when the head moved or the counts do not reconcile** (PR #118). Rejected: the outcome would then depend on the run, which ADR 0013 rules out.

## Consequences

implement-tickets loses its own review agent and post-review agent, and its nested `review-pr` runs count against its `agents` setting. Each review costs more agents than implement-tickets' single reviewer: one reviewer and one verifier per dimension, a cross-check, a post and a report. A finding is verified twice, once by its dimension's verifier and again in `review-cross-check`. `review-cross-check` stays unchanged.

The `review-pr` work waits on the fix for #293. PRs #34, #48 and #118 close unmerged, and #117 and #66 close with the spec.
