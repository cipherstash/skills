---
name: review-audit
description: Audits a pull request's existing review feedback (threads, review bodies, and comments from people and bots) against the PR's head commit, and reports which findings remain unresolved and which can be resolved. It is read-only and changes nothing on the pull request. Use when asked what review feedback is outstanding on a PR, which threads can be resolved, or to audit PR comments against the code. Takes a PR number or URL. Does not resolve threads or reply to them (review-resolve), fix findings (review-fix), run a new review, or cross-check new findings (review-cross-check).
argument-hint: "<PR number or URL> [handoff file path]"
---

# review-audit

Turn a pull request's accumulated review feedback into an audited list of what is still open. A comment is a claim about the code when it was written; every finding earns a **verdict** against the PR's current head, backed by evidence, before it is called unresolved or resolvable.

## Inputs

A PR number or URL, from the request or the conversation. Without one, stop: say the audit needs a PR number or URL, and do nothing else.

The outcome is the report. This skill only reads: it never resolves a thread, replies, comments, or pushes, whatever the report finds. Resolving the threads it finds addressed is review-resolve's outcome, and fixing the unresolved ones is review-fix's. When the request names a handoff file path, also write the report to that file, for a next step that runs in another agent.

## Steps

1. **Fetch.** Run this skill's [scripts/pr_feedback.py](scripts/pr_feedback.py) as `python3 <skill dir>/scripts/pr_feedback.py <PR>` and save its JSON to a scratch file — the script documents its fields; it needs `gh` authenticated for the PR's host. A non-zero exit stops the run with gh's error shown to the user. Record the head commit, `pr.headRefOid`. Completion: the JSON is saved and the head commit recorded.

2. **Tree at head.** Verification reads the head commit, never the user's uncommitted work. With `git rev-parse HEAD` equal to the head commit and `git status --porcelain` empty, verify in place. Otherwise fetch from the PR's own repository — `origin` may be a fork — `git fetch https://<host>/<owner>/<name>.git pull/<number>/head`, parsed from `pr.url`; stop if `FETCH_HEAD` is not the head commit (the PR moved mid-fetch: rerun step 1). Then `git worktree add --detach <scratch>/pr-<number> <head commit>` and verify there; never check out, stash, or reset the user's tree. Outside a git repository, stop: say the audit needs to run inside a clone of the PR's repository, and name the repository from `pr.url`. Never ask for a clone's path. Also fetch each thread's `originalCommit` by sha from the same URL; one that will not fetch (force-pushed away) leaves the thread's `diffHunk` as the record of what the reviewer saw. Remove the worktree on every exit from here on, including a stop or abort. Completion: a tree at exactly the head commit, and its path recorded.

3. **Collate.** Build one ledger of findings from the JSON:
   - In scope: unresolved threads, review bodies, conversation comments. A thread whose `resolved` is null had no resolution reported (the REST fallback); audit it as unresolved. Tally, without entering, resolved threads and minimized comments.
   - One item can carry several findings — a bot review body listing nitpicks, a comment with numbered points: split them. Items carrying none — approvals, praise, answered questions, walkthroughs and summaries, CI or bot status — are tallied by kind.
   - Each entry: an id minted here (F1, F2, …), source URLs, every source thread's id exactly as the JSON gives it, author, where the reviewer looked, the claim, the replies that bear on it (the author's "fixed in abc123", "won't fix", a reviewer's follow-up), and severity normalised to critical/major/minor — P0, blocker, or critical → critical; P1, major, or high → major; P2 and below, minor, nit, or nitpick → minor; unstated → minor — with the original wording kept.
   - Where the reviewer looked: for a thread, `path:line`, or `originalLine` at `originalCommit` once outdated (`line` is null); a `FILE` subject has no line; `side: LEFT` is a line the PR deleted, read in the base. For a review body, the review's `commit`. A conversation comment has none.
   - A `truncated` thread has more replies than fetched; page them from `gh api --paginate repos/<owner>/<name>/pulls/<number>/comments` by `in_reply_to_id` before summarising, since a "fixed in …" reply may be among them.
   - The same issue raised in several items is one entry listing every source, at the higher severity. Order most-severe first.

   Completion: every in-scope item is an entry source or tallied, and every finding appears in exactly one entry.

4. **Verify.** Group entries by the files they cite — an entry citing several by its first — pooling the smallest groups, and entries citing no file into the smallest, until there are at most three. Dispatch one delegate per group in one parallel batch — in Claude Code a `general-purpose` agent; without subagents, work the groups in turn under the same rules. Build each prompt from [references/verify-brief.md](references/verify-brief.md): fill its assignment with the PR URL, the head commit, the tree path, and the group's entries verbatim, and paste the rest unchanged. A prompt naming ids alone arrives empty.

   Then check every return. Read the head lines each `addressed` and `refuted` verdict cites: evidence that does not show the claim's failure removed, or impossible, downgrades the entry to `needs-decision`, the gap as its question. An entry missing from a return, a verdict other than `needs-decision` without head file:line evidence, or a delegate that failed, goes back once; still missing, the entry is `needs-decision`. Completion: every entry has one verdict — `unresolved`, `addressed`, `refuted`, or `needs-decision` — with checked evidence.

5. **Report.** In every section, give all source thread ids for each entry, or say it has no thread. When a thread has several findings, repeat its id on each. Map every entry to exactly one section, most-severe first within each:
   - **Unresolved** — id, severity (original wording), path:line at head, the claim in one line, the evidence it still holds, source URLs.
   - **Needs decision** — the question, and source URLs.
   - **Addressed, can resolve** — id, the evidence (head file:line, and the fixing commit where found), and which of its threads have every associated finding addressed; an entry sourced only from review bodies or conversation comments has no thread and says so.
   - **Refuted** — the evidence, each source thread id, and the id of each thread's first comment; an entry sourced only from review bodies or conversation comments has no thread and says so. Resolving it silently would hide a disagreement, so it stays open until someone replies with the evidence.

   Start the report with the PR URL, the head commit audited as the full `pr.headRefOid`, not a short sha, and the JSON's `api`, since the thread ids depend on it. Then the tallies from step 3. Completion: every ledger entry appears in exactly one section, and every in-scope item is traceable to an entry or a tally.

6. **Next steps.** End the report with the next steps, then stop. Name review-resolve to resolve threads whose findings are all addressed, and to reply to the **Refuted** ones with their evidence where the request asks for replies. Name review-fix to fix the **Unresolved** entries; it takes this report as its input. Leave out a step with nothing to act on. Completion: the report is delivered, and nothing on the pull request changed.
