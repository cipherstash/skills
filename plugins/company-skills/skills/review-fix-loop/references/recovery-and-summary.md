# Publishing the result and recovering a run

Read this before the run ends, at any stop, and whenever a write to GitHub gives no clear answer: what the session's run returns, how it keeps one current summary on the pull request, and how it checks a write before it tries it again (ADR 0024).

## The run's result

The run returns to its caller, and gives in the run report:

- `complete` or `partial`, decided as [completion.md](completion.md#complete-or-partial) says, and the stop;
- the final head: the full sha of the last head an audit checked, and the last sha the run pushed when no audit checked it;
- every finding's outcome, under its stable id, with its source links: resolved, fixed, refuted, needs a decision with the question, blocked, open, pre-existing, or from an untrusted or unverified author;
- the CI and review outcomes, apart from the feedback, as [completion.md](completion.md#complete-or-partial) gives them;
- the publication results: each push with the sha read back, each thread resolved, each reply posted, and the summary comment, each with its result: done, already there, or failed with gh's or git's error;
- the recoverable unpublished work: each local branch that keeps commits the run could not push, such as `review-fix-loop/pr-<number>-r<round>-<run>`, and each worktree the run left, with its path.

For a finding that is unresolved with a pending decision, give the checked technical verdict, claim, evidence and pending question with the pause reason in one private report entry under its stable id. Count it once as open. Retain both assessments if there is a disagreement. In the PR summary, show the confirmed limitation and outstanding question together for trusted, verified feedback, using independently checked wording and validated citations. Apply the existing public-text restrictions below.

A required publication that failed makes the run `partial`, even when the feedback, CI and the review are done. Every publication above is required: a push of a round's fixes, a thread resolution, a reply the run owes, and the summary comment.

## The summary comment

The pull request has one current summary comment from the run, which every run updates, so a reader never has to compare several of them. It is the last comment the run posts, at any stop, after the run report.

Its body starts with the marker `<!-- review-fix-loop:summary -->` on its own line. Below the marker, it says when it was last updated and links the report using the artifact URL returned by the host for this run, or says that run has no link. Then give the run's outcome fields, with open items first and each finding in one list. Use known statuses, round and attempt counts, commit ids, and the finding's stable id. For trusted feedback, include verified file and line citations and source comment links taken directly from this pull request’s GitHub records. From the audited repository, run `python3 "${CLAUDE_SKILL_DIR}/../review-resolve/scripts/validated_citations.py" <audited commit>` with one candidate `file:line` per line on standard input. In Codex resolve the script from the installed review-resolve directory. Run it separately for each finding. It emits up to eight verified citations per call. Use only its output and say when candidate citations were omitted. Apply the marker id rules in step 4 of the installed review-resolve SKILL.md to every public finding id. When a field fails validation, omit it and keep the original in the run report. Keep the full claims, questions, evidence, check logs and error details in the run report. An agent's wording, location or source field is never public text.

For a finding or a question with any untrusted or unverified source, even when a trusted comment raised it too, the summary comment gives only its id, the links to its source comments and their authors under the appropriate outcome heading, each login in a code span so it notifies no one. Its claim, question and evidence can repeat what the untrusted comment says, so they go in the run report only. This holds in every section, **Refuted, with evidence** and **History** included.

Last, under a **History** heading, it gives what a later run needs to go on: for each finding that a round tried to fix or that waits for a decision, its id, how many `review-fix` attempts it had, each fix commit that did not hold, and any pending decision with the head where it was recorded. Keep the written decision in the run report. For feedback from an untrusted or unverified source, apply the same id, link and author rule here.

To publish it:

1. Read the account this run posts as, with `gh api user --jq .login`, and the pull request's conversation comments, with `gh api repos/<owner>/<name>/issues/<number>/comments --paginate`.
2. Follow **Write GitHub Markdown** in `company-skills:using-github` to write `.scratch/review-fix-loop/pr-<number>/<run>/summary.md`. Before posting, check the file against the intended marker, commit hashes and verified citations and links. Use the audit and push records for the hashes and the verified outputs and GitHub records for the citations and links.
3. Take the newest comment from that account whose body starts with the marker. With one, update it in place: run `gh api --method PATCH repos/<owner>/<name>/issues/comments/<comment id> -F body=@<that file>`. With none, post it once: `gh api --method POST repos/<owner>/<name>/issues/<number>/comments -F body=@<that file>`. Leave older marked comments, and comments the run posted before it used the marker, as they are.
4. Read it back with `gh api repos/<owner>/<name>/issues/comments/<comment id>`, and check its body is the one the run wrote. Give its URL in the run's result.

When the update fails, or its read-back does not show the new body, the summary is a failed publication: the run's result says so, with gh's error, and is `partial`. A later run finds the same marked comment and updates it, so the summary is current again without a second comment.

## Publishing replies

Before posting a reply under a resolved thread, record the ids from the complete thread read used to decide a reply is owed. After posting, read it back with `gh api repos/<owner>/<name>/pulls/comments/<reply id> --hostname <host>` and compare its body with the checked file. Report a missing or different body as a failed publication. `review-resolve` applies the same file and read-back checks to refuted replies.

## A write with no clear answer

A write can fail in a way that does not show whether it went through: the call times out, the connection drops, GitHub answers with a 5xx status, or the session stops before it reads the answer. Never repeat such a write straight away. Read it back first, and send it again only when the read-back shows it did not land:

- a push: read the branch with `git ls-remote <remote> refs/heads/<branch>`. When it holds the round's commit, the push went through;
- a thread resolution: run `company-skills:review-resolve` again on the same audit. It rechecks the head, and resolving a thread that is already resolved changes nothing;
- a reply under a thread: read the thread's comments, as `review-resolve` does, for a reply from this account with the intended marker and an id absent from the pre-POST read. A matching body confirms the post. A different body is a failed publication. Retry once only when the complete read confirms the new reply is absent;
- the summary comment: after an update, read it back by its id, as step 4 above says. A post with no answer has no comment id to read, so list the pull request's conversation comments again, as step 1 says, and look for this account's comment with the marker and the body the run wrote. When it is there, the post landed: take its id and URL from that list.

Each write is sent again at most once. When it fails again, it is a failed publication, as above.

## Markers that make a rerun send only what is outstanding

Every write the run makes to a thread or the conversation carries a marker, so a rerun, or a read-back, can tell it was made even when the run never read the answer:

- the reply under a thread the run resolved starts with `<!-- review-fix-loop:resolved <finding id> -->`, one line, then the fixing commit or that the audit found none;
- the reply on a refuted thread carries `review-resolve`'s own marker, `<!-- review-resolve:refuted <finding id> -->`;
- the summary comment carries `<!-- review-fix-loop:summary -->`.

Before it posts a reply, the run looks for one from this account with the same marker on that thread, and posts nothing when it is there and neither the reviewer nor anyone with write access has commented since. So a rerun sends only the replies and updates still owed, and never a second copy of one that landed.

## Delivering the private report

Before delivery, prepare a mode 0600 copy under the local delivery rules in `company-skills:run-report`. Save only its absolute path alongside the delivery plan in the checkpoint. Verify ownership and permissions before reading it again. Use private artifact publication only if the host can look up delivery by a stable identifier chosen before the write. Save that identifier before publishing. Verify the intended report and private visibility on read-back, and save the returned URL. On same-attempt continuation, look up the saved identifier and reuse a verified delivery. Retry only when a complete lookup confirms the write did not land. An inconclusive lookup leaves delivery unverified and the run partial.

If the host lacks that lookup, plan the absolute owner-only report path beside the original log before writing. Use the local delivery rules in `company-skills:run-report`. On same-attempt continuation, check ownership, permissions and contents at the saved path. Reuse the file when it matches. Only a same-attempt continuation may replace a verified run-owned copy when the report changes. Replace it atomically using the same local delivery rules. A missing file can be written to the saved path. Leave an unverified existing file alone and report the delivery gap. Keep the local path out of the public summary.

## Restarting a run

A fresh invocation starts with a new per-PR allowance. It carries forward verified attempts, decisions, and recoverable unpublished branches as finding history. An explicit resume continues the interrupted PR's allowance even if this invocation has a new log. Match the original record by host, repository, PR number and run id. Never combine concurrent runs or infer which allowance to continue from the newest summary comment. When the original identity is unavailable or ambiguous, use the missing-record rules below.

1. Read the original private checkpoint, its resume registrations and all verified checkpoints for that allowance, as well as prior audits and logs, the current PR head, the account's marked replies and summary, and local handoffs and branches matching `review-fix-loop/pr-<number>-r*`, including older branches without a run suffix. Reconcile attempted invocations by original run id and round number, and finding attempts by those keys and stable finding id. A summary count and a private count that describe the same attempts are one history. Count a reservation and its later launch as one invocation. Treat a missing registered checkpoint, an unregistered resume checkpoint with a reservation, and conflicting assignments for one round as history gaps. An old audit or a local branch alone cannot prove that a push landed. Verify a recorded push with its read-back, the current remote ref and commit ancestry. If the tip was replaced, retain verified past publications as history and recheck each outcome at the replacement tip.
2. Restore the original cap, consumed rounds, per-finding attempts, pending decisions and original deadlines. A known dispatch or a reservation with uncertain launch consumes one round. Elapsed time during interruption counts toward every saved deadline. The run never pushes a round again from a saved assignment. Never start a new wait with a reset deadline. For a missing, unreadable or ambiguous checkpoint, or a count that cannot be reconciled, allow no additional fix dispatch on that PR. Preserve verified findings and disclose the missing history in both outputs. On either a resume or a fresh invocation, leave a finding with an unrecoverable attempt history open for a decision when another attempt might exceed its retry limit.
3. Audit the pull request's current head and pass prior audit records to reuse finding ids. Resolve eligible threads on that head even when the allowance is spent or unknown. Reconcile the pushed head and any replacement tip with current CI and review evidence. When the current head is a commit an earlier run pushed, keep that push's saved time and deadline for CI and a review due from that push (`synchronize`), on a resume or a fresh invocation. Never start the 15 minutes again. When a due wait has expired or its original deadline cannot be recovered from verified timing evidence, take a snapshot and report what remains pending. A review due from a later `ready_for_review`, `opened` or `reopened` event keeps its 30 minutes from that event, as [completion.md](completion.md#working-while-a-review-is-due) says, even when the push's deadline has passed or its saved time is missing. The passed deadline stops only the waiting for CI. On a host with a cancellable wait, read CI again without waiting when the review wait ends, whether the review landed or timed out, and take the CI outcome from that reading.
4. Keep pending decisions under their stable ids and carry the written evidence when available. Until a finding reopens, the decision stands: exclude it from automatic fix dispatch and leave its thread open. Carry the technical verdict and evidence alongside the pause, including on an unchanged rerun. A finding awaiting a decision becomes eligible again only when a trusted person answers on its thread after the decision, a trusted comment brings new evidence, or the code it cites changes since the decision's head. On a qualifying event, reassess under the same id before deciding eligibility. Report the event that reopened it in the audit and private report, and in the summary subject to its public-text rules. Name each verified recovery branch and its commits as unpublished work. Any new fix starts from the current audited head.
5. Finish outstanding outputs from reconciled evidence, including completed work from before interruption. Merge repeated observations by stable finding id, round and publication id so each completed action appears once. On same-attempt continuation, reconcile the current attempt’s saved report delivery plan using [Delivering the private report](#delivering-the-private-report) and reuse its verified report link or fallback path. On explicit resume, deliver the new attempt’s report using its own plan and path. Verify and link already delivered predecessor reports as historical evidence. If a predecessor report is missing, follow the skill’s recovery instructions for finishing it from its own log. Leave existing predecessor deliveries in place. Read back any prepared summary before sending it again and update the existing marked summary when its intended body changed. For uncertain replies, resolutions and summary writes, follow [A write with no clear answer](#a-write-with-no-clear-answer). If an existing output cannot be verified or safely retried, report that gap and finish partial.

Record the immediate predecessor separately from the original allowance in the new checkpoint and report. When resuming a resume, follow its verified original allowance ID and reconcile all registered reservations against that root. Keep imported outcomes and publication evidence in the new checkpoint, keyed by their original round and finding or publication ID. Keep this run's reservations separate. Use its own report delivery plan and path. Read back the predecessor's completed public writes and carry their verified IDs into reconciliation before preparing any new write.

Initialize each new `checkpoint.json` with `target` (canonical PR URL), `run` (this directory's run id), `original` (original run id), `cap` (original integer limit) and `reservations` (empty array). Preserve these fields on later writes. Record launch outcomes separately by round. Never recreate a missing original checkpoint on resume.

After reconciling the history and preparing the assignment, run `python3 "<skill dir>/scripts/reserve.py" <original-run-directory> <this-run-id> <next-round> <finding-id>...` before launching the fixer. Start at round 1. Only exit 0 permits launch. On failure, keep the findings open and report partial. Use one shared run directory tree with POSIX locking for the allowance.

The helper takes an exclusive kernel lock on `allowance.lock` in the original directory. The kernel releases it on exit. Never delete the lock file. Under the lock the helper checks the next round and cap against `allowance.json`, an ordered list of run ids and finding assignments, and each registered checkpoint at `../<run-id>/checkpoint.json` relative to the original directory. It saves the registration first and then atomically saves the reservation in this invocation's checkpoint. A gap between writes blocks dispatch. Preserve both records.

A run at its cap or with an unknown allowance still finishes the audit, eligible resolutions and report and permitted summary. Any outstanding work remains open with the reason.
