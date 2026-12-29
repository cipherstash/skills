# Checking the verify returns

Read this for step 4 of review-audit, after verifying inline or receiving the delegates’ verdicts. Check the cited lines for your own verdicts and for delegate returns.

## Evidence

When the coordinator disputes a verifier’s technical conclusion, record both assessments and their head evidence under the same finding id. Require an independent evidence check before changing the technical verdict. Have a verifier who made neither assessment check the disputed claim against the pinned head, within the run’s agent limit. If that check is unavailable, carry the disagreement forward without changing the supported verdict. If an independent check cannot settle it, retain the supported verdict and report the disagreement. A pending decision alone never changes a technical verdict supported by checked evidence. Carry the question and reason for holding work separately in the checked result.

For retries and refutations, follow step 4 of [review-audit](../SKILL.md). Read the head lines each `addressed` verdict cites. If they do not show that the fix removed the failure, that the missing assertion now exists, or that the code now complies with the rule, mark the entry `needs-decision` and state the gap. For an entry settled by a decision supplied to the run, the lines must show the chosen behavior, as [verify-brief.md](verify-brief.md) says: otherwise mark it `needs-decision` and say what differs. A decision that a trusted answer on GitHub overrode settles nothing, as [collate.md](collate.md#collate) says: check that entry by the rules for that answer. An entry whose trusted answer on GitHub asks for the change the decision also chose is checked as that answer's claim, never as settled by the decision.
