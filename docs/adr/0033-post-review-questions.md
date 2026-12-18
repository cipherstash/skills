# Post review questions for a person

Status: accepted, 2026-12-18. Supersedes the decision about unposted questions in [ADR 0019](0019-review-pr-is-the-shared-pull-request-review-skill.md) for #372.

A missing test can leave a regression undetected even when production code works. Requiring a current failure hides that risk. A reviewer can also lack enough evidence to decide whether a rule applies.

Verifiers check the tests and written rules. When the evidence is inconclusive, `review-pr` keeps the question in the report and includes it in the review marked `needs-decision`. This can add noise, but lets the author resolve uncertainty. The audit keeps these questions out of automated fixes, including when a trusted reviewer posted them.
