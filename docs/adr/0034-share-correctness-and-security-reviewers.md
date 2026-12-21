# Share correctness and security reviewers across hosts

Status: accepted, 2026-12-21. Supersedes the correctness and security assignments in [ADR 0019](0019-review-pr-is-the-shared-pull-request-review-skill.md#who-reviews) for #565.

Claude Code and Codex previously used different built-in reviewers for the same pull request. Both hosts now assign correctness to `company-skills:review-correctness` and security to `company-skills:review-security`, so each reviewer follows the same instructions on either host. If a selected skill cannot load, the coordinator records the failed assignment and its reason in the review limits.
