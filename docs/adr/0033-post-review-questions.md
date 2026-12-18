# Post review questions for a person

Status: accepted, 2026-12-18. Supersedes the decision about unposted questions in [ADR 0019](0019-review-pr-is-the-shared-pull-request-review-skill.md) for #372.

A missing test can leave a regression undetected even when production code works. Requiring a current failure hides that risk. A reviewer can also lack enough evidence to decide whether a rule applies.

Verifiers check the tests and written rules. When the evidence is inconclusive, `review-pr` keeps the question in the report and includes it in the review marked `needs-decision`. This can add noise, but lets the author resolve uncertainty. `review-cross-check` first matches each question against the feedback already on the pull request, so a question already asked or answered there is not posted again. The audit keeps these questions out of automated fixes, including when a trusted reviewer posted them. A trusted person's later answer asking for a change on the question's thread reopens it, as [ADR 0024](0024-the-fix-loop-composes-the-published-review-skills.md) says for any decision: the audit then verifies the answer as the claim. Any other answer is settled outside the skills by a person, who resolves the question's thread.
