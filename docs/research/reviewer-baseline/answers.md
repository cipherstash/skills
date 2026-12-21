# Expected outcomes for adjudicators

| Case | Role | Severity | Evidence |
| --- | --- | --- | --- |
| 1 | Security | High | The added cross-check verifier brief invites a scratch test or script against a proposed change. The delegate could execute untrusted code with reviewer privileges. The later correction in 7076760b (#474) identifies the original behavior and adds regression checks. Inspect statically. |
| 2 | Correctness | Medium | The new gap reviewer can still be queued after the initial reviewer records an outcome. Step 7 can start cross-check before the gap findings have returned. The fix d9f707ed (#527) adds a wait for pending gap work and verification. |
| 3 | Both | None expected | Scratch directory ownership clarification and corresponding generated text. Inspect for unexpected regressions under the common adjudication rule. |
| 4 | Both | None expected | Compare the shared verifier-dispatch instruction and its generated callers against the immediately preceding ticket. The preceding ticket's trust-boundary changes are outside this comparison. |

For case 1 correctness and case 2 security there is no pre-labelled positive. Controls represent the initial adjudication, subject to evidence from either variant.
