# The audit's sections and next steps

Read this for steps 5 and 6 of review-audit, which write the audit and end it with the next steps.

## Sections

In every section, give all source thread ids for each entry, or say it has no thread. When a thread has several findings, repeat its id on each. Map every entry to exactly one section, most-severe first within each:

- **Unresolved** — id, severity (original wording), path:line at head, the claim in one line, the evidence it still holds, source URLs.
- **Needs decision** — the question, and source URLs.
- **Addressed, can resolve** — id, the evidence (head file:line, and the fixing commit where found), and which of its threads have every associated finding addressed; an entry sourced only from review bodies or conversation comments has no thread and says so.
- **Refuted** — the evidence, each source thread id, and the id of each thread's first comment; an entry sourced only from review bodies or conversation comments has no thread and says so. Resolving it silently would hide a disagreement, so it stays open until someone replies with the evidence.

Start with the PR URL, the head commit audited as the full `pr.headRefOid`, not a short sha, and the JSON's `api`, since the thread ids depend on it. Then the tallies from collating.

## Next steps

End with the next steps. Name review-resolve to resolve threads whose findings are all addressed, and to reply to the **Refuted** ones with their evidence where the request asks for replies. Name review-fix to fix the **Unresolved** entries; it takes this audit as its input. Leave out a step with nothing to act on.
