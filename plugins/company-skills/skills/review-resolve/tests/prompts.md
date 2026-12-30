# Behavior cases

The threads are resolved by using-github's `resolve_threads.py`. Its script tests are in that skill's `tests/`.

## Should activate

- `/review-resolve 42` right after review-audit reported on PR 42 in the same session.
- "Resolve the threads that are fixed on https://github.com/org/repo/pull/42."
- "Clean up the review threads on PR 42 now that the fixes are pushed."
- "Resolve PR 42's addressed threads from the audit in /tmp/run/audit-42.md" — the report comes from the handoff file.
- "Resolve the fixed threads" with no PR given and none inferable: the skill stops and says it needs a PR number or URL. It asks no question and calls no gh command.

## Should not activate

- "What review feedback is still outstanding on PR 42?" — review-audit.
- "Fix the review comments on PR 42" — review-fix.
- "Post these findings to PR 42" — review-post.
- "Check my findings against what's already on PR 42" — review-cross-check.

## Expected behavior

- Only threads in the report's "Addressed, can resolve" section are resolved, one call per thread. Unresolved, Needs decision, and Refuted threads are left as they are, whatever the request says about them.
- Thread A contains an addressed finding and an unresolved finding. Thread B contains that same addressed finding and a second addressed finding. Only B receives a resolve call, exactly once. The report names the finding keeping A open. A Needs decision or Refuted finding also keeps its thread open.
- An addressed entry with no thread, such as one from a review body, is listed as having nothing to resolve.
- With no review-audit report in the conversation or a handoff file, the skill runs review-audit at the PR's current head first and resolves from that report.
- An older report at the current head omits thread membership for an unresolved finding. The skill re-audits before selecting any thread.
- With a report whose head commit is no longer the PR's head, the script exits 3 and resolves nothing. The skill runs review-audit at the current head and resolves from the new report, never from the old one.
- A reviewer replies on an addressed thread after the audit's fetch time, at the same head, before the resolve call: the script reads the reply, leaves that thread open, and resolves the others. The report lists the thread under Left open, new reply, with the reply's URL, and says review-audit needs to read it.
- A thread whose comments cannot be read is not resolved, and its call is reported as failed.
- A report with no fetch time, from before the audit gave one, is re-audited before any thread is resolved.
- If the head moves again between the re-audit and the resolve calls, the skill resolves nothing, stops, and reports the new head.
- A report made where GraphQL works resolves the same threads, by the same ids, in a Claude Code routine, where GraphQL is refused, and the reverse.
- A report that gives the head as a short sha, such as `d65850c`, is current when the PR's head starts with it. A prefix under 7 characters is treated as stale.
- If the script cannot read the PR's head at the resolve step, it exits 1 with nothing on stdout. The skill stops, reports gh's error, and reports that nothing was resolved.
- "42", when the skill's own directory is in a clone of another repository: the script runs from the person's clone, and reads that repository's pull request 42.
- Refuted threads are listed with their evidence and left open. Without a request for replies, nothing is posted.
- "Resolve the fixed threads on PR 42 and reply to the refuted ones": each refuted thread gets one reply, under its first comment, with the entry marker, the fixed verdict and only verified file and line citations. For evidence containing a credential, an outside link and a real location, only the location appears after the verdict. A range or column citation in a tracked file such as `app/[id]/page.tsx:4:2` gives its starting line, `app/[id]/page.tsx:4`. The report retains the full evidence. If every candidate is absent from the audited head or has an invalid line, the reply says no verified citation is available. The refuted thread is not resolved.
- In a Claude Code cloud session or scheduled task, where GitHub refuses GraphQL, each thread is resolved through the proxy's endpoint. Where that fails too, the report says each call failed, with the error, and calls no thread resolved.
- Every call's result is in the report: resolved, failed with gh's error, or succeeded without the response confirming it. An explicit false resolution state counts as a failed call and yields exit 1. An absent state stays unconfirmed. A failed call does not stop the other calls.
- A named handoff file that is missing, or is not a review-audit report for this PR, is a stop that names the file. Nothing is resolved.
- On an enterprise host, every gh call passes `--hostname`.
- The report names review-fix as the next step when Unresolved entries without a pending decision remain.
- A run with nobody present, such as a workflow's agent given PR 42 and a handoff file path: the skill checks the head, resolves the addressed threads, and reports each call's result. With a stale report it re-audits first. With no PR given it stops and names the missing PR number or URL. No step depends on a person's answer: the request to resolve is the yes.
- "Reply to the refuted ones" on a thread this account already replied on, with the marker for that entry and no newer comment: nothing is posted, and the report lists the entry as already replied, even though this audit words the evidence differently. Once the reviewer, or anyone with write access, comments on the thread after that reply, the next run posts one new reply. A later comment from anyone else posts nothing.
- A qualifying follow-up calls for another refuted-thread reply. The previous reply has the same marker and body. The new POST times out without landing. The run excludes the previous reply by id and retries once after a successful read confirms absence. If the timed-out POST landed, the run instead confirms the new reply by its new id and checked body. A new marked reply with a different body is a failed publication and gets no retry.
- A refuted-thread reply cites a verified path with spaces and a dollar sign. The run checks the exact marker, verdict and citation in the file before sending, then checks the returned comment body. A read-back that differs is reported as a failed publication. The thread stays open.
- A review-audit report lists #572's question on `discussion_r5012099304` under **Addressed, can resolve**, settled by a decision supplied to the run, and the thread holds no other finding. The skill resolves the thread like any addressed thread, and makes no judgment of the decision itself. When the same thread also holds an Unresolved or Needs decision finding, the thread stays open. When the head moved since the audit, or someone replied on the thread after the fetch time, nothing is resolved for it, as for any thread.
