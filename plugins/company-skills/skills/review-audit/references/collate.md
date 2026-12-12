# Collating and grouping the feedback

Read this for step 3 of review-audit, which builds the ledger from the JSON that `scripts/pr_feedback.py` printed, and for step 4, which groups the ledger's entries for the verify agents.

## Collate

Build one ledger of findings from the JSON:

- In scope: unresolved threads, review bodies, conversation comments. A thread whose `resolved` is null had no resolution reported (the REST fallback); audit it as unresolved. Tally, without entering, resolved threads and minimized comments.
- One item can carry several findings — a bot review body listing nitpicks, a comment with numbered points: split them. Items carrying none — approvals, praise, answered questions, walkthroughs and summaries, CI or bot status — are tallied by kind.
- Each entry: an id, source URLs, every source thread's id exactly as the JSON gives it, each source's author (with its `permission` and `bot` from the JSON's `authors`, when the fetch read them), where the reviewer looked, the claim, the replies that bear on it (the author's "fixed in abc123", "won't fix", a reviewer's follow-up), and severity normalised to critical/major/minor — P0, blocker, or critical → critical; P1, major, or high → major; P2 and below, minor, nit, or nitpick → minor; unstated → minor — with the original wording kept.
- Where the reviewer looked: for a thread, `path:line`, or `originalLine` at `originalCommit` once outdated (`line` is null); a `FILE` subject has no line; `side: LEFT` is a line the PR deleted, read in the base. For a review body, the review's `commit`. A conversation comment has none.
- A `truncated` thread has more replies than fetched; page them from `gh api --paginate repos/<owner>/<name>/pulls/<number>/comments` by `in_reply_to_id` before summarising, since a "fixed in …" reply may be among them.
- The same issue raised in several items is one entry listing every source, at the higher severity. Order most-severe first.
- When prior audit entries are supplied, match distinct claims against their source links and evidence before minting ids. For the same claim, reuse the prior id even when wording, order or the set of duplicate sources has changed. Do not reuse an id for a different claim, or reset a retry count or decision because a match is uncertain: report an ambiguous match under **Needs decision**. For a new claim, use the oldest source item's URL fragment (or JSON `id` when there is no fragment), then `/` and a short lowercase slug naming the specific problem, such as `discussion_r123/stale-checkout`. Use distinct slugs for distinct claims in the same comment. Never key by position.

## Group

Group entries by the files they cite — an entry citing several by its first — pooling the smallest groups, and entries citing no file into the smallest, until there are at most three.
