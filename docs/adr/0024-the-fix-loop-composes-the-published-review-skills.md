# The fix loop composes the published review skills

Status: accepted, 2026-12-10. Supersedes parts of [ADR 0014](0014-the-fix-loop-acts-only-on-trusted-feedback.md), as listed below. Spec #383: tickets #384 and #385 made it, and tickets #386, #387, #388 and #389 extended it. Amended 2026-12-11 for the [round defaults and opening resolution](#one-fix-pass-by-default-ticket-400) and [post-push waiting](#waiting-after-a-push-tickets-305-and-398). Amended 2026-12-11 by ticket #347, which gives the workflow decisions 10 and 11, as [Refutations and the agent budget](#refutations-and-the-agent-budget-ticket-386) says. Amended 2026-12-13 to keep written evidence in the run report on both routes. Amended 2026-12-14 by [ADR 0029](0029-the-session-coordinates-ticket-builds-and-fix-loops.md): the session's route is the only one, so where this ADR keeps a different rule for the workflow, the session's rule applies. Amended 2026-12-15 by [#452](https://github.com/cipherstash/skills/issues/452). Amended 2026-12-18 by [#504](https://github.com/cipherstash/skills/issues/504). Amended 2026-12-19 by [#534](https://github.com/cipherstash/skills/issues/534), as [The session publishes a round with one command](#the-session-publishes-a-round-with-one-command-ticket-534) says. Amended 2026-12-26 by [#609](https://github.com/cipherstash/skills/issues/609), as [Benchmarking stays out of the skill](#benchmarking-stays-out-of-the-skill-ticket-609) says, and by [#611](https://github.com/cipherstash/skills/issues/611), as [A review's deadline follows its event](#a-reviews-deadline-follows-its-event-issue-611) says.

This amendment replaces the filtering options in ADR 0014 and the session accounting in decision 8 below. The fix loop handles independent PRs in parallel and requested stack members bottom up. All delegates share one limit across PRs, excluding the coordinating session. The loop fixes trusted, confirmed findings about the change at every severity and only reports pre-existing problems. Only the round and agent limits are configurable.

ADR 0014 made the fix loop audit, fix, push and wait in rounds, and resolve threads only after the audit of a commit it pushed. The loop also made its own decisions about each finding: it read comment authors and their permissions itself, gave findings keys of its own, and judged each thread's eligibility before review-resolve judged it again. Running the published skills one by one could then give a different outcome for the same pull request. Spec #383 has the loop compose `review-audit`, `review-fix` and `review-resolve` instead, and carry each finding through them.

This ADR records the decisions for the route where the session runs the rounds, the skill's normal entry. The typed command's workflow keeps ADR 0014's behaviour until a change to it is planned: spec #383 puts the workflow out of scope. Later tickets of spec #383 extend this ADR, each in its own section below.

## Decision

1. **The audit carries the finding record.** Each round starts with `review-audit` on the current head, asked for each author's permission. For each distinct claim it gives a stable id, the source comment links, the author's permission, the scope (`change` or `pre-existing`), the evidence at the audited head, and every thread the claim belongs to. The audit reuses a matching id from earlier records. For a new claim, it keys the id to the oldest source comment and a claim slug, not the claim's position. The loop decides trust from that record, under ADR 0014's trust rules, and carries the id through the fix, the resolution and the report.
2. **Provenance that cannot be read is unverified, not untrusted.** The audit retries a failed permission read once, and the loop once more. An author still unread is listed as unverified: its findings stay open, are never fixed and never resolved, and the run's result is partial. A source comment that cannot be read when the round's assignment is built is read once more, directly, and one still unreadable is treated the same way. The trusted findings go on. Before this, an unread author silently became untrusted, and the run could end as if nothing were open (#321).
3. **Every current audit is resolved, the first included.** Before any fix, `review-resolve` resolves the threads whose claims the audit found all addressed, from trusted sources, with the checks that cover each fix passed. A failed check about other code does not hold a thread back. A thread with any claim not addressed stays open whole, and a claim with no thread is reported on its own.
4. **Resolution rechecks the head and the replies.** `review-resolve` checks, just before each call, that the head is the audited head and that no one replied on the thread since the audit's fetch time. A reply the audit never read, such as a reviewer's objection on the same head, keeps its thread open for the next audit.
5. **Minor defects in the change are eligible.** The loop fixes every confirmed finding from trusted feedback about the pull request's own change, minor ones included. Severity sets the order of work. The loop reports pre-existing findings separately and leaves them unfixed.
6. **One `review-fix` run owns each round's fixes.** The loop sends the round's eligible findings to `review-fix` once, as an assignment: their finding ids, each source comment's text as GitHub holds it, the pull request, and the audited head, in a worktree detached at that head. `review-fix` keeps the loop's ids, assigns its own fix workers, checks their work, verifies each defect apart from the fix its comment suggested, and returns an outcome for every id, with `blocked` for one it could not work. A different fix that removes a real defect satisfies the finding. A fix that would break a documented guarantee needs a person's decision.
7. **One integration agent publishes the round, and never rewrites the branch.** It runs `authoring-pull-requests` on a path that adds new signed commits and pushes them to the pull request's existing branch, never its re-sign path, so the loop never force-pushes or rebases. When someone pushed meanwhile, whether the agent reads the move before its push or its push is refused, it checks each fix against the new tip before it publishes, as decision 15 says, and never merges the new tip in unchecked. The agent returns the sha it read back from the branch, or the local branch that keeps the commits it could not push, and the run is then partial.

This supersedes, for the session's route, ADR 0014's rules that review-resolve runs only after the audit of a commit the loop pushed, that a commenter whose permission cannot be checked is not trusted, and that minor findings are reported and never fixed by default.

## Considered options

- **Keep resolving only after a commit the loop pushed.** Rejected: a thread the author had already fixed stayed open through the whole run, and the closing comment listed it as open when the audit had found it addressed.
- **Treat an unread author as untrusted, as before.** Rejected: on #321 a dropped read turned trusted findings into untrusted ones, and the run reported nothing open.
- **Hold every resolution back while any check fails.** Rejected: an unrelated failure, such as a flaky deploy preview, would keep supported resolutions open for the whole run.
- **Number findings per run (F1, F2, …).** Rejected: the numbers change from one run to the next, so a rerun could not tell which finding it had seen.
- **Keep minor findings out by default, as ADR 0014 chose.** Rejected: fix loop runs on the Rust skill pull requests left 13 or more minor defects unfixed, each one introduced by the pull request itself. The round cap, not a severity filter, bounds how much new code a run adds.
- **Let the loop start a fixer per group, as the workflow does.** Rejected for the session: `review-fix` already partitions, verifies and recovers its delegates' work, and a second set of rules in the loop is how running the skills by hand gave a different outcome.
- **Publish with the loop's own commit and push steps.** Rejected: `authoring-pull-requests` is where the commit and signing rules live. Its re-sign path force-pushes, so the loop uses only the path that adds commits.

## Consequences

`review-audit`'s fetch script gains `--permissions` and a fetch time, and `review-resolve`'s script gains `--since`, which reads each thread's replies before resolving it. A session run can now end partial. `review-fix` gains assignments and a `blocked` outcome, and `authoring-pull-requests` gains a path that adds commits to an open pull request's branch without rewriting it. A session run fixes more findings by default, so it is more likely to reach its round cap. The workflow treats an unread author as untrusted. The [opening resolution amendment](#one-fix-pass-by-default-ticket-400) supersedes the original rule that the workflow resolved only after its own pushes.

## Refutations and the agent budget (ticket #386)

ADR 0018 gave the workflow an `agents` cap, and #368 has implement-tickets keep slots for each nested fix loop. The session's route ignored the setting, and the skills it ran started up to three delegates each, whatever the caller allowed. A fixer's refutation that no one else checked could also end a finding with no reply on its thread, and an audit that later disagreed with the fixer left the finding open with nobody deciding it (#347).

8. **One budget covers the run and the skills it runs.** The session's route takes `agents`, 4 by default. The run never has more than that many agents active, counting `review-audit`'s verify delegates, `review-fix`'s fix lead and delegates, the agent that checks provisional refutations, and the integration agent. Both skills take the limit from their caller. The session counts as one agent whenever it does a step's work, as the audit's lead, `review-fix`'s fix lead or the integration agent, and holds no slot only while it waits for a subagent it started, so the audit runs with a limit of `agents` minus one and `review-fix` starts at most `agents` minus one delegates.
9. **A fresh agent checks the fix lead’s own refutations.** With one slot or an assignment that forms a single group, the lead verifies the findings directly and marks its refutations provisional. Once the lead returns and frees its slot, a fresh agent checks those refutations. When delegates verify groups, the lead checks their refutations.
10. **Weak refutations and disputes go to a person.** A refutation whose evidence does not hold up, or that a later audit lists as unresolved, is a decision for a person, with both sides' evidence. It is not sent to a fixer again until a trusted person answers, new evidence arrives, or the code it cites changes.
11. **A trusted, audit-checked refutation gets one reply, and its thread stays open.** `review-resolve` marks the reply with the finding's id and posts a fixed verdict with file and line citations verified at the audited head. With no verified citation, it says so. It keeps the full evidence in the run report and posts again only after the reviewer, or someone with write access, comments. A mixed thread, with fixed claims and a refuted one, stays open too. A refutation with its reply needs nothing more, so its open thread does not make the run partial.

The workflow keeps its own budget rules until #368 changes them. #347 gave it decisions 10 and 11: after each audit, its script picks the trusted refuted entries that have a thread, and a reply agent writes the audit report with only those entries and runs `review-resolve` on it, asked to reply to the refuted threads. A later run's gather agent reuses the finding id in the marker of a reply this account posted, so a rerun posts no second reply, and an uncertain match goes to a person. A fixer's refutation whose evidence does not hold up, or that a later audit lists as unresolved, goes to a person, and the workflow does not send it to a fixer again in the same run. A refutation the check gave no result for can go to a later round's fixer, since no agent judged it. Both routes retain every source a finding had during the run, including sources inherited when its id changes. They publish feedback through structured fields such as the id, outcome, verified citations and source comment links. Feedback with any untrusted or unverified source appears under its outcome by id, link and author only. The run report holds the full claims, questions, evidence and error messages. The workflow’s **Refuted, with evidence** section directs readers to the report. Its closing comment cannot run the citation verifier, so it omits the locations returned by the audit agent. Thread replies and the session summary can include citations checked against the Git tree.

### Considered options

- **Let the session ignore `agents`, as before.** Rejected: a nested loop could start more agents than the slots its caller kept.
- **Check a lone fixer's refutations in the same agent.** Rejected: the agent that refuted a claim cannot check its own evidence independently.
- **Remove secrets from prose before posting it.** Rejected: redaction missed values in typed declarations and damaged ordinary line numbers. Fixed wording and verified citations let reviewers inspect the code. They need the run report for the audit’s reasoning.
- **Reply only when the text differs from an earlier reply.** Rejected: an audit words its evidence differently each round, so the thread would get a new reply each time.

## Verifying fixes and bounding retries (ticket #387)

ADR 0014 capped the loop at three rounds and stopped it when a fixed finding came back open. With audits and resolutions now run on every head, and publishing done by its own agent, a "round" no longer said what the cap bounds, and one stubborn finding ended the run for every other one.

12. **The cap counts `review-fix` runs.** The default is three. Audits, resolutions, publishing and waits count none, and a round with nothing eligible starts no `review-fix` run. The last head the run pushed is always audited and resolved, even when the cap is spent.
13. **Every finding gets an outcome, pushed or not.** A run that fixes nothing, or a round that pushes nothing, still reports each finding it read, and a fix that was never pushed is not reported as fixed.
14. **A fix that comes back is retried once, then goes to a person.** A finding reported fixed, whose fix reached the branch with CI passed, that a later audit still finds open goes into the next round's assignment once, with the fix that did not hold, while the cap allows. If it comes back again, or no round is left, it ends `needs-decision` naming the exact decision needed. The run goes on with the other findings, and ends `partial`.
15. **A branch that moved is checked before publishing.** When someone pushed after the audit, whether `git ls-remote` shows it or the push is refused, the integration agent checks each fix against the new tip before `authoring-pull-requests` pushes: a fix already on the branch is left out, and a finding whose code changed in another way goes back to the audit. The local tests for the changed code run again on the combined tree. The loop never force-pushes, and work it could not publish stays on a local branch it names.

This supersedes, for the session's route, ADR 0014's rule that the run stops when a fixed finding comes back open.

### Considered options

- **Keep stopping when a fixed finding comes back.** Rejected: one finding a fixer misjudged ended the run for every independent finding still open.
- **Retry until the cap.** Rejected: a fix that failed twice is more often a disputed claim or a design question than a slip, and each retry adds code for the next audit to judge.
- **Count every step, audits included, against the cap.** Rejected: verifying the last push would then need a round the cap had already spent, and a run could end on a head no audit saw.
- **Merge the new tip and push every fix.** Rejected: a fix someone else already made would land twice, or conflict, and a finding whose code changed would be credited to a fix written for code that is gone.

## Completion from CI and review events (ticket #388)

These decisions for the session's route come from the incidents in #303, #304 and #305.

16. **CI is diagnosed, not just read.** At each audit the loop reads the pull request's `mergeable` and `mergeable_state` with the head's check runs and statuses. A conflict with the base stops the run with `merge conflict`, since GitHub runs no `pull_request` workflow on a conflicted pull request (#304). A failure of the runner rather than the code is rerun once. A failure that the pull request did not cause, such as one that fails on the base commit too, is reported apart, does not keep the run going and does not hold a thread back, and stops it with `CI failing, unrelated`. Every other trusted failure goes to `review-fix` as a finding. When CI otherwise succeeds but omits a check that covers the change, its outcome is `CI incomplete`, the run ends partial, and its pushed fixes remain unverified.
17. **No CI is not passing CI.** When no workflow at the base commit runs on the pull request, the stop is `no CI`, the full suite is unverified and the run is partial. When a workflow should have run and nothing did, or the absence has no explanation, the stop is `CI missing` and the run is partial.
18. **The loop waits only for a review the repository triggers on that head.** A review is due when the pull request is ready, the reviewer is trusted, and the repository's review workflow at the base commit runs on the event that made the head: `synchronize` for a push, or `ready_for_review`, `opened` or `reopened`. The loop works on the feedback already there while a review is due, and before it ends, at any stop, waits up to 30 minutes from that event for the review and audits what arrives (#303). When the workflow does not run on the event, it does not wait, and the report says why and names the reviewed head (#305). A review that does not land in time makes the run partial. The loop still never requests a review.
19. **Feedback, CI and the review are separate outcomes.** The run report and the closing comment give each one apart. The run is complete only when no feedback the run must work is open, CI passed, and the review landed or was not due.

The typed command's workflow is unchanged, so #303, #304 and #305 stay open for it.

### Considered options

- **Treat no check runs as a CI result after a wait.** Rejected: on #295 a conflicted pull request had no check runs, the loop stopped with `nothing open`, and a fix that broke two tests went unseen (#304).
- **Hold the run open for any failing check.** Rejected: an unrelated failure, such as an expired secret on a deploy preview, would keep a finished pull request in the loop until the round cap, and the loop would try to fix code the pull request never touched.
- **Rerun a failing check until it passes.** Rejected: a real failure would be hidden behind retries. One rerun tells a lost runner from a broken test.
- **Wait for the starting head's review before round 1.** Rejected: the findings already on the pull request can be fixed meanwhile, and the 30 minutes count from the event, so the work overlaps the wait instead of adding to it.
- **Wait 30 minutes after every push, whatever the review workflow runs on.** Rejected: in this repository no push triggers a review, so each round waited for nothing and reported a timeout instead of the real reason (#305).
- **Request a review when none is due.** Rejected: the loop does not commission reviews, as spec #383 says, and a requested review costs the repository a run it did not ask for.

## Recovering a run and publishing one summary (ticket #389)

Each run posted a new closing comment, so a pull request worked several times had several, and only the newest was current (#308). A run that stopped part way, after a push, left the next run nothing to go on but the pull request itself: it could not tell a fix it had tried from a fix it had not, or a decision a person was asked for from a new finding. A write with no answer, such as a reply whose response was lost, was either repeated or dropped.

20. **The run returns its result.** The final head, every finding's outcome under its id, the CI and review outcomes, the result of each write to GitHub, any unpublished work it kept, and whether the run is `complete` or `partial`. A required write that failed, a push, a resolution, an owed reply or the summary, makes the run `partial`.
21. **One summary comment, updated in place.** The run marks its closing comment with `<!-- review-fix-loop:summary -->`, finds its own newest marked comment on a later run, and updates it with `PATCH` instead of posting another. The comment says when it was updated and links that run's report, and its **History** keeps each finding's attempt count, fix commits, decision status and audited head for the next run. The linked report holds each decision's question and evidence.
22. **A restarted run starts from the current head.** It audits the head the branch has now, never repeats an earlier run's push, recovers the history the summary comment, its marked replies and any local handoff files and branches hold, and says which history it could not recover. A fresh invocation starts a new round allowance. An explicit resume continues the original allowance and requires verified private checkpoints for further fixes. Public history cannot establish whether an interrupted dispatch spent a round before publication, so a gap permits audits and reporting but blocks dispatch.
23. **Decisions carry forward.** A finding waiting for a person stays waiting, and goes to no fixer, until a trusted person answers on its thread, a trusted comment brings new evidence, or the code it cites changes.
24. **Read back before writing again.** A write with no clear answer is read back first: the branch with `git ls-remote`, a reply by its marker, the summary by its id, a resolution by running `review-resolve` again. It is sent again at most once, and only when the read-back shows it did not land. Each reply carries a marker, so a rerun sends only what is still owed.

The workflow still posts a new closing comment on each run, so #308 stays open for it.

### Considered options

- **Post a new comment and delete the old one.** Rejected: a deleted comment loses its link and any replies people left under it, and a failed delete leaves two.
- **Keep the run's only history in a file in the working tree.** Rejected: a run in a fresh clone, or after its worktree was removed, would find nothing. The pull request remains the shared record. Local checkpoints supplement it for explicit resumes within the same checkout.
- **Retry a failed write until it lands.** Rejected: a write that did land but lost its answer would be repeated, giving a thread two replies.
- **Find the summary by its text, as the workflow does.** Rejected: each run links a new report and words its findings differently, so the text never matches (#308).

## One fix pass by default (ticket #400)

Both routes allow one fix pass by default, include minor defects in the change and resolve eligible threads from the opening audit. Verification of the final pushed head uses no fix pass. In the session, a separate fix agent receives the trusted assignment. Without that agent the run reports the findings still open. This amends the earlier defaults, the workflow's resolution after its own pushes only, and the session's fix lead.

## Waiting after a push (tickets #305 and #398)

CI and an automated review triggered by a push share one 15-minute deadline from that push. Decision 27 covers a review triggered by another event. Both routes check whether the trusted reviewer handles that event. The session uses a cancellable host wait when available. A workflow or session that cannot guarantee cancellation takes a foreground snapshot and reports what is pending. The ticket caller also reads CI once before starting the fix loop.

Amended by [#532](https://github.com/cipherstash/skills/issues/532): the session waits for CI with one foreground command, `wait_ci.py`, after its other post-push work. It reads the checks at a short interval and returns when they pass, one fails, the head moves, or the deadline comes, so the session makes no step per sleep and no wait outlasts the deadline or the run. A host that cannot stop the command reads once with its `--once`. Rejected: fixed sleeps with a check read around each, which in the #503 benchmark cost 18 to 64 seconds of coordinator steps a run and kept sleeping after CI finished.

The loop may hand its audit checkout to the fix lead after every reader finishes and it verifies ownership, a clean detached tree and the current audited head. Standalone audits retain their usual cleanup.

## Fix worker reuse (ticket [#504](https://github.com/cipherstash/skills/issues/504))

When an assignment forms a single group, the fix lead works it directly and returns its own refutations for independent checking. For multiple groups, the lead may resume verifiers within the same budget after verdicts and ownership are settled. A fresh worker receives the same bounded fix assignment when reuse is unavailable.

## Repeated audits (ticket #506)

The session refreshes feedback and trust each round. It may carry an independently checked verdict across identical feedback, findings, head, base tip and merge base when all supporting evidence is immutable. A changed commit can affect a finding through an indirect dependency. Every attempted fix receives independent verification. The fix handoff uses original trusted source bodies keyed by membership on the audited PR.

In the session, a full read-only audit starts on the verified pushed SHA while CI runs (#507). Resolution and completion use refreshed feedback, head, review and CI state. The same deadline and agent budget cover the overlap.

## Prepared audit inputs (ticket [#533](https://github.com/cipherstash/skills/issues/533))

Before the session starts an audit agent, it fetches the feedback with author permissions, makes a detached checkout pinned to that snapshot's head, records the checkout as soon as it is made, and reads the merge base and the base tip. It passes all four to `review-audit`, so a repeat audit can still reuse carried verdicts. The audit reads the pull request's current head once and runs its own `prepared_inputs.py` check. On a mismatch it stops and names both commits, and the session prepares again at the new head. The audit never removes a checkout it was handed. If preparation fails, or the audit stops on any other check of the prepared inputs, the session falls back to the audit's own fetch and checkout.

`review-audit` verifies three or fewer entries requiring investigation itself, under the same verify brief, and starts delegates only for more. A standalone audit without prepared inputs fetches and checks out as before.

## The session publishes a round with one command (ticket #534)

In the #503 benchmark rerun, starting the integration agent to publish a round took 48 to 61 seconds in all twelve trials, while its GitHub calls took 0 to 2 seconds. The steps on the usual path have one right answer, so a script can take them.

25. **The session publishes with `publish_round.py`, and starts the integration agent only when the branch moved.** This amends decision 7. The command stops unless the round's worktree is at the audited head, makes one signed commit of only the listed files, stops on an unsigned or bad signature, runs the pre-push checks the session names or accepts their results for the same tree, and pushes with a plain fast-forward push to the head branch, a fork's for a fork. It reports a push only when `git ls-remote` reads the new commit back. It never force-pushes, rebases or rewrites a commit. When the tip is not the audited head before the push, or the push is refused, it pushes nothing, keeps the commits on the round's recovery branch, and returns `branch-moved` or `push-refused`. Only then does the session start the integration agent, which checks each fix against the new tip as decision 15 says, so no fix lands twice. The command lives in `review-fix-loop`, not `using-github`, because only the loop publishes a round this way.

Considered: keep the integration agent for every round. Rejected: it adds about 50 seconds to every round that pushes, for steps with no judgement in them. Considered: move the publish steps into `authoring-pull-requests` as a script. Rejected for now: the loop is the only caller, and the skill's text path stays for people and for the integration agent.

## Benchmarking stays out of the skill (ticket #609)

The skill asked every run to time each agent launch, GitHub request, check and wait. Runs could rarely recover those times, so they reported unknown values and a deviation that told the reviewer nothing about the findings.

26. **The skill records no benchmark data.** The timing script, its tests and the benchmark procedure live in `scripts/benchmark503/`, with no opt-in mode in the skill. Both reports are rendered from the run's private checkpoint and give round counts, with no elapsed times, phase durations, overlap or agent counts. The checkpoint keeps each push's time and deadline, because the 15-minute wait depends on them, and a restarted run keeps the original deadline.

## A review's deadline follows its event (issue #611)

A person can mark a draft ready after the run has pushed. Decision 18 gave that review 30 minutes from its event, while the shared deadline after a push left it only the rest of the 15.

27. **Each review's deadline runs from the event that triggered it.** A review triggered by the run's push (`synchronize`) shares that push's 15 minutes with CI. A review triggered by `ready_for_review`, `opened` or `reopened` gets up to 30 minutes from that event. For a starting-head review that remains due and whose findings still apply after publication, use the earlier of its original deadline and the first post-push deadline, including after later pushes and on restart ([#616](https://github.com/cipherstash/skills/issues/616)). A review due from a new event after publication keeps its own deadline. When a review is due on the last head, the run waits only for that one, even if an earlier head's review still has time left, because the later review covers the code that will merge.

Considered: end every wait 15 minutes after the push. Rejected: a review that starts late in that window would usually time out, and the run would end without acting on its findings.
