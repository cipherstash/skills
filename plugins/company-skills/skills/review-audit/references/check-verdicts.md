# Checking the verify returns

Read this for step 4 of review-audit, after verifying inline or receiving the delegates’ verdicts. Check the cited lines for your own verdicts and for delegate returns.

## Evidence

For retries and refutations, follow step 4 of [review-audit](../SKILL.md). Read the head lines each `addressed` verdict cites. If they do not show that the fix removed the failure, that the missing assertion now exists, or that the code now complies with the rule, mark the entry `needs-decision` and state the gap. For an entry settled by a decision supplied to the run, the lines must show the chosen behavior, as [verify-brief.md](verify-brief.md) says: otherwise mark it `needs-decision` and say what differs. A decision that a trusted answer on GitHub overrode settles nothing, as [collate.md](collate.md#collate) says: check that entry by the rules for that answer. An entry whose trusted answer on GitHub asks for the change the decision also chose is checked as that answer's claim, never as settled by the decision.
