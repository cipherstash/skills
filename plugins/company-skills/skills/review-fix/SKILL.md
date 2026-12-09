---
name: review-fix
description: Verifies and fixes code review findings, each confirmed defect fixed red first with a regression test where one can be written. Use when asked to fix or work through findings from this session's review, from a PR's unresolved review feedback (audited with review-audit), or handed over by review agents, in the conversation or a handoff file. Ends with the fixes in the working tree and the checks passing, for authoring-pull-requests to commit and push. Does not perform the review, commit or push, reply to or resolve PR threads (review-resolve), or audit a PR's existing feedback (review-audit).
argument-hint: "[PR number, or path to a handoff file]"
---

# review-fix

Turn code review findings into verified fixes. A finding is a claim, not a fact: every one earns a **verdict** backed by evidence before any code changes, and a confirmed behavioural defect goes **red first** — a regression test that fails on the current code — so the test outlives the fix.

## Inputs

Every source of findings present, merged:

- **A code review** run earlier in this conversation.
- **A review-audit report**, in this conversation or in a handoff file whose path is the argument: take its **Unresolved** entries as findings, each sourced by its comment URLs and carrying the audit's evidence into the verify batch. Carry its **Needs decision** entries straight to `needs-decision` with the audit's question, unless the user has since answered it. Skip **Addressed** and **Refuted** entries — the audit has already settled them.
- **Findings handed over** by the user or by parallel review agents in the conversation.
- **A handoff file** whose path is the skill's argument. This skill reads a JSON array of finding objects, each with `id`, `severity`, `location` (file:line), `claim`, and `evidence`, and optionally `trigger` (the failure scenario), `fix`, and `source`. That is the shape implement-tickets writes. It also reads a Markdown file that gives the same fields for each finding, such as a saved review or review-audit report. Read the file in full before step 1. A path that does not exist or cannot be read is a stop that names the path.

Keep the skill's arguments short: a PR number or a handoff file's path. Arguments load into the prompt with this skill, so a findings list pasted there can overflow the prompt and truncate the skill. Findings already in the conversation need no arguments; write a long list to a handoff file and pass its path.

Asked to fix a pull request's review feedback with no review-audit report for it in this conversation, run review-audit on that PR first — it changes nothing on the PR — and take its report as above. With no source at all, stop: take no action, and report that the run needs findings, from a review in this conversation, a review-audit report, or a handoff file's path. Producing findings is a review's job, not this skill's.

Merge all supplied sources first. If the merged inputs contain no findings to verify, stop and report any Needs decision entries with their questions. An empty JSON array or an audit containing only settled findings needs no checkout or checks.

For a run with findings to verify, run `git status --porcelain`, leaving out the handoff file named as the argument: it is the run's input, not a change to commit. Any other line is a file that already carries uncommitted changes. A review of the working tree, such as `/code-review` with no target, finds problems in exactly those files, so they do not stop the run; step 3 records them as the baseline. Never stash, reset, or switch branches over existing work.

Findings about a pull request — a review-audit report, or a review of a PR — are fixed only in a checkout of that PR. review-audit verifies in a temporary worktree it removes, so the user's tree may be on any branch; establish the checkout before step 1:

- Run `gh pr view <PR> --json headRefName,headRefOid,headRepository,headRepositoryOwner,url`. For every PR-targeted fix, stop if the tree has uncommitted changes, including when the current branch is the PR’s head branch. Report the changed files and both branch names, and say that a clean tree lets the run continue.
- The checkout is right when the current branch is the PR's head branch and `headRefOid` is `HEAD` or an ancestor of it — local commits on top are kept.
- Otherwise run `gh pr checkout <PR>` without asking. It also sets up a fork's remote, and it fast-forwards a local copy of the head branch that is behind `headRefOid`. A local copy that cannot fast-forward, because it holds commits the PR's head lacks, is a stop: report both commits, and never pass `--force`.
- Record the PR, its head branch, and the remote it pushes to; the report names them, so the push goes only there. Completion: `HEAD` is the PR's head branch and contains `headRefOid`.

## Steps

1. **Ledger.** Merge every finding into one ledger: a short id minted here and used in every prompt and in the report, file:line, claim, failure scenario (`n/a` for a finding with no behaviour, such as naming or a convention), severity, sources. Normalise each source's severity to critical/major/minor — P0, blocker, or critical → critical; P1, major, or high → major; P2 and below, minor, nit, or nitpick → minor — and keep the original wording beside it. The same defect reported twice is one entry listing both sources, at the higher normalised severity. Order most-severe first. Completion: every input finding appears in the ledger exactly once.

2. **Partition.** Each finding owns the files its claim cites — or, citing none, the files located for it here. Group findings by owned files, pooling any two that share one. A test file joins the group whose files it covers; one covering several groups' files — a shared integration suite — belongs to none, and a regression test that would land there goes in a new file instead. Plan every new test file's path here, one group each. Completion: every ledger entry sits in exactly one group, and no file, existing or planned, appears in two groups.

3. **Baseline.** Fix the done bar: the checks the repo's `AGENTS.md` / `CLAUDE.md` names, or absent those, the test, lint, and type-check commands its CI config runs, or absent those, the test command its build manifest defines. Finding no check, stop: report that the run needs a check command, and where it looked — success over an empty bar proves nothing. Run the bar on the untouched tree and record each check's result and, for a red check, the individual failures it reports; with a pull request open, add the failures of the completed CI run for the checked-out commit — a run for an older commit, or one still in progress, is not a baseline. Record the files `git status --porcelain` listed before the run, leaving out the handoff file: they carried uncommitted changes before any fix.

4. **Delegate.** Dispatch one subagent per group — in Claude Code a `general-purpose` agent; without subagents, work the groups in turn under the same rules — all groups in one parallel batch, pooling the smallest groups until at most three run at once. A delegate sees neither this conversation nor this skill, so build each prompt from [references/delegate-brief.md](references/delegate-brief.md): fill its assignment with the group's ledger entries verbatim, its owned files including planned ones, and the baseline failures, and paste the rest unchanged — the brief carries the rules (verify, fix red first, stay inside the group, never weaken a documented guarantee, no narration, minimal diffs, table tests for heuristics), the shared-tree constraints, and the return format. A prompt naming ids alone arrives empty. Concurrent delegates share one working tree and one git index, so a sibling's half-made edit can fake a red or mask a defect; dispatch twice: a **verify** batch that writes verdicts and red tests and edits no other file, then a **fix** batch carrying each confirmed entry's verdict, evidence, and red test file:line and output, so neither is repeated.

   A delegate that needs a file outside its group defers the entry. Deferred entries re-partition by step 2's rule, with the wanted files added, and dispatch again in the batch they were deferred from, carrying what they returned. The fix batch starts only once every entry has a verify verdict and none is deferred — a verify deferral still outstanding would otherwise run beside fix edits. A batch that defers every entry it was given is a cycle: pool those entries into one group worked by a single agent whose brief lists its owned files as `unrestricted` — the file set exists to keep concurrent agents apart, and a lone agent has no one to collide with. Completion: every ledger entry has a verdict and none is deferred.

5. **Verify the tree.** Run the done bar. Rerun a new failure once; one that does not reproduce is flaky — report it, do not return it. A failure also present in the baseline is pre-existing: report it, do not return it. A reproducible new failure returns the responsible entry — or entries, where the failure is not attributable to one — to the fix batch with the failing output and the entry's prior fix, so the delegate repairs rather than restarts, and the bar runs again. An entry returned twice without clearing its failure ends `needs-decision`: revert its fix and test, keeping the failing output as evidence. Once the bar holds, the fixes stay in the working tree: this skill never commits or pushes. List the files the fixes changed — those the delegates reported touching and every regression test file they cite — and name the branch. Flag each listed file that step 3 recorded as already changed: its commit carries those earlier changes too. A file changed before the run that no fix touched is not listed. `authoring-pull-requests` commits the listed files by path, never with a blanket add, which sweeps in unrelated work. Completion: every failure on the final tree also appears in the baseline, each check's result is reported, and nothing is committed or pushed.

6. **Report.** Map each ledger entry, with all its sources, to exactly one outcome:
   - `fixed` — the change, plus the regression test's file:line, or `no test — <reason>` (no behaviour to regress, or untestable and why).
   - `refuted` — the evidence.
   - `needs-decision` — the decision the user must make.

   For entries sourced from a review-audit report, give each `fixed` entry's comment URLs, so review-resolve can re-audit and resolve those threads once the fix is pushed; this skill never resolves or replies to threads itself.

   Then list each done-bar check with its result, marking pre-existing and flaky failures. List the files to commit from step 5, the branch, and for a pull request its head branch and remote. Say that nothing was committed or pushed, and name the next step: `authoring-pull-requests` commits those files by path and pushes them, and after the push `review-resolve` resolves the threads the `fixed` entries address. Completion: every ledger entry carries an outcome, and every input finding is traceable to an entry through its sources.
