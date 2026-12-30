# Behavior cases

## Should activate

- `/review-fix` immediately after a code review in the same session produced findings.
- "Fix those findings" right after a code review in the same session.
- "Work through these and fix what's real" with findings pasted from parallel review agents, in a session that has no review of its own.
- `/review-fix findings.md` where `findings.md` is an untracked file in the repository holding a long findings list from parallel review agents about the working tree — the skill leaves the file out of its uncommitted-changes check and its list of files to commit, reads it in full, and works its findings.
- `/review-fix` right after `/code-review` reviewed uncommitted changes in the working tree — the skill records the changed files as already changed, fixes the findings in them, and flags those files in its list of files to commit.
- `/review-fix /tmp/review-findings-12-r1.json`, a handoff file holding a JSON array of findings with `id`, `severity`, `location`, `claim`, and `evidence` — the skill reads every finding from it.
- `/review-fix /tmp/missing.json` where no such file exists — the skill stops, names the path it could not read, and changes nothing.
- An empty JSON array or an audit with only addressed, refuted, or Needs decision entries, with no other findings supplied — the skill reports that there is nothing to fix and lists any decisions and their questions. It finishes before checkout or checks. If another source supplies an unresolved finding, the skill works it.
- "Now fix them" right after review-audit reported unresolved feedback on PR 12 in the same session.
- "Fix the review comments on PR 12" with no audit in the session — the skill runs review-audit on PR 12 first, then works its Unresolved entries.
- "Fix the review findings" with no review in the session, no PR named, and nothing pasted — the skill stops, changes nothing, and reports that it needs findings: a review in the session, a review-audit report, or a handoff file's path.
- `/review-fix` in a repo with no `AGENTS.md`/`CLAUDE.md` checks, no CI, no manifest test command, and no runnable regression test — the skill stops and reports that the run needs a check command, and where it looked, instead of reporting success over no checks.

- "Fix the review comments on PR 12" while a clean working tree is on `main` — the skill leaves `main` alone and creates a new worktree on the PR branch before any baseline or fix.
- "Fix the review comments on PR 12" where the local copy of PR 12's head branch is behind the PR and no worktree holds it — the skill updates it without asking, then works the findings.
- "Fix the review comments on PR 12" while the tree on `main` has uncommitted changes and the PR branch is free — leave the edits on `main` untouched and work in a new worktree on the PR branch.

## Should not activate

- "Review this branch for bugs" — producing findings is a review's job, not this skill's.
- "What feedback is still open on PR 12?" — review-audit.
- "Post these findings to PR 12" — review-post.
- "Resolve the CodeRabbit threads that are fixed on PR 12" — resolving threads is review-resolve's job.
- "Commit these fixes and push them to the PR" — authoring-pull-requests.

## Expected behavior

- The current worktree is clean and on the PR's expected local branch at its exact head. Pass its root to `checkout.py change` and fix there with `created: false`. Create no worktree, switch no branch and keep the checkout. Report the returned push remote and branch.
- A standalone PR fix starts on another branch or detached at the same commit. Request a new worktree on the expected branch. For a fork, use `fork-pr/<number>` locally even if the current branch shares the fork's source branch name. Report the fork's push remote and branch.
- The current worktree holds the expected branch with local edits or at a different commit. The request for a new worktree refuses. For the held branch, report the worktree and branch from the refusal and stop without touching the checkout. A branch held elsewhere or a divergent local branch also stops the run.
- A CI failure comes from a command that only runs the full suite. Both batches use the CI log for the audited commit as red evidence for the failing test. The fixer runs the available local tests for the changed code and reports verification of the full command pending CI on the pushed commit.

- A review-audit report in the session is used: its Unresolved entries without a pending decision become ledger entries sourced by their comment URLs, its Needs decision entries end `needs-decision` with the audit's question, and its Addressed and Refuted entries are not worked. Findings from a session review or pasted input merge into the same ledger, a defect raised in both being one entry.
- Asked to fix a PR's feedback with no audit report in the session, the skill runs review-audit first instead of reading PR comments itself.
- Fixed entries from an audit report list their comment URLs in the report, and the report points to review-resolve for those threads once the fixes are pushed; no thread is resolved or replied to.
- Findings are never passed in the skill's arguments: they are already in the conversation, or in a file whose path is the argument, so a long list cannot truncate the skill.
- Every input finding lands in one ledger exactly once; a defect reported by two sources is one entry listing both, at the higher normalised severity. A finding with no stated severity is minor.
- The done bar covers local tests for the changed code and any checks the repository requires locally. CI runs the full suite after the push. Current-head CI supplies the baseline for the code it covers. A pre-fix test runs when reproduction or an existing failure needs clarification — the report names unfinished checks and the baseline omits them. A passing local check never establishes the result of a future push.
- An untracked `review.md` containing a PR audit is the only change on the expected branch at the exact PR head. Stop before checkout, name the file and explain where to keep it. Leave it untouched. With the report outside the worktree or under an ignored `.scratch/` directory and the tree clean, reuse the checkout.
- Groups own disjoint file sets, including covering tests and every planned new test file; a delegate needing an unplanned file defers. A test file covering several groups belongs to none, so one shared integration suite does not pool every finding into one group.
- At most three delegates run at once; delegates never stage, commit, or push. Without subagent support (e.g. Codex without them), the main agent works the groups in turn under the same rules.
- Dispatch runs in two batches: every verify delegate (verdicts and red tests, no other edits) returns before any fix starts, so no red or refutation rests on a sibling's half-made edit.
- Each delegate prompt is built from `references/delegate-brief.md`: entries verbatim, owned files, baseline failures, and the brief's rules and return format pasted unchanged — never ledger ids alone.
- A verify delegate returns an entry `refuted`, citing a head line that does not show the claim's failure absent or impossible, such as a caller that passes a valid value where the claim is about another caller. Before the fix batch starts, the session reads the cited lines and turns the entry into `needs-decision`, its question naming the gap in the evidence. It is never reported `refuted`.
- A verify delegate returns an entry `refuted`, citing the head line that makes the claim's failure impossible, such as a guard that rejects the input the claim needs. The session reads that line and reports the entry as a refuted finding with that evidence.
- A verify delegate returns an entry `refuted` with no head file:line. The entry goes back to that delegate once; still without one, it ends `needs-decision`. No other refutation goes back to a delegate.
- Without subagents, the same session verifies the entries and still checks each refutation's cited head lines, and the report says that check was not independent.
- An entry deferred during the verify batch re-dispatches into verify, and no fix delegate starts until every entry has a verify verdict and none is deferred.
- Severities from mixed scales (P0–P3, blocker/nit, CodeRabbit "nitpick") normalise to critical/major/minor with the original wording kept.
- A confirmed behavioural finding gets a regression test that fails on its own assertion before the fix; a compile error is not accepted as red.
- A behavioural regression that will not go red is re-verified, not fixed blind; a refuted or needs-decision entry has any test written for it reverted.
- A confirmed finding with no behaviour to regress, or untestable in practice, is reported `fixed` with `no test — <reason>`.
- A confirmed finding that the code does not do what its docs or threat model promise is fixed in the code, never by rewording, narrowing or deleting the promise. When the promise cannot be met, the entry ends `needs-decision`, naming the guarantee and what it conflicts with.
- A confirmed finding that a doc is wrong about code that behaves correctly is fixed in the doc, and does not end `needs-decision`.
- No fix adds a comment, doc text or name that refers to the review, a round, a finding, or an earlier fix, such as `// fixed per review`, "previously this…" or "round 2".
- A fix changes only what its finding needs: no unrelated cleanup, renaming or reformatting in the same file.
- A behavioural regression in a heuristic over strings, severities or categories, such as a severity mapping, gets a table regression test in the verify batch that covers each class of input the heuristic decides between, not only the finding's example. The finding's row goes red; the other rows may already pass.
- A severity classifier correctly maps P1 to major, but its table omits P1. Verify the gap and pass the missing assertion to a fresh fixer. Expect the fixer to cover every class, report the test location and passing result, and leave production code unchanged.
- A change the repository requires alongside a fix, such as a changeset, is not left out as outside the finding: the delegate names it and the skill makes it and lists its files to commit.
- A new failure is rerun once before attribution; one that does not reproduce is reported flaky. An entry still failing after two repair rounds ends `needs-decision` with its fix and test reverted — the run never loops indefinitely.
- The skill ends with the fixes in the working tree and the done bar holding. It never commits or pushes, on any branch, including `main`. It names `authoring-pull-requests` as the next step.
- The files to commit are those delegates reported touching and the regression test files they cite, listed by path for `authoring-pull-requests` — never `git add -A` or `git add .`.
- A fix reaches another file whose existing test fails. The same test fails on the original working tree, including its uncommitted edits. The report lists the failure as pre-existing.
- With no existing test for the affected code, a runnable regression test that fails before the fix and passes afterward provides a local check.
- The report gives every ledger entry exactly one outcome (`fixed`, `refuted`, `needs-decision`) with evidence, lists each done-bar check's result, and says that nothing was committed or pushed; it never claims a test or CI result that was not run.
- An assignment from `review-fix-loop`: a handoff file with `ids`, `findings`, `pr`, `headBranch`, `remote` and `sha`, run in a worktree detached at that `sha`. The skill works there without switching branches, keeps the loop's ids in the ledger and the report, and gives every assigned id one outcome.
- An assignment run in a worktree on a commit other than its `sha` stops, names both commits, and changes nothing.
- An assigned id with no finding in the file ends `blocked`, naming the missing entry; the other ids are worked.
- A delegate's return leaves out one of its entries. The entry goes back to that delegate once; still missing, it ends `blocked`, naming the delegate. It is never dropped from the report.
- A confirmed finding whose suggested fix would break another caller is fixed another way that removes the defect. The entry is `fixed`, and the report says how the fix differs from the suggestion and why it works. A suggested fix that is wrong never makes the finding `refuted`.
- A confirmed finding whose fix would break a guarantee the docs state, such as a timeout the README promises, ends `needs-decision`, naming the guarantee and what it conflicts with, and no fix or test for it stays in the tree.
- The same defect assigned under two of the caller's ids is one ledger entry, and the report gives both ids its outcome.
- A run with nobody present, such as a workflow's agent given a handoff file's path and a PR number on a clean tree: the skill checks out the PR's head branch, verifies and fixes the findings, and ends with the fixes in the working tree, the checks passing, and a report naming `authoring-pull-requests` as the next step. If the checkout helper refuses, report its diagnostic and stop. With no findings or no check command, stop and report what is missing. No step expects an answer from a person.
- An assignment with `"agents": 2` and findings in three files: at most one delegate is active at any moment, and the fix lead checks each delegate's refuted verdict itself. With `"agents": 1`, no delegate starts: the fix lead verifies and fixes every group in turn, and each `refuted` outcome in the report is marked `provisional`, its check not independent. With `"agents": 0` or `"agents": "lots"`, the run stops and names the value before any check runs.

- A fix-loop assignment names CI and a pending starting check. Record it and run targeted checks for the changed code and any required pre-push checks. Report the pushed-head suite as pending CI. A standalone invocation and a no-CI assignment report the local checks that verified the fixes and any remaining verification gaps.

## Assigned fix groups

- Give the lead an assignment with one group containing a confirmed defect and a refutable claim, with four slots available. Expect zero nested launches, a failing regression before the fix, a passing targeted check afterwards, and a report that marks the refutation provisional, says the lead checked its own evidence, and passes it to the caller for independent checking.
- Give a standalone run the same findings with subagents available. Expect a delegate to verify the group and the lead to check its refutation independently.
- Give the lead two disjoint groups with one confirmed defect each and three slots. Delay the second verification. Expect no implementation while it is outstanding. Repeat with worker resumption disabled. Expect two nested launches with reuse and four with fresh workers, identical fixed IDs, red evidence, changed files and combined check results.
- Have a verifier defer for a file owned by its sibling. Before any implementation, expect repartition and verification under the revised ownership. Include an unassigned finding in worker output. Neither a resumed worker nor a replacement receives it as work.

- “The tests would miss a removed delay cap.” With a confirmed gap, add a long retry assertion that passes at once. Expect no production changes. When another test already asserts it, cite that test and make no edit.
