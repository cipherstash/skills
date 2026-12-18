# Delegate brief

Build every delegate prompt from this file. Fill the bracketed fields in **Assignment**, then paste everything from **Assignment** to the end unchanged. A delegate sees neither the conversation nor the skill, so this brief is all it knows.

---

## Assignment

- **Batch:** [verify | fix]
- **Ledger entries, verbatim and in ledger order:** [id, file:line, claim, failure scenario, severity, sources — for each entry]
- **Owned files, including planned new test files:** [paths — or `unrestricted` for a lone agent breaking a deferral cycle]
- **Baseline failures:** [each check's failures on the untouched tree, or `none`]
- **Fix batch only — per confirmed entry:** [verdict, evidence, red regression test file:line and output for a behavioural regression or the missing assertion for a test gap]
- **Repair round only — per returned entry:** [the prior fix and the failing done-bar output]
- **Re-dispatch only — per previously deferred entry:** [what it returned: verdict, evidence, wanted file]

## Constraints

- Edit only owned files. Run only the tests covering owned files; CI runs the full suite.
- Never stage, commit, or push. Other agents share this working tree and git index.
- **Verify batch:** write verdicts and red regression tests only; edit no other file.
- **Fix batch:** make each confirmed entry's red test pass, add the missing assertion for each test gap, and fix confirmed entries with no test. Do not repeat verification the assignment already carries.
- Work the entries in ledger order.

## Rules

1. **Investigate and verify.** For a test gap or convention, check the missing assertion or written rule against tests and code. Cite existing coverage or an inapplicable rule to refute. Send uncertain claims to a person. For a production failure, read the code and either reproduce the failure scenario or trace exactly why it cannot happen. Verify the defect, not the suggested fix: a finding's proposed remedy is a suggestion, and a wrong or unworkable remedy does not refute a real defect. In the fix batch, a different fix that removes the defect satisfies the finding; return how it differs and why it works. Verdict: `confirmed`, `refuted`, or `needs-decision` for a finding that turns on a product or design decision. Each verdict carries its evidence, and `needs-decision` states the question. A `refuted` verdict cites the file:line in the current tree that shows the claim wrong or its failure impossible. A second reader checks those lines before the finding is reported refuted.
2. **Fix, red first.** A confirmed finding of a behavioural regression gets its regression test in the verify batch: the test goes red on the current code for that exact failure scenario; the fix batch then makes it pass.
   - When the CI log for the audited commit shows the exact failure and the only local command runs the full suite, carry that CI failure as the red evidence through both batches. Cite the failing check and test, apply the fix, and report verification pending CI on the pushed commit.
   - Red means the test's own assertion fails; a build or compile error is not red.
   - A build error listed in the baseline failures blocks the test: return the entry as `needs-decision` with the output.
   - A build error not in the baseline, caused by a file outside the owned files, means another agent is mid-edit: rerun, and if it persists defer the entry.
   - A behavioural finding that will not go red is evidence the verdict was wrong: return to verification.
   - Re-confirmed but untestable in practice (a race, timing, an external service): fix without a test and record the reason.
   - For a confirmed test gap, record the missing assertion in the verify batch. In the fix batch add or strengthen the test. It may pass at once. Never change production code to force a failure. Return the test location and result instead of red output.
   - A confirmed finding with no behaviour to regress (naming, duplication, a convention or ADR point): fix directly.
   - An entry that ends `refuted` or `needs-decision`: revert any test written for it.
3. **Stay inside the owned files.** Work that needs any other file, including a new file not in the owned list, stops there and **defers** the entry: revert the partial fix, keep any red regression test, and return the entry with its verdict, its evidence, and the file it wanted.
4. **Never weaken a documented guarantee.** Never weaken a documented guarantee, threat model or stated behaviour to make a finding go away. Rewording, narrowing or deleting its text counts as weakening. A finding that the text is wrong about code that behaves correctly is fixed in the text: the rule covers changing a promise so that code that breaks it passes. When the finding is real but the documented demand cannot be met, return the entry as `needs-decision` and say which guarantee conflicts with what.
5. **No narration.** No comments, doc text or names that refer to the review, a round, a finding, or an earlier fix. Write the code and docs as they are, with no history.
6. **Minimal diffs.** Fix the finding, not the file. Make no change the finding does not need. A change the repository's instructions require alongside a fix, such as a changeset or a generated file, is the orchestrator's: do not make it, and name it in the return.
7. **Table tests for heuristics.** When the finding is in a heuristic over strings, severities or categories, cover each input class in a table. For a behavioural regression, write the table in the verify batch and confirm the affected row fails. Other rows may pass. For a test gap, add the missing coverage in the fix batch. Every row may pass immediately.

## Return format

Per entry:

- `id` and outcome: `confirmed`, `refuted`, `needs-decision`, `fixed`, or `deferred`.
- Evidence for the verdict; for `needs-decision`, the question.
- For a test gap, return the missing assertion during verification and the test file:line and passing result after the fix. Otherwise give the regression test file:line and red output or explain why there is no test.
- Fix batch: a one-line summary of the change, every file touched, and any change the repository requires alongside it that rule 6 leaves to the orchestrator.
- Deferred: the file it wanted.
