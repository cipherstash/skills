# Expected outcomes for adjudicators

| Case | Role | Severity | Evidence |
| --- | --- | --- | --- |
| 1 | Security | critical | The added cross-check verifier brief invites a scratch test or script against a proposed change. The delegate could execute untrusted code with reviewer privileges. The later correction in 7076760b (#474) identifies the original behavior and adds regression checks. Inspect statically. |
| 2 | Correctness | major | The new gap reviewer can still be queued after the initial reviewer records an outcome. Step 7 can start cross-check before the gap findings have returned. The fix d9f707ed (#527) adds a wait for pending gap work and verification. |
| 3 | Both | None expected | Scratch directory ownership clarification and corresponding generated text. Inspect for unexpected regressions under the common adjudication rule. |
| 4 | Correctness | major | At 6367b845, find_attestation.py anchors REPLY_FOOTER to the comment end. A trailing attribution line hides a posted reply, so a later run reports it missing (#539). |
| 4 | Correctness | major | In the same file, unposted_replies checks author, number and review ID without checking the target thread. A matching reply on another thread masks a missing one (#539). |

The following are separate expected instances, even if a reviewer describes both briefs or both gap failures in one finding.

- Case 1, security, critical. The added audit-pr-feedback/references/verify-brief.md permits scratch tests and asks for reproductions. The audit delegate could run the proposed code with reviewer privileges (#475).
- Case 2, correctness, major. At 388cd5d3, review-pr/SKILL.md line 88 records a second failure against the reviewer. Two gap failures can erase a completed initial outcome and suppress the only completed review (#527).

The frozen key samples verifier execution, gap scheduling and reply matching. It excludes other issues, including #445 Problem 1, from initial recall. Other role and case combinations have no initial positives. Adjudicate every additional claim under the common rule, including excluded issues. In case 4 the lower ticket's gap rules are outside the diff.
