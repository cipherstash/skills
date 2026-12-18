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

## Restarting a run

Match local history by host, repository and PR number. Ignore records whose target cannot be verified.

A run can be started again after an earlier one stopped part way, even after it pushed: a session ended, a host restarted, or a caller ran the loop a second time. The new run keeps no state of its own from the earlier one, so it rebuilds what it needs from GitHub and the working tree:

1. Recover the history the earlier runs left: the newest summary comment's **History**, the run's marked replies on each thread, the handoff files under `.scratch/review-fix-loop/pr-<number>/` in the working tree, when they are still there, and all local branches matching `review-fix-loop/pr-<number>-r*`, including those without a run suffix. Use the earlier run reports or local audit records for written evidence behind a decision. When they are missing, keep any pending decision the summary records and report the missing evidence. Read the earlier audits before writing this run's first audit in its own run directory.
2. Audit the pull request's current head, as step 1 of the round says, never a head an earlier run recorded. Pass the prior audit records to review-audit to preserve finding ids. A fix an earlier run pushed is on the branch, so the audit finds its findings addressed or still open like any other. The run never pushes a round again from an earlier run's records.
3. Disclose the missing history. When a record is gone or cannot be read, such as a summary comment someone deleted, a summary with no **History**, or an earlier run's handoff files removed with its worktree, the run report and the summary comment say which history is missing and for which findings. A finding whose attempt count is missing starts its attempts again from none, and the report says so.
4. Carry each finding's attempts and fix commits and each decision request forward under its stable id: the decision stands, and the finding is not sent to `review-fix`, until a trusted person answers on its thread after the decision was recorded, a trusted comment brings new evidence about its claim, or the code it cites changes since the head the decision was made at. The run then works the finding again from its next audit, and the report says which of the three reopened it.
5. Name each local branch an earlier run kept, with its commits, as recoverable unpublished work. The run does not push it: a later round's fixes start from the audited head, and the report says the branch can be removed once a person has checked it.

Then the rounds go on as usual, and every write the run makes uses the markers above, so the run sends only the replies and updates still owed, and the summary comment it updates is the one the earlier run posted.
