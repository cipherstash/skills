---
name: review-fix
description: Verifies and fixes code review findings, each confirmed defect fixed red first with a regression test where one can be written. Use when asked to fix or work through findings from this session's review, from a PR's unresolved review feedback (audited with review-audit), or handed over by review agents, in the conversation or a handoff file. Leaves verified fixes in the working tree, for authoring-pull-requests to commit and push. Does not perform the review, commit or push, reply to or resolve PR threads (review-resolve), or audit a PR's existing feedback (review-audit).
argument-hint: "[PR number, or path to a handoff file]"
---

<!-- Generated from templates/skills/review-fix/SKILL.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# review-fix

Load the using-github skill for its GitHub rules before working with a pull request or GitHub issue.

Turn code review findings into verified fixes. A finding is a claim, not a fact: every one earns a **verdict** backed by evidence before any code changes, and a confirmed behavioural defect goes **red first** — a regression test that fails on the current code — so the test outlives the fix.

## Inputs

Every source of findings present, merged:

- **A code review** run earlier in this conversation.
- **A review-audit report**, in this conversation or in a handoff file whose path is the argument: take its **Unresolved** entries without a pending decision as findings, each sourced by its comment URLs and carrying the audit's evidence into the verify batch. Report each paused **Unresolved** entry as `needs-decision` for this fix run, with its id, sources, question and pause reason. Keep its technical verdict unresolved in the audit and leave it out of the fix ledger, including when another input repeats that finding. A supplied answer to its question goes through a fresh audit before the finding becomes eligible. Carry its **Needs decision** entries straight to `needs-decision` with the audit's question, unless the user has since answered it. Skip **Addressed** and **Refuted** entries — the audit has already settled them.
- **Findings handed over** by the user or by parallel review agents in the conversation.
- **A handoff file** whose path is the skill's argument. This skill reads a JSON array of finding objects, each with `id`, `severity`, `location` (file:line), `claim`, and `evidence`, and optionally `trigger` (the failure scenario), `fix`, and `source`. That is the shape implement-tickets writes. It also reads an assignment, a JSON object that [An assignment](#an-assignment) describes, and a Markdown file that gives the same fields for each finding, such as a saved review or review-audit report. Read the file in full before step 1. A path that does not exist or cannot be read is a stop that names the path.

Keep the skill's arguments short: a PR number or a handoff file's path. Arguments load into the prompt with this skill, so a findings list pasted there can overflow the prompt and truncate the skill. Findings already in the conversation need no arguments; write a long list to a handoff file and pass its path.

Asked to fix a pull request's review feedback with no review-audit report for it in this conversation, run review-audit on that PR first — it changes nothing on the PR — and take its report as above. With no source at all, stop: take no action, and report that the run needs findings, from a review in this conversation, a review-audit report, or a handoff file's path. Producing findings is a review's job, not this skill's.

Merge all supplied sources first. If the merged inputs contain no findings to verify, stop and report any Needs decision entries with their questions. An empty JSON array or an audit containing only settled findings needs no checkout or checks.

For a run with findings to verify, record existing edits with `git status --porcelain`, leaving out the handoff file named as the argument: it is the run's input, not a change to commit. Any other line is a file that already carries uncommitted changes. A review of the working tree, such as `/code-review` with no target, finds problems in exactly those files, so they do not stop the run; step 3 records them as the baseline. Never stash, reset, or switch branches over existing work.

Findings about a pull request — a review-audit report, or a review of a PR — are fixed only in a checkout of that PR. review-audit verifies in a temporary worktree it removes, so the user's tree may be on any branch; establish the checkout before step 1:

A full PR URL selects its host and repository. For a named repository and PR number, construct the full PR URL using the supplied host (default `github.com`). For a bare number alone, the shared PR scripts resolve `origin` from the person's clone, never from a skill's directory. Outside that clone, supply the full PR URL.

- Read the PR's current head branch, commit and repository from GitHub. The expected local branch is the head branch for a same-repository PR and `fork-pr/<number>` for a fork.
- To reuse the current checkout, keep the handoff file outside the worktree or in an ignored directory under `.scratch/`. On the expected branch at the head commit, check `git status --porcelain --untracked-files=all` so a handoff inside an untracked directory appears by name. If the handoff appears in the status output, stop before checkout and report its path and where to put it for a retry. Leave the file in place.
- If `git branch --show-current` names that branch, `git rev-parse HEAD` matches the head commit and `git status --porcelain` is empty, run `python3 <skill dir>/../using-github/scripts/checkout.py change <PR> --path "$(git rev-parse --show-toplevel)"`. The helper verifies the checkout again. Keep the existing worktree and branch.
- Otherwise choose a new path outside the working tree and run `python3 <skill dir>/../using-github/scripts/checkout.py change <PR> --path <new worktree>`. Never switch branches or clean the current checkout to make it match. If either command refuses, report the diagnostic and stop before editing.
- Work only in the returned worktree. Record its path, `head`, local `branch`, `pushRemote`, and `pushBranch`. Leave the worktree with the fixes for authoring-pull-requests, which commits and pushes the listed files to that remote and branch.

An assignment from a caller, below, replaces these checkout steps.

## An assignment

Read the caller’s assignment file in the worktree it prepared. The argument is the file’s path.

The assignment is a JSON object with these fields:

- `pr`, `headBranch`, `remote`, `sha` identify the PR, its head branch, the remote that owns that branch (including a fork), and the full audited commit.
- `ids` lists the eligible stable finding IDs. `findings` gives one entry per ID with `id`, `severity`, `location`, `claim`, `evidence` and `source`. For a comment, use the original trusted comment text and links. For a CI finding, cite the failing check on the audited commit.
- `checks` selects `ci` or `local`. The loop sends `ci` unless it established that no CI applies. With `ci`, `baselineCi` records observed results for `sha`, including pending or missing results. Older assignments without `checks` use `local`.
- `agents`, when supplied, is a positive whole number covering the fix lead and its delegates. Stop and name an invalid budget. The lead may start at most `agents` minus one delegates, up to three.

The result identifies the assigned PR, head branch, remote and audited SHA. Give every assigned id exactly one outcome with its evidence: `fixed`, `refuted`, `needs-decision` or `blocked`. For a decision, state the guarantee or question to settle. For a fix that differs from the suggestion, explain why. Mark a refutation checked only by its author `provisional`. List the changed paths to commit and the check results for this tree. Leave the fixes in the worktree for the publisher.

Compare `git rev-parse --verify HEAD` in the target worktree with the assignment’s `sha`. On mismatch stop before editing and report both commits.
Keep the caller’s checkout, on a branch or detached at the assigned commit. Stop and name any uncommitted changes other than the handoff file. An id in `ids` with no entry in `findings` ends `blocked`, naming the missing entry.

This session is the fix lead for the assignment: it makes the ledger, chooses who works each group, collects their results, checks their refutations, and runs the done bar on the combined tree. One assignment covers a whole round, so the caller starts no other fixer beside it.

With an assignment, the fix lead works directly when `agents` is 1 or the findings form a single group. It verifies and fixes each group in turn. Its check of its own refutations is then not independent, so each `refuted` outcome is marked `provisional`, and the caller has it checked by an agent that did not verify it, once this run has returned and freed its slot.

## Steps

1. **Ledger.** Merge every finding into one ledger, as the Ledger section of [references/ledger.md](references/ledger.md#ledger) says. Completion: every input finding appears in the ledger exactly once.

2. **Partition.** Group the ledger's findings by the files they own, as the Partition section of [references/ledger.md](references/ledger.md#partition) says. Completion: every ledger entry sits in exactly one group, and no file, existing or planned, appears in two groups.

3. **Baseline.** Establish the baseline from current-head CI and any targeted pre-fix checks needed, as the Baseline section of [references/checks.md](references/checks.md#baseline) says, preparing a new worktree first as its [A new worktree](references/checks.md#a-new-worktree) section says. Record the files `git status --porcelain` listed before the run, leaving out the handoff file: they carried uncommitted changes before any fix.

4. **Delegate.** With an assignment and a single group, work it directly under the delegate brief below. Verify every entry and write the red tests before implementing any fix. Check the evidence for each refutation and mark surviving refutations provisional for independent review by the caller after the lead returns. Otherwise dispatch one subagent per group — in Claude Code a `general-purpose` agent; without subagents, work the groups in turn under the same rules — all groups in one parallel batch, pooling the smallest groups until at most three run at once, or fewer when an assignment's `agents` budget allows fewer. A delegate sees neither this conversation nor this skill, so build each prompt from [references/delegate-brief.md](references/delegate-brief.md): fill its assignment with the group's ledger entries verbatim, its owned files including planned ones, and the selected check policy and baseline failures, and paste the rest unchanged — the brief carries the rules (verify, fix red first, stay inside the group, never weaken a documented guarantee, no narration, minimal diffs, table tests for heuristics), the shared-tree constraints, and the return format. A prompt naming ids alone arrives empty. Concurrent delegates share one working tree and one git index, so a sibling's half-made edit can fake a red or mask a defect; dispatch twice: a **verify** batch that writes verdicts and red tests and edits no other file, then a **fix** batch carrying each confirmed entry's verdict and evidence. Include the red test file:line and output for a behavioural regression or the missing assertion for a test gap. Choose a resumed or fresh worker as [Assigning the fix batch](references/worker-reuse.md) describes.

   A delegate that needs a file outside its group defers the entry. Deferred entries re-partition by step 2's rule, with the wanted files added, and dispatch again in the batch they were deferred from, carrying what they returned. The fix batch starts only once every entry has a verify verdict and none is deferred — a verify deferral still outstanding would otherwise run beside fix edits. A batch that defers every entry it was given is a cycle: pool those entries into one group worked by a single agent whose brief lists its owned files as `unrestricted` — the file set exists to keep concurrent agents apart, and a lone agent has no one to collide with.

   An entry missing from a delegate's return goes back to it once, in the same batch. Still missing, it ends `blocked`, naming the delegate that dropped it.

   Once every entry has a verify verdict and none is deferred, and before the fix batch starts, check every refuted finding as [references/refuted-check.md](references/refuted-check.md) says: a delegate's word alone does not settle that a finding is wrong. When the lead verifies the entries itself (without subagents, or with a one-slot or single-group assignment), it checks its own refutations and reports that the check was not independent. Completion: every ledger entry has a verdict, none is deferred, and every `refuted` verdict carries checked evidence.

5. **Verify the tree.** Verify the selected checks and sort their failures as the A later run section of [references/checks.md](references/checks.md#a-later-run) says. A reproducible new failure returns the responsible entry — or entries, where the failure is not attributable to one — to the fix batch with the failing output and the entry's prior fix, so the delegate repairs rather than restarts, and the bar runs again. An entry returned twice without clearing its failure ends `needs-decision`: revert its fix and test, keeping the failing output as evidence. Make the changes the delegates named that the repository's instructions require alongside a fix, such as a changeset, and repeat the affected checks. Once the bar holds, the fixes stay in the working tree: this skill never commits or pushes. List the files the fixes changed — those the delegates reported touching, every regression test file they cite, and the files of those required changes — and name the branch. Flag each listed file that step 3 recorded as already changed: its commit carries those earlier changes too. A file changed before the run that no fix touched is not listed. `authoring-pull-requests` commits the listed files by path, never with a blanket add, which sweeps in unrelated work. Completion: every failure on the final tree also appears in the baseline, each check's result is reported, and nothing is committed or pushed.

6. **Report.** Map each ledger entry, with all its sources, to exactly one outcome:
   - `fixed` — the change, plus the regression test's file:line (include the passing result for a test gap), or `no test — <reason>` (no behaviour to regress, or untestable and why).
   - `refuted` — a refuted finding: the head file:line evidence step 4 checked.
   - `needs-decision` — the decision the user must make.
   - `blocked` — what stopped the work, such as an id with no finding or a delegate that dropped the entry twice, and what would let it go on.

   For an assignment, return the [assignment result](#an-assignment) under the caller’s original IDs.

   For entries sourced from a review-audit report, give each `fixed` entry's comment URLs, so review-resolve can re-audit and resolve those threads once the fix is pushed; this skill never resolves or replies to threads itself.

   Without subagents, or with a one-slot or single-group assignment, say that the check of refuted findings in step 4 was not independent: the session that refuted them also checked them. Mark each such `refuted` outcome `provisional`.

   Then list each done-bar check with its result, marking pre-existing and flaky failures. List the files to commit from step 5, the branch, and for a pull request its head branch and remote. Say that nothing was committed or pushed, and name the next step: `authoring-pull-requests` commits those files by path and pushes them, and once CI on the pushed fixes has passed, an audit of the pushed head finds the threads the `fixed` entries address and `review-resolve` resolves them. Completion: every ledger entry carries an outcome, every assigned id has one, and every input finding is traceable to an entry through its sources.
