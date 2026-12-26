# review-pr is the shared pull request review skill

Status: accepted, 2026-12-08. Grill of #117, PR #34, PR #48 and PR #118. Amended 2026-12-10 by [ADR 0025](0025-in-a-workflow-the-script-starts-every-agent.md): in a workflow the script starts every agent, so `review-pr` also ships a workflow script, which a workflow caller runs with `workflow()`. Amended 2026-12-12: `review-post` takes the skills used, the review's own sources and the deviations apart from the findings. Amended 2026-12-13, for #327: implement-tickets runs this skill from its session and passes it a share of `agents`, as the [amendment of 2026-12-13](#amendment-of-2026-12-13) says. The workflow script is not built. Amended 2026-12-14 by [ADR 0029](0029-the-session-coordinates-ticket-builds-and-fix-loops.md): the implement-tickets workflow is retired, so every ticket run reviews with this skill. Partly superseded 2026-12-18 by [ADR 0033](0033-post-review-questions.md): a needs-decision finding is posted as a question for a person. Amended 2026-12-19, for #541: a run that stops before any reviewer completed has a third status, `not reviewed`, as the [amendment of 2026-12-19](#amendment-of-2026-12-19) says. Partly superseded 2026-12-21 by [ADR 0034](0034-share-correctness-and-security-reviewers.md), which assigns the correctness and security reviewers on both hosts. Amended 2026-12-22 for #558: review-pr uses generic-review for languages without a published specialist. Amended 2026-12-24 for #535: the language reviewers cover missing tests, so there is no separate test-gap reviewer. Amended 2026-12-24 for #599: the spec reviewer checks linked issues and issues on the pull request's `Refs #N` lines together, with cross-repository checks limited to confirmed public repositories, and every posted review names the issues checked or says that none was. Amended 2026-12-25: an earlier review is reused only for the same head, base and request, as the [amendment of 2026-12-25](#amendment-of-2026-12-25) says.

Three earlier attempts tried to give a pull request a full review. PR #34 added a `review-code` entry point with its own language reviewers. PR #48 added `review-assessment`, which picks reviewers from changed file paths. PR #118 added a `review-pr` workflow script. None merged. The language reviewers in PR #34 are now replaced by the `<lang>-review` skills, and PR #118 predates ADRs 0013, 0014, 0017 and 0018. implement-tickets meanwhile runs its own single review agent.

`review-pr` is the shared skill for pull request reviews.

## What it is

People and automated callers invoke the same regular skill on Claude Code and Codex. In Claude Code a person can use `/company-skills:review-pr <PR>`. In Codex, invoke `$review-pr` with the PR number or URL.

The agent running the skill coordinates the review directly from the instructions in `SKILL.md`. It pins the pull request’s base and head commits and gives every reviewer the same `<base>...<head>` comparison, dispatches the reviewers, collects and verifies their findings, and calls `review-post` once by default. When fewer agent slots are available than assignments, it runs the assignments in batches. If the host cannot delegate, it stops before reviewing or posting and tells the caller that agent delegation is required. A workflow agent cannot delegate, so a workflow caller runs the skill's workflow script instead ([ADR 0025](0025-in-a-workflow-the-script-starts-every-agent.md)).

The Review phase of `implement-tickets` invokes the skill for each pull request it opens. The integration must run the coordinator in a context that can delegate, and replace the current review agent if it cannot spawn reviewers. In implement-tickets' workflow, that coordinator is `review-pr`'s workflow script, run with `workflow()` ([ADR 0025](0025-in-a-workflow-the-script-starts-every-agent.md)). The Claude review routine in `cipherstash/workflows` invokes the same skill. Issue #35 tracks the routine integration.

## Who reviews

- One reviewer per dimension, each in its own agent:
  - correctness uses the host’s built-in review at medium level. Claude Code uses `/code-review medium`. Codex uses its built-in `$review-agent` skill at medium reasoning effort;
  - standards and spec: `mattpocock-skills:code-review`, against the pull request's linked issue;
  - each language the change touches: the published specialist for Go, Rust, TypeScript and JavaScript, and `generic-review` for Python and other languages without a published specialist;
  - security review uses `/security-review` on Claude Code and a separate built-in `$review-agent` at medium reasoning effort with explicit security-review instructions on Codex.
- The coordinator picks reviewers from the changed file paths with a fixed mapping, so the same change always gets the same reviewers. The mapping lists the paths that trigger security review. A scope agent may add a reviewer, with a reason, but never drop one (#36).
- A reviewer whose skill is not installed is a limit of the review, never a silent gap.
- Every reviewer runs none of the change's code and quotes CI's results (ADR 0017).
- Each reviewer and each verifier works in its own worktree, on the pinned head commit, detached. The person's checkout is never switched (as in ADR 0014).
- Findings use the severities and meanings of the [Finding contract](../../plugins/company-skills/skills/golang-review/SKILL.md#finding-contract), which CONTRIBUTING already has every `<lang>-review` copy. A `<lang>-review` keeps its own verdict in its own report. Before verification, the coordinator maps source severities to the Finding contract, including Claude’s `important` as major and `nit` as minor, and assigns a severity based on impact when the source supplies none. The skill posts a comment review only, as `review-post` always does (ADR 0013), so no reviewer's verdict approves or blocks the pull request.

## How findings are checked

- A separate agent, which did not raise the findings, tries to refute each reviewer's findings at the pinned head.
- `review-cross-check` then merges duplicates across dimensions and matches each finding against the feedback already on the pull request. The coordinator compares the head that cross-check verified with the pinned head.
- The original report-only rule for needs-decision findings is superseded by [ADR 0033](0033-post-review-questions.md).
- The coordinator checks that every raw finding ends in exactly one outcome. A finding a step dropped is a deviation, listed in the attestation and the run report.
- The run does not audit the feedback already on the pull request. The fix loop does that every round (ADR 0014).

## What it leaves

- It posts one review with `review-post` by default, with an attestation even when there are no findings (ADR 0013). It always names the pinned head as the reviewed commit. The `report-only` setting runs the full review and returns the run report without posting to GitHub.
- When the pull request's head moved during the run, it posts `review-post`'s summary-only attestation anchored to the current head, with the pinned commit named as reviewed, and the findings go in the run report. If the head moves again between `review-post`'s own check and its post, `review-post` stops, as its `references/posting.md` says, and the run report says so.
- When the counts do not reconcile, it posts the verified findings, and the attestation lists each dropped finding as a deviation, in a section of its own that the Findings count leaves out.
- Before it posts, it looks for its own review attestation naming the pinned commit as reviewed on the pull request. When one is there, from an earlier try or a resume, it posts nothing more (ADR 0018). It knows its own attestation by `review-pr` on the `Skills:` line, so it hands `review-post` the skills the review used, and `review-post` prints every one.
- It returns the reviewed commit, the review's URL and the login it posted as. implement-tickets uses the login to note when the fix loop does not trust that account, as it does today.
- It ends with a run report. It never pushes, edits code, resolves threads, approves or merges.

## Settings

`<PR number or URL>`, `report-only`, `only <reviewer,...>` and `agents <n>`. The coordinator runs at most `n` agents concurrently and batches the rest. The name and default of four come from ADR 0018. A missing pull request is a stop that names it (ADR 0013). `only` applies after the mapping and the scope agent have picked, and the run report lists every reviewer it left out, as PR #118 did.

## Considered options

- **Keep the repository-local, Claude-only skill from #117.** A published skill lets both hosts and the shared review routine invoke the same entry point.
- **Require a person to start each review, as in #117.** Automated callers need the same entry point.
- **Have the calling agent conduct the review itself.** Independent reviewers and verifiers need separate assignments. The skill requires delegation and stops in a context that cannot delegate. A workflow agent is such a context, so a workflow caller runs `review-pr`'s workflow script, whose script starts the reviewers and verifiers ([ADR 0025](0025-in-a-workflow-the-script-starts-every-agent.md)).

- **Name it `code-review`.** Rejected: it clashes with Claude Code's built-in `code-review` (review of PR #34).
- **A name that does not mention a pull request**, such as `review-change`, to fit CONTRIBUTING's rule that skills are named for what they are about. Rejected by the repository's owner: `review-pr` says what it reviews, #117 and PR #118 used it, and it verifies, cross-checks and posts findings like the other `review-` skills. CONTRIBUTING's naming rule names it as the exception.
- **Add a review step to `review-fix-loop`.** Rejected: ADR 0014 already rejected a second review design inside the fix loop.
- **Pick reviewers by an agent's judgement alone** (PR #118). Rejected: two runs on one change can pick differently, and a missed reviewer goes unseen (#36).
- **A separate `review-assessment` skill and a curated heuristics file** (PR #48, #39 to #45). Deferred: the skill specifies the initial path mapping. The separate heuristics file and reviewer tally remain future work.
- **A test-gap reviewer from PR #34.** Rejected for #535: each language reviewer already has a "Testing and coverage" area that reports untested changes, and `generic-review` gives every language without a specialist the same area. A separate reviewer would repeat their findings.
- **An infrastructure reviewer from PR #34.** Deferred: it is not on main, and it needs its own ticket under the authoring rules.
- **Audit existing feedback in the same run** (PR #118). Rejected: the fix loop audits it each round.
- **Post only when the request says `post`** (PR #118). Rejected: ADR 0013 rejected "draft unless the request says publish".
- **Skip posting when the head moved or the counts do not reconcile** (PR #118). Rejected: the outcome would then depend on the run, which ADR 0013 rules out.

## Considered options for the 2026-12-12 amendment

The first version of this ADR left `review-post` unchanged. Its `Skills:` line then came only from the findings' sources, so a run whose findings all came from `code-review` did not name `review-pr`, and a retry could post a second review. Deviations had no place in the attestation.

- **Post each deviation as a minor finding.** Rejected: the Findings count is then too high exactly when the counts do not reconcile.
- **Name `review-pr` as a source on every finding.** Rejected: each comment then credits a skill that did not raise the finding.
- **Look for the attestation without its `Skills:` line.** Rejected: any other attestation of that commit from the same account would match, and the run would wrongly post nothing.

## Consequences

implement-tickets loses its own review agent and post-review agent, and passes its `agents` setting to the review coordinator as the cap on active review assignments. The current ticket workflow queue counts only agents it starts directly. The integration must share that concurrency budget with the coordinator before replacing the current Review phase. [ADR 0025](0025-in-a-workflow-the-script-starts-every-agent.md) says how: implement-tickets gives the nested `review-pr` script an `agents` number and keeps that many of its own slots for the script's whole run. Each review costs more agents than implement-tickets' single reviewer: a scope agent, one reviewer and one verifier per dimension, a cross-check, a post and a report. A finding is verified twice, once by its dimension's verifier and again in `review-cross-check`. `review-cross-check` stays unchanged. `review-post` gains three optional inputs, apart from the findings: the skills used, the review's own sources and the deviations. Its other callers need no change.

Spec #322 supersedes the closed issues #117 and #66. It must be aligned with this ADR before implementation. PRs #34, #48 and #118 close unmerged with a comment linking #322.

## Amendment of 2026-12-13

#397 decides to retire the implement-tickets workflow and run it from a session. So #327 connects `review-pr` to the session route only, and replaces the plan for a nested `review-pr` workflow script. Until #397 is done, the workflow route keeps its own review agent.

- The caller passes the base and head it has read, and the number of its `agents` slots that it keeps for the review.
- `review-cross-check` now takes an agent limit, so its delegates count toward that number. This replaces "`review-cross-check` stays unchanged" above.
- Each reviewer says how far it covered each checklist area: in full, in part, or not at all. `review-pr` sends a gap to one more reviewer before it posts. The caller cannot do that, because `review-pr` posts the review itself.
- The result has a status, `complete` or `partial`. The posted review lists each reason that it is partial.
- `review-post` posts replies after the review, so the review cannot say that one failed. It numbers its replies in the review, and each reply names its number and links the review. A later run that finds the review compares the two, and is `partial` when a reply is missing. Counting the account's later replies was rejected: the same account also replies to threads for other reasons.
- A host that cannot start agents gets no review. implement-tickets used to review its own code there and post the result.

## Amendment of 2026-12-19

#541 found that a run which stopped before any reviewer completed had no status: `partial` needs at least one completed reviewer.

- The result has a third status, `not reviewed`, for a run that stops before any reviewer completed. Its reason is the stop and why it happened, such as no agent delegation, no reviewer left after `only`, or every picked reviewer failed or unavailable. Such a run posts nothing. This replaces "The result has a status, `complete` or `partial`" in the amendment of 2026-12-13.
- `review-pr` defines the three statuses in its step 8. implement-tickets takes the status `review-pr` gives instead of defining it.

## Amendment of 2026-12-25

An earlier attestation of the pinned head may cover another base, and so another comparison. This replaces the rule under [What it leaves](#what-it-leaves) that an attestation naming the pinned commit is enough to post nothing more.

- The attestation names the reviewed base on a `Reviewed base:` line, as a full SHA.
- `review-pr` posts nothing more when its own earlier attestation covers the pinned head, the pinned base and this run's request.
- An attestation that names another base does not count.
- When an attestation otherwise matches but has no single readable `Reviewed base:` line, and no other one is a full match, the run is `partial`. It reports that review's URL and login, and posts nothing.

## Amendment of 2026-12-26

Two runs can both see no matching review before either posts. For a review from `review-pr`, use GitHub's single pending review per account and pull request to prevent concurrent submission. Repeat the coverage check after acquiring that slot. Only the run that created the pending review may submit it, and only if coverage is still missing. Leave an existing draft alone. If several submitted reviews match, report the ambiguity and post nothing.
