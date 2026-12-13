---
name: review-resolve
description: Resolves the review threads on a GitHub pull request that a review-audit report found addressed, after checking the report is from the PR's current head, and reports the result of each call. Replies to refuted threads with the audit's evidence only when the request asks. Use when asked to resolve fixed or addressed review threads on a PR, to clean up review threads after a fix, or to reply to refuted review comments. Takes a PR number or URL, and a review-audit report from the conversation or a handoff file. Does not audit feedback by itself (review-audit), fix findings (review-fix), or post a new review (review-post).
argument-hint: "<PR number or URL> [handoff file path]"
---

# review-resolve

Resolve the review threads that an audit showed the code at the PR's head now addresses. Invoking this skill is the request to resolve them. The audit's evidence decides which threads qualify. This skill never judges a thread itself.

## Inputs

- **A PR number or URL**, from the request or the conversation. Without one, stop: say it needs a PR number or URL, and do nothing else.
- **A review-audit report** for that PR. Take it from the conversation, or from a handoff file whose path the request names. The handoff file holds review-audit's report as review-audit writes it, in Markdown: the PR URL, the full sha of the head commit audited, the fetch time ("fetched at"), and the `api`, then the sections **Unresolved**, **Needs decision**, **Addressed, can resolve**, and **Refuted**, each entry listing its source thread ids or saying it has no thread. A named handoff file that cannot be read, or that is not such a report for this PR, is a stop that names the file and why. With no report at all, step 1 runs review-audit.
- **Filtered report mode**, when the caller says it has filtered the report by trust, CI, or any other policy. If a report is missing, stale or incomplete, stop without resolving or replying. Do not replace it with a fresh audit. Return the reason to the caller so it can reapply its filters.
- **Replies**, only when the request asks for replies to refuted threads, such as "and reply to the refuted ones". Without that, this skill posts nothing.

Requires `gh` 2.48 or later, authenticated for the PR's host, and Python 3. A bare number means the repository at the current directory's `origin`, so run the script from the person's clone, never from a skill's directory.

## Steps

1. **A current report.** Outside filtered-report mode, with no report, run review-audit on the PR now, and use its report. An older report can omit thread ids on Unresolved or Needs decision entries, or the fetch time. If any finding neither lists its thread ids nor says it has no thread, or the report gives no fetch time, run review-audit again before selecting threads, except in filtered-report mode. With a report, check that it is still current: run the using-github skill's script as `python3 <skill dir>/../using-github/scripts/resolve_threads.py <PR> --head <head commit audited> --api <report's api> --since <report's fetched at>`, with no thread ids. The script documents its output and exit codes. Exit 3 means the report is not current. Either the PR's head moved since the audit (`stale`), or the report's `api` does not work here (`api_mismatch`). A report's thread ids only work on the API that produced them. So a report written where GraphQL works cannot be resolved where GraphQL is refused, and the reverse. On exit 3, run review-audit here at the current head and use the new report in place of the old one, except in filtered-report mode. Exit 1 is a stop that reports gh's error. Exit 2 is bad usage, such as a missing `--head` or an `--api` other than `graphql` or `rest`: stop, and report the script's stderr. Run review-audit at most once in this step. Completion: a report whose head commit is the PR's head and whose `api` is the script's `api`.

2. **Pick the threads.** Group the findings from all four sections by thread id. A finding can belong to several threads. Select a thread once, and only if every finding attached to it is in **Addressed, can resolve**. Leave a thread open when any finding is Unresolved, Needs decision, or Refuted. List addressed entries with no thread as having nothing to resolve. Completion: a list of distinct eligible thread ids, which may be empty.

3. **Resolve.** Run `python3 <skill dir>/../using-github/scripts/resolve_threads.py <PR> --head <report's head commit> --api <report's api> --since <report's fetched at> <thread id> ...` with every id from step 2. The script checks the head and the API again, then reads each thread's comments, and leaves open a thread with a comment created after the fetch time: the audit never read that reply, which may object to the fix. Otherwise it makes one call per thread. It uses GraphQL for a node id, and the CCR route `pulls/<number>/ccr/comments/<id>/resolve` for a REST comment id. That route is how threads are resolved where GitHub refuses GraphQL, as in Claude Code cloud sessions and scheduled tasks. Then act on the exit code:
   - 0: every call succeeded. A result with `new_reply` set made no call: list it under **Left open, new reply**.
   - 1 with JSON on stdout: one or more calls failed. Each result still says which. Do not retry a failed call in a loop. Report its error.
   - 1 with empty stdout: the script could not read the PR's head. Nothing was resolved. Stop, and report gh's error from stderr.
   - 2: bad usage, such as a thread id whose shape does not match `--api`. Nothing was read or resolved. Stop, report the script's stderr, and say that nothing was resolved.
   - 3: since step 1, the head moved, or the API that works here changed. The JSON's `stale` and `api_mismatch` say which. Nothing was resolved. Stop, and report the new head or API and that review-audit needs to run again.

   Completion: the script's JSON, with one result per thread id, or a stop that reports why nothing was resolved.

4. **Reply to refuted threads**, only when the request asks for it. For each **Refuted** entry with a thread, reply once. First read the pull request's review comments with `gh api repos/<owner>/<name>/pulls/<number>/comments --paginate`, and the account this run posts as with `gh api user --jq .login`. The thread's comments are its first comment and those whose `in_reply_to_id` is the first comment's id. When one of them is from this account and holds the marker `<!-- review-resolve:refuted <entry id> -->` for this entry, and no comment from anyone else is newer than the latest such one, post nothing and list the entry as already replied: an audit words its evidence differently on each run, so only the marker shows the reply was made. Otherwise write the marker on its own first line, then the audit's evidence for the entry, in the audit's words, to a scratch file. Replace every character outside letters, digits, hyphens and underscores in the entry id with a hyphen when naming the file. Post it as the reply under the thread's first comment: `gh api --method POST repos/<owner>/<name>/pulls/<number>/comments/<first comment id>/replies -F body=@<scratch>/reply-<sanitized entry id>.md`. The file keeps the evidence's backticks and quotes out of the shell. Add `--hostname <host>` after the endpoint when the host is not github.com. A Refuted entry sourced only from a review body or a conversation comment has no thread to reply under: post nothing for it, and list it in the report as having no thread. This is a REST call, so it works where GraphQL is refused. Do not resolve a refuted thread: the reviewer reads the reply and resolves it, or answers it. Record each call's result. Completion: for each refuted entry with a thread, one reply call with its result or a reply already there, or none when the request did not ask.

5. **Report.** State the PR URL and the head commit the threads were resolved at. Then:
   - **Resolved**: each thread id, with its entry ids and the call's result: resolved, failed with the reported error, or succeeded without the response saying the thread is resolved.
   - **Left open, new reply**: each thread the script left open for a reply after the fetch time, with the reply's URL from `new_reply`. Say review-audit needs to run again to read it.
   - **Nothing to resolve**: addressed entries with no thread.
   - **Refuted, left open**: each refuted thread, with its evidence. Say whether a reply was posted and the call's result, whether it was already replied and no one else has commented since, or that no reply was asked for.
   - **Still open**: each mixed-verdict thread with the finding ids that kept it open, and how many Unresolved and Needs decision entries the report holds. Name review-fix as the next step for the Unresolved ones.
   - Whether this run re-ran review-audit, and why.

   Completion: every thread id from step 2 and every refuted entry appears in the report with its call's result.
