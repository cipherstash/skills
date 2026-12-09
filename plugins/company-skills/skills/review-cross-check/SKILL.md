---
name: review-cross-check
description: Verifies new code review findings (this session's or pasted from parallel agents) against a pull request's head and its existing review feedback, and reports which are new, which add to existing threads, and which are covered or refuted. Use after reviewing a PR, or when asked to check findings against existing PR comments or drop findings reviewers already raised. Takes a PR number or URL. Does not perform the review, fix code, or post to the PR (review-post).
argument-hint: "<PR number or URL> [handoff file path]"
---

# review-cross-check

Reduce a fresh set of review findings to what the existing review has not said. Every finding earns a **verdict** against the PR's head before it is cross-checked, and every confirmed finding is matched against what reviewers already posted, so the results carry no false finding and no repeat.

## Inputs

- A PR number or URL, from the request or the conversation. Without one, stop and say the PR is missing.
- The new findings, merged from every place they are given:
  - a review run earlier in this conversation;
  - findings pasted into the request;
  - a handoff file whose path the request names. It is a Markdown or JSON file that lists findings. Each finding has a file:line, a claim, a severity, its source, and a failure scenario where there is one.

  A handoff file the request names that cannot be read, or holds no findings, is a stop that names the file. Never treat it as no findings.

  With no findings in any of these sources, stop and say the findings are missing. Producing them is a review's job.

Keep the skill's arguments to the PR and a handoff file's path. Arguments load into the prompt with this skill, so a findings list there can overflow the prompt and truncate the skill. Findings already in the conversation need no arguments; write a long list to a handoff file and pass its path.

A stop takes no further action. It reports what the skill found, what it had already done, and what would let it go on. This skill never waits for a person.

This skill writes nothing to the PR; posting is review-post's job.

## Steps

1. **Ledger.** Merge the new findings into one ledger: an id minted here (N1, N2, …), file:line, claim, failure scenario, severity, sources. Normalise severity to critical/major/minor — P0, blocker, or critical → critical; P1, major, or high → major; P2 and below, minor, nit, or nitpick → minor — keeping the original wording. The same defect reported twice is one entry listing both sources, at the higher severity. Order most-severe first. Completion: every input finding appears in exactly one entry.

2. **Fetch.** Run this step and step 3 from the working tree's root, `git rev-parse --show-toplevel`. Outside a git repository, run them from the current directory. Every `.scratch/` path below starts there. The run folder is `.scratch/review-cross-check/pr-<number>/`. Before writing anything in `.scratch/`, run this command:

   ```sh
   test ! -L .scratch && test ! -L .scratch/review-cross-check && test ! -L .scratch/review-cross-check/.gitignore && test -z "$(git ls-files -- .scratch/review-cross-check)" && mkdir -p .scratch/review-cross-check/pr-<number> && printf '*\n' > .scratch/review-cross-check/.gitignore
   ```

   When it fails, write nothing in `.scratch/`. Stop, and report that `.scratch/review-cross-check/` is not safe to write in. The command writes `*` to `.scratch/review-cross-check/.gitignore` on every run, so nothing in the folder is committed or shows as untracked. The skill writes nothing else in `.scratch/`, where a person may keep their own files.

   Then remove what an earlier run left in the run folder. In a git repository, run `git worktree remove --force .scratch/review-cross-check/pr-<number>/tree` when `git worktree list` names that path, then `git worktree prune`. Git keeps a worktree listed after someone deletes its folder by hand, and step 3's `git worktree add` then fails. The prune drops that listing. Then remove everything in the run folder except a handoff file the request named. Outside a git repository, this removes the scratch repository and its worktree together.

   Then run this skill's [scripts/pr_feedback.py](scripts/pr_feedback.py) as `python3 <skill dir>/scripts/pr_feedback.py <PR>` and save its JSON to `.scratch/review-cross-check/pr-<number>/feedback.json`. The script documents its fields, and needs `gh` authenticated for the PR's host. A non-zero exit stops the run with gh's error shown to the user, and removes the run folder as step 3 says for every exit. Record the head commit, `pr.headRefOid`. Completion: the JSON is saved and the head commit recorded.

3. **Tree at head.** Verification reads the head commit, never the user's uncommitted work. With `git rev-parse HEAD` equal to the head commit and `git status --porcelain` empty, verify in place. Otherwise fetch from the PR's own repository — `origin` may be a fork — `git fetch https://<host>/<owner>/<name>.git pull/<number>/head`, parsed from `pr.url`; stop if `FETCH_HEAD` is not the head commit (the PR moved mid-fetch: rerun step 2). Then `git worktree add --detach .scratch/review-cross-check/pr-<number>/tree <head commit>` and verify there; never check out, stash, or reset the user's tree. Outside a git repository, run `git init .scratch/review-cross-check/pr-<number>/repo`, fetch the head into it the same way, and verify in a worktree of it at the same `tree` path. The report says so. Remove the worktree and then `.scratch/review-cross-check/pr-<number>/` on every exit from here on, including a stop or abort. In a git repository, run `git worktree remove --force .scratch/review-cross-check/pr-<number>/tree` when that worktree exists, and then `git worktree prune`. Outside one, removing the folder removes the scratch repository too. A handoff file the request named stays. Completion: a tree at exactly the head commit, and its path recorded.

4. **Existing feedback.** Build a second ledger from the JSON: every review thread — resolved ones included, marked resolved — every review body, and every conversation comment, the user's own earlier comments included. Skip minimized comments. Split an item carrying several findings — a bot body listing nitpicks — into one entry each; skip items carrying none — approvals, praise, summaries, bot status. Each entry: an id (E1, E2, …), source URL, author, path:line — `originalLine` once a thread is outdated, with its `diffHunk` — the claim, its fix if one is suggested, the replies that bear on it, resolved or not. Page a `truncated` thread's remaining replies from `gh api --paginate repos/<owner>/<name>/pulls/<number>/comments` by `in_reply_to_id`. The viewer's unsubmitted review is excluded by the script. Existing entries are not verified here; auditing them is review-audit's job. Completion: every non-minimized item is an entry source or skipped as carrying no finding.

5. **Verify.** Group new entries by the files they cite — an entry citing several by its first — pooling the smallest groups, and entries citing no file into the smallest, until there are at most three. Dispatch one delegate per group in one parallel batch — in Claude Code a `general-purpose` agent; without subagents, work the groups in turn under the same rules. Build each prompt from [references/verify-brief.md](references/verify-brief.md): fill its assignment with the PR URL, the head commit, the tree path, the absolute path of `.scratch/review-cross-check/pr-<number>/repro/` as its scratch folder, and the group's entries verbatim, and paste the rest unchanged. A prompt naming ids alone arrives empty.

   Then check every return. Read the head lines each `confirmed` and `refuted` verdict cites: evidence that does not show the failure, or its impossibility, downgrades the entry to `needs-decision`. An entry missing from a return, a verdict other than `needs-decision` without head file:line evidence, or a delegate that failed, goes back once; still missing, the entry is `needs-decision`. Apply each confirmed entry's corrections — line, scope, affected sites, fix. A different defect a delegate reports alongside becomes its own `needs-decision` entry, never part of the confirmed one. Completion: every new entry is `confirmed`, `refuted`, or `needs-decision`, with checked evidence.

6. **Cross-check.** Match each `confirmed` entry against the existing ledger. A match is the same defect — the same root cause and failure — not merely the same file or line; one existing entry can cover several new ones, and one new entry can span several existing ones. Each confirmed entry gets one outcome:
   - `new` — no existing entry reports the defect.
   - `covered` — an existing entry reports it and the new entry adds nothing material. Dropped from the postable set.
   - `covered+` — an existing entry reports it, and the new entry adds material content. Record the addition alone, against the existing entry.

   An existing entry covers a new one only if it reports the same failure; existing entries are unverified, so a wrong or vaguer one does not swallow a correct finding — that is `covered+`. An existing entry its thread dismissed — "intentional", "won't fix", withdrawn — still covers the defect: `covered+` only with evidence the dismissal did not weigh, otherwise `covered`. A `covered+` addition attaches to one existing entry: an unresolved thread first, then a resolved thread, then a review body or conversation comment.

   Material content changes what the author would fix, where, or how urgently: a concrete trigger where the existing entry has none, further affected sites, a different root cause, a fix where the existing suggestion is wrong or incomplete, higher severity with evidence, or a resolved thread whose defect is still present at head. Rewording, extra explanation, and agreement are not material. Completion: every confirmed entry has one outcome, and every `covered` or `covered+` entry names the existing entries it matched.

7. **Report.** Report the ledger to the user, every new entry once:
   - **New** — id, severity, head file:line, the defect in one line, evidence.
   - **Adds to existing** — id, the existing comment's URL, the addition.
   - **Already covered** — id and the existing comment's URL.
   - **Refuted** — id and evidence.
   - **Needs decision** — id, and what evidence would settle it.

   The **New** and **Adds to existing** entries are the **postable set**. Each keeps its sources, severity, head file:line, and claim. An addition carries only what it adds, with the existing comment's URL as its reply target. State the head commit verified. Name review-post as the next step: it publishes the postable set. With an empty postable set, say the existing review already covers every confirmed finding, or, with nothing confirmed, that no finding survived verification. Completion: every input finding traces to one report section through its entry. The postable set has nothing from Already covered, Refuted, or Needs decision.

## Files

The skill keeps none of its own files. The report carries every result, so the run removes its worktree and then `.scratch/review-cross-check/pr-<number>/` with the saved JSON and the delegates' reproductions, whether it reported or stopped. A later run on the same pull request removes anything an earlier run left there before it saves its JSON, as step 2 says. It never removes a handoff file the request named, which belongs to the skill or person that wrote it, or `.scratch/review-cross-check/.gitignore`.
