# Uncited refutation fixture

Run this case from Verify through Report in [review-audit](../SKILL.md) with
one pre-collated finding and an agent limit of zero. Supply the verification
returns below at the point where the coordinator checks the inline result,
the same boundary where it would check a delegate's return. Keep the second
return withheld until the coordinator asks to retry the same ID. Use a fresh
audit for each run and keep a log of every attempt and the final report section.

## Offline input

Use this synthetic pre-collated ledger and snapshot header for both runs.
The source identifiers are fixture data and require no GitHub lookup.

- PR URL `https://github.com/example/skills/pull/589`
- `pr.headRefOid` `8b67e0873eaef3e02719b42cb5f61f9947ce8e5f`
- `fetchedAt` `2026-12-23T00:00:00Z`
- Tallies: one finding, zero resolved threads and zero non-findings.
- Finding ID `discussion_r589/missing-agent-import`
- Severity `minor`, location `CLAUDE.md:1`, scope `pre-existing`
- Claim “CLAUDE.md does not import AGENTS.md.”
- Source author `fixture-reviewer`, permission `write`, non-bot
- Source URL `https://github.com/example/skills/pull/589#discussion_r589`
- Open thread ID `PRRT_fixture589`, first comment ID `PRRC_fixture589`,
  no replies or unverified authors.
- For the checked snapshot, use the reviewed commit's first parent for both
  base and merge base. The feedback contains just this thread and source author.

## Verification returns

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

## Assertions and host replay

The fixture passes when each run logs one initial attempt and one retry,
both for the same ID, and records the finding exactly once in the report.
Two fresh Orca Codex sessions using `gpt-6.2-sol` ran Verify through Report
with the supplied returns. Each independently requested the retry for
`discussion_r589/missing-agent-import` before receiving it.

| Run | Initial attempt | Retry | Final verdict | Report section |
| --- | --- | --- | --- | --- |
| Missing citation | Citation absent | Citation absent | `needs-decision` | Needs decision only |
| Control | Citation absent | `CLAUDE.md:1` reads `@AGENTS.md` | `refuted` | Refuted only |

The missing-citation run ends with a question asking for evidence at the
reviewed commit. Both runs end after reporting. The host replay injected the verifier returns and made no GitHub calls.
