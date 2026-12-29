# The audit's sections and next steps

Read this for steps 5 and 6 of review-audit, which write the audit and end it with the next steps.

## Sections

In every section, give all source thread ids for each entry, or say it has no thread. When a thread has several findings, repeat its id on each. Map every entry to exactly one section, most-severe first within each:

- **Unresolved** — id, severity (original wording), scope, path:line at head, the claim in one line, the evidence it still holds, source URLs.
- **Needs decision** — id, scope, the question, and source URLs. For a question with a decision that could not settle it, say what remains unclear.
- **Addressed, can resolve** — id, the evidence (head file:line, and the fixing commit where found), and which of its threads have every associated finding addressed; an entry sourced only from review bodies or conversation comments has no thread and says so. For a question settled by a decision supplied to the run, also give the decision as given and where it came from.
- **Refuted** — id, scope, the evidence, each source thread id, and the id of each thread's first comment; an entry sourced only from review bodies or conversation comments has no thread and says so. Resolving it silently would hide a disagreement, so it stays open for the reviewer.

A confirmed finding with a pending decision stays under **Unresolved**. Include its question, the reason work is paused, and any differing assessments alongside its claim and evidence under the same id. Count it once as unresolved and omit it from fix recommendations while the decision is pending. A question without a confirmed defect stays under **Needs decision** under the existing question rules.

When a trusted answer on GitHub overrode a decision supplied to the run, name both choices in that question's entry, whichever section it is in, with the decision as given and where it came from.

When a pending finding reopens, give the qualifying event with its evidence under the same id.

Give each entry's source authors, with the permission the fetch read for each when it read one.

When the fetch read permissions, end the sections with **Unverified authors**: each login in the JSON's `unverified`, gh's error for it, and the ids of the entries it wrote a source of. Say none when the list is empty. A caller decides trust from these, so never leave an unread author out or report it as having no access.

When a decision supplied to the run matched no posted question, end the sections with **Unmatched decisions**: each such decision as given, where it came from, and why it matched none. Omit it when there are none.

Start with the PR URL, the head commit audited as the full `pr.headRefOid`, not a short sha, and the fetch time as the JSON's `fetchedAt`, labelled "fetched at". Then the tallies from collating.

## Next steps

End with the next steps. Name review-resolve to resolve threads whose findings are all addressed, and to reply to the **Refuted** ones with verified file and line citations where the request asks for replies. Name review-fix for Unresolved entries without a pending decision. Pass the audit as its input. Leave out a step with nothing to act on.
