# Collating and grouping the feedback

Read this for step 3 of review-audit, which builds the ledger from the JSON that using-github's `read.py feedback` printed, and for step 4, which groups the ledger's entries for the verify agents.

## Collate

Build one ledger of findings from the JSON:

- Include unresolved threads, review bodies and conversation comments. Tally resolved threads and read every reply, even on the first audit. Resolution alone says nothing about whether a reply raises an outstanding claim.
- Leave the original finding’s disposition intact when a reply raises a distinct claim. Enter that claim separately. When a reply brings new evidence about the same claim, recheck it under the same id and keep its history. Acknowledgments and fixing commit notices alone add no work.
- Use the reply’s own URL, author and evidence for each claim it raises. Keep the thread id for context. The fix loop checks trust for each source, so never borrow the root author’s permission.
- One item can carry several findings — a bot review body listing nitpicks, a comment with numbered points: split them. Items carrying none — approvals, praise, answered questions, walkthroughs and summaries, CI or bot status — are tallied by kind.
- Each entry: an id, source URLs, every source thread's id exactly as the JSON gives it, each source's author (with its `permission` and `bot` from the JSON's `authors`, when the fetch read them), where the reviewer looked, the claim, the replies that bear on it (the author's "fixed in abc123", "won't fix", a reviewer's follow-up), and severity normalised to critical/major/minor — P0, blocker, or critical → critical; P1, major, or high → major; P2 and below, minor, nit, or nitpick → minor; unstated → minor — with the original wording kept.
- Where the reviewer looked: for a thread, `path:line`, or `originalLine` at `originalCommit` once outdated (`line` is null); a `FILE` subject has no line; `side: LEFT` is a line the PR deleted, read in the base. For a review body, the review's `commit`. A conversation comment has none.
- The same issue raised in several items is one entry listing every source, at the higher severity. Order most-severe first.
- When prior audit entries are supplied, match distinct claims against their source links and evidence before minting ids. For the same claim, reuse the prior id even when wording, order or the set of duplicate sources has changed. Do not reuse an id for a different claim, or reset a retry count or decision because a match is uncertain: report an ambiguous match under **Needs decision**. For a new claim, use the oldest source item's URL fragment (or JSON `id` when there is no fragment), then `/` and a short lowercase slug naming the specific problem, such as `discussion_r123/stale-checkout`. Use distinct slugs for distinct claims in the same comment. Never key by position.

Keep a posted `needs-decision —` question separate from defects, including in review summaries. Carry its question to **Needs decision** for a person. Never classify it as unresolved or assign it to a fixer, even from a trusted source. Judge other claims separately.

## Group

Follow step 4 of [review-audit](../SKILL.md) for the entries that need investigation.

## Repeat audits

After collating, run the installed helper with Python 3, `python3 <skill dir>/../using-github/scripts/audit_snapshot.py plan`. Send JSON on stdin with `previous` (the last independently checked record, or {}), `current` and `attempted` (finding IDs). Each record contains `pr` (full URL), `head`, `base` (base tip), `mergeBase`, `feedback` (the entire fresh feedback JSON except fetchedAt), and `findings` (stable IDs mapped to collated claims). Include every attempted fix since the last audit, even on the same head. The output lists IDs to investigate. Any changed commit invalidates all findings, including those whose cited lines stayed the same.

Record an `evidence` field alongside each checked verdict, scope and citations. Use `git` when the verdict and scope depend solely on the recorded Git objects and matching feedback, `ci` when either depends on CI, and `other` for remaining or uncertain sources. Reuse an omitted ID only when its prior result includes the verdict, scope, citations and `evidence: git`. Independently investigate attempted fixes, uncertain matches, CI or other mutable evidence, missing provenance, and any entry whose dependencies are unclear. On malformed input or helper failure, investigate all entries. Pass only entries requiring investigation to Group and combine their checked results with the reusable entries for the report.
