# review-pr is the shared pull request review skill

Status: accepted, 2026-12-04. Grill of #117, PR #34, PR #48 and PR #118.

Three earlier attempts tried to give a pull request a full review. PR #34 added a `review-code` entry point with its own language reviewers. PR #48 added `review-assessment`, which picks reviewers from changed file paths. PR #118 added a `review-pr` workflow script. None merged. The language reviewers in PR #34 are now replaced by the `<lang>-review` skills, and PR #118 predates ADRs 0013, 0014, 0017 and 0018. implement-tickets meanwhile runs its own single review agent.

So we decided that one workflow, `review-pr`, reviews a pull request, and every skill in this repository that reviews a pull request uses it.

## What it is

People and automated callers invoke the same regular skill on Claude Code and Codex. In Claude Code a person can use `/company-skills:review-pr <PR>`. In Codex, invoke `$review-pr` with the PR number or URL.

The agent running the skill coordinates the review directly from the instructions in `SKILL.md`. It pins the head commit, dispatches the reviewers, collects and verifies their findings, and calls `review-post` once by default. When fewer agent slots are available than assignments, it runs the assignments in batches. If the host cannot delegate, it stops before reviewing or posting and tells the caller that agent delegation is required.

The Review phase of `implement-tickets` invokes the skill for each pull request it opens. The Claude review routine in `cipherstash/workflows` invokes the same skill. Issue #35 tracks the routine integration.

## Who reviews

- One reviewer per dimension, each in its own agent:
  - correctness: use your built-in review at medium level. On Claude Code, use `/code-review medium`. On Codex, dispatch `$review-agent` at medium reasoning effort;
  - standards and spec: `mattpocock-skills:code-review`, against the pull request's linked issue;
  - each language the change touches: that language's `<lang>-review` skill;
  - security: when the change is security sensitive, dispatch `/security-review` on Claude Code. On Codex, dispatch a separate `$review-agent` at medium reasoning effort with explicit security-review instructions.
- The coordinator picks reviewers from the changed file paths with a fixed mapping, so the same change always gets the same reviewers. A scope agent may add a reviewer, with a reason, but never drop one (#36).
- A reviewer whose skill is not installed is a limit of the review, never a silent gap.
- Every reviewer runs none of the change's code and quotes CI's results (ADR 0017).
- Each reviewer and each verifier works in its own worktree, on the pinned head commit, detached. The person's checkout is never switched (as in ADR 0014).
- Findings use the severities and meanings of the [Finding contract](../../plugins/company-skills/skills/golang-review/SKILL.md#finding-contract), which CONTRIBUTING already has every `<lang>-review` copy. A `<lang>-review` keeps its own verdict in its own report. The workflow posts a comment review only, as `review-post` always does (ADR 0013), so no reviewer's verdict approves or blocks the pull request.

## How findings are checked

- A separate agent, which did not raise the findings, tries to refute each reviewer's findings at the pinned head.
- `review-cross-check` then merges duplicates across dimensions and matches each finding against the feedback already on the pull request. The coordinator compares the head that cross-check verified with the pinned head.
- A finding that ends as needs-decision is not posted. It goes in the run report as a question for a person, as in PR #118.
- The coordinator checks that every raw finding ends in exactly one outcome. A finding a step dropped is a deviation, listed in the attestation and the run report.
- The run does not audit the feedback already on the pull request. The fix loop does that every round (ADR 0014).

## What it leaves

- It posts one review with `review-post` by default, with an attestation even when there are no findings (ADR 0013). It always names the pinned head as the reviewed commit. A `draft` setting writes only the run report.
- When the pull request's head moved during the run, it posts `review-post`'s summary-only attestation for the pinned commit, and the findings go in the run report. If the head moves again between `review-post`'s own check and its post, `review-post` stops, as its `references/posting.md` says, and the run report says so.
- When the counts do not reconcile, it posts the verified findings, and the attestation lists each dropped finding as a deviation.
- Before it posts, it looks for its own review of the pinned commit on the pull request. When one is there, from an earlier try or a resume, it posts nothing more (ADR 0018).
- It returns the reviewed commit, the review's URL and the login it posted as. implement-tickets uses the login to note when the fix loop does not trust that account, as it does today.
- It ends with a run report. It never pushes, edits code, resolves threads, approves or merges.

## Settings

`<PR number or URL>`, `draft`, `only <reviewer,...>` and `agents <n>` (ADR 0018, default 4). A missing pull request is a stop that names it (ADR 0013). `only` applies after the mapping and the scope agent have picked, and the run report lists every reviewer it left out, as PR #118 did.

## Considered options

- **Name it `code-review`.** Rejected: it clashes with Claude Code's built-in `code-review` (review of PR #34).
- **A name that does not mention a pull request**, such as `review-change`, to fit CONTRIBUTING's rule that skills are named for what they are about. Rejected by the repository's owner: `review-pr` says what it reviews, #117 and PR #118 used it, and it verifies, cross-checks and posts findings like the other `review-` skills. CONTRIBUTING's naming rule names it as the exception.
- **Add a review step to `review-fix-loop`.** Rejected: ADR 0014 already rejected a second review design inside the fix loop.
- **Pick reviewers by an agent's judgement alone** (PR #118). Rejected: two runs on one change can pick differently, and a missed reviewer goes unseen (#36).
- **A separate `review-assessment` skill and a curated heuristics file** (PR #48, #39 to #45). Deferred: the skill specifies the initial path mapping. The heuristics file, the Codex rows and the tally stay open as later work.
- **Test-gap and infrastructure reviewers from PR #34.** Deferred: they are not on main, and each needs its own ticket under the authoring rules.
- **Audit existing feedback in the same run** (PR #118). Rejected: the fix loop audits it each round.
- **Post only when the request says `post`** (PR #118). Rejected: ADR 0013 rejected "draft unless the request says publish".
- **Skip posting when the head moved or the counts do not reconcile** (PR #118). Rejected: the outcome would then depend on the run, which ADR 0013 rules out.

## Consequences

implement-tickets loses its own review agent and post-review agent, and the reviewers it dispatches through `review-pr` count against its `agents` setting. Each review costs more agents than implement-tickets' single reviewer: a scope agent, one reviewer and one verifier per dimension, a cross-check, a post and a report. A finding is verified twice, once by its dimension's verifier and again in `review-cross-check`. `review-cross-check` and `review-post` stay unchanged.

A spec issue for `review-pr`, filed after this ADR merges, closes #117 and #66. PRs #34, #48 and #118 close unmerged with a comment linking that spec.
