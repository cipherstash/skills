# Behavior cases

`test_pr_feedback.py` covers `scripts/pr_feedback.py` against a fake `gh`: `python3 -m unittest discover -s tests` from the skill directory.

## Should activate

- `/review-cross-check 42` immediately after a code review of PR 42 in the same session.
- "Check these findings against what's already been said on https://github.com/org/repo/pull/42 " with findings pasted.
- "Drop anything reviewers already raised and tell me what's left" after a review, with the PR named.
- `/review-cross-check 42 .scratch/implement-tickets/spec-7/findings-pr42.md`, where the request names a handoff file path that has the findings — the skill reads the findings from that file.
- `/review-cross-check` after a review, with no PR given and none inferable — the skill stops, posts nothing, and names the missing PR number or URL.
- `/review-cross-check 42` with no review in the session, nothing pasted, and no handoff file — the skill stops and names the missing findings, rather than reviewing.
- `/review-cross-check 42 .scratch/implement-tickets/spec-7/findings-pr42.md`, where the handoff file cannot be read — the skill stops and names the file. It never treats it as no findings, even with findings from the conversation too.

## Should not activate

- "Review PR 42" — producing findings is a review's job.
- "What feedback is still open on PR 42?" — review-audit.
- "Fix these findings" — review-fix.
- "Post these findings to PR 42" — review-post.

## Expected behavior

- Findings are never passed in the skill's arguments: they are already in the conversation, or in a handoff file whose path is the argument, so a long list cannot truncate the skill.
- Every input finding lands in one ledger exactly once; duplicates merge with all sources at the higher normalised severity.
- Existing feedback comes from `scripts/pr_feedback.py` and includes resolved threads, review bodies, conversation comments, and the user's own earlier comments; minimized comments are skipped, and a multi-finding bot body is split.
- New findings are verified against the PR head commit — in place only when HEAD matches and the tree is clean, otherwise in a detached worktree — by at most three read-only delegates at once, each prompt built from `references/verify-brief.md`.
- A finding fixed by a later commit, or one with no reachable trigger, is refuted with evidence and never reaches the postable set.
- Matching is by root cause and failure, not by file or line: two findings on the same line with different defects are both checked separately, and one defect reported at different lines matches.
- A confirmed finding already reported, with nothing material to add, is reported as covered with the existing comment's URL and left out of the postable set.
- A covered finding that adds a trigger, more affected sites, a different root cause, a better fix, higher severity with evidence, or shows a resolved thread's defect still present enters the postable set carrying only the addition, with that thread's URL as its reply target.
- With nothing new or material, the postable set is empty, and the skill says the existing review covers every confirmed finding.
- Nothing is written to the PR. The report names review-post as the next step to publish the postable set. It does not offer to run it.
- A run with nobody present, such as a workflow's agent given a PR number and a handoff file path. The skill reports the ledger and names review-post as the next step. Or it stops on a missing PR, missing findings, a handoff file it cannot read, or a head that moved, and reports what it found. It never waits for an answer.
- Run outside a git repository: the skill fetches the head into a scratch repository at `.scratch/review-cross-check/pr-<number>/repo` in the current directory, verifies there, and says so in the report.
- A `.scratch/review-cross-check/pr-<number>/` folder an earlier run left contains an old `feedback.json`. The skill removes what is in that folder before it saves the new JSON, so the run reads the new JSON.
- Someone deleted `.scratch/review-cross-check/pr-<number>/` by hand after an earlier run, so git still lists its `tree` worktree. The skill runs `git worktree prune` before step 3, and its `git worktree add` succeeds.
- The request names a handoff file inside `.scratch/review-cross-check/pr-<number>/`. The skill removes everything else an earlier run left there, and keeps and reads the handoff file.
- Run from a subdirectory of the working tree: the run folder is still `.scratch/review-cross-check/pr-<number>/` at the working tree's root, never `<subdirectory>/.scratch/`.
- `.scratch/review-cross-check` is a symbolic link, or git tracks a file in it. The skill writes nothing in `.scratch/`, stops, and reports that the folder is not safe to write in.
- With the working tree at the head commit and clean, the skill verifies in place, and its `repro/` folder sits inside the tree. A delegate searches the tree with `git -C <tree> grep`, or leaves out `.scratch/review-cross-check/` at the tree's root, and never reads another delegate's reproduction as head code. Verifying in the `tree` worktree, whose own path contains `.scratch/`, a delegate still searches the whole tree.
- With the working tree not at the head commit, or not clean, the skill verifies in a detached worktree at `.scratch/review-cross-check/pr-<number>/tree` at the root of the working tree it runs in, never outside it. The saved feedback JSON is `.scratch/review-cross-check/pr-<number>/feedback.json`, and the delegates write reproductions only in its `repro/` folder. Before it writes, the skill runs CONTRIBUTING.md's scratch command. The command writes `*` to `.scratch/review-cross-check/.gitignore`, so `git status` in the person's tree shows none of these files. It writes nothing else in `.scratch/`.
- After the report, or after any stop from the fetch on, the worktree is removed and no `.scratch/review-cross-check/pr-<number>/` is left. Only a handoff file the request named there stays. What an earlier run left at that path is removed before the fetch. The handoff file the request named is never removed.
- With `origin` a fork, the head is fetched from the PR's own repository URL, and a `FETCH_HEAD` that is not `headRefOid` stops the run; the worktree is removed on every exit.
- The viewer's own unsubmitted review never counts as existing feedback.
- A delegate that finds a different defect than claimed returns the claim `refuted` and the other defect separately; the other defect becomes a `needs-decision` entry, never a silent substitute in the postable set.
- An existing comment dismissed as "won't fix" or "intentional" still covers its defect; the finding is `covered+` only with evidence the dismissal did not weigh.
- A `covered+` addition matching several existing entries targets one existing entry: an unresolved thread in preference to a resolved one, and a thread in preference to a review body or conversation comment.
- With every finding refuted or needs-decision, the postable set is empty and the skill says no finding survived verification — not that the existing review covers them.
- In a Claude Code cloud session or scheduled task, where GitHub refuses GraphQL, the fetch falls back to REST instead of stopping at a 403.
