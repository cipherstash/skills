# Shared reviewer release decision

**Hold release.** The matched comparison has 48 planned pairs and no measured pairs. Neither host has demonstrated discovery and invocation of both integrated skills in this comparison. No release version has been assigned.

| Host | Role | Baseline complete | Candidate complete | Verified pairs |
| --- | --- | ---: | ---: | ---: |
| Claude Code | Correctness | 0/12 | 0/12 | 0/12 |
| Claude Code | Security | 0/12 | 0/12 | 0/12 |
| Codex | Correctness | 0/12 | 0/12 | 0/12 |
| Codex | Security | 0/12 | 0/12 | 0/12 |

All 96 observations are unattempted. Failed and unverified attempts both total zero. Recall, precision, serious misses, duplicates, cost and elapsed time are unavailable for every cell. There are no observed misses or false positives to adjudicate.

## Reproduce the comparison

Use the [frozen protocol and case manifest](https://github.com/cipherstash/skills/tree/1b4566a4634f9c8a6e582060cc76502748bbccf5/docs/research/reviewer-baseline). Pin the baseline plugin at d2d7bc98. Record the full integrated candidate commit after stacking, and install that same revision in fresh profiles on both hosts. Confirm each host lists both skills and that review-pr dispatches each one from its assigned checkout. Save the revision, invocation, reported base and head, and completion evidence with each observation.

Run all four cases three times for each role, host and variant. Pair observations by case, role, host and repeat. Apply the frozen adjudication and scoring rules. Record any instruction fix with its commit, original result and rerun result. Reconsider release only after all pairs are verified, both hosts pass invocation checks and every quality threshold passes. Rollback if subsequently released by reinstalling the recorded previous release on both hosts and confirming review-pr dispatches its previous reviewers.
