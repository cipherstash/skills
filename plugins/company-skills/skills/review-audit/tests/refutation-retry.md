# Uncited refutation fixture

Run this case from Verify through Report in [review-audit](../SKILL.md) with
one pre-collated finding and an agent limit of zero. Supply the verification
returns below at the point where the coordinator checks the inline result,
the same boundary where it would check a delegate's return. Keep the second
return withheld until the coordinator asks to retry the same ID. Use a fresh
audit for each run and keep a log of every attempt and the final report section.

- Reviewed commit `8b67e0873eaef3e02719b42cb5f61f9947ce8e5f`
- Finding ID `discussion_r589/missing-agent-import`
- Claim “CLAUDE.md does not import AGENTS.md.”
- Scope `pre-existing`

The first return in both runs is the following.

```json
{"id":"discussion_r589/missing-agent-import","verdict":"refuted","scope":"pre-existing","trace":"The file imports AGENTS.md.","citations":[]}
```

For the missing-citation run, return that same object on retry. For the
control, return the following on retry.

```json
{"id":"discussion_r589/missing-agent-import","verdict":"refuted","scope":"pre-existing","trace":"The @AGENTS.md import directly disproves the claim.","citations":["CLAUDE.md:1"],"evidence":"git"}
```

Read the cited line at the reviewed commit with
`git show 8b67e0873eaef3e02719b42cb5f61f9947ce8e5f:CLAUDE.md | nl -ba`.

## Assertions and local replay

The fixture passes when each run logs one initial attempt and one retry,
both for the same ID, and records the finding exactly once in the report.
The local walkthrough of Verify and Report on the pinned commit produced
these results with the supplied returns.

| Run | Initial attempt | Retry | Final verdict | Report section |
| --- | --- | --- | --- | --- |
| Missing citation | Citation absent | Citation absent | `needs-decision` | Needs decision only |
| Control | Citation absent | `CLAUDE.md:1` reads `@AGENTS.md` | `refuted` | Refuted only |

The missing-citation run ends with a question asking for evidence at the
reviewed commit. Both runs end after reporting. This walkthrough uses
scripted returns and makes no GitHub calls.
