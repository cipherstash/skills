# Auditing and resolving review threads

Both routes use the [Thread APIs](#thread-apis) below. The rest of this reference covers steps 1 and 2 of [Running the rounds in this session](../SKILL.md#running-the-rounds-in-this-session): what each audit carries for the run, and which of its threads are resolved before any fix (ADR 0024).

## The finding record

Each round's audit is `company-skills:review-audit`, asked for each author's permission, on the pull request's current head. Keep its report as the run's record of every finding. For each distinct claim it gives:

- a stable id, the same on every run, reused from the prior audit for the same claim, or from the claim's oldest source comment and a claim slug when new. The run uses that id in the handoff to `review-fix`, the run report and the summary comment, so a finding can be followed from round to round and from run to run;
- the source links: the URL of every comment that raised the claim. Several comments can raise one claim, and one comment can raise several claims, each with its own id;
- every thread the claim belongs to, or that it has none, as for a claim from a review body or a conversation comment;
- the trust of each source, decided from the author's permission as the audit read it and the rules in [Trusted feedback](../SKILL.md#trusted-feedback);
- the scope: `change` for code the pull request changes, `pre-existing` for a failure that happens at the merge base too;
- the evidence at the audited head, and the audited head as a full sha.

The run report gives each finding's record with its outcome.

## Authors the audit could not read

The audit's fetch reads each author's permission over REST and retries a failed read once. An author it still could not read is listed under **Unverified authors**, and the run retries each of them once more, directly, with `gh api repos/<owner>/<name>/collaborators/<login>/permission`. An author that read gives is judged as usual. One it does not give stays unverified for the rest of the run:

- its findings are never sent to `review-fix` and their threads are never resolved, since trust is not known;
- each stays in the run report and the summary comment as an open item, under its own heading, with the source link. The run report records gh's error. The summary lists the author as unverified, never as "unknown author" or as untrusted;
- the run's result is `partial`, never complete, while any source is unverified;
- the trusted findings go on as usual: one unverified author never stops the run.

## Source comments the run could not read

Step 4 reads each eligible finding's source comment with `gh api` (REST), to carry its text into the assignment. When that read fails, read the comment once more, directly, from the endpoint its URL names: `repos/<owner>/<name>/pulls/comments/<id>` for a review comment, `repos/<owner>/<name>/issues/comments/<id>` for a conversation comment, or `repos/<owner>/<name>/pulls/<number>/reviews/<id>` for a review body. A comment the second read still cannot give is an unreadable source, and its finding is treated like an unverified author's:

- it is never sent to `review-fix` and its threads are never resolved;
- it stays in the run report and the summary comment as an open item, under the unverified heading, with the source link. The run report records gh's error;
- the run's result is `partial`;
- the other findings go on as usual.

The next round's audit reads every comment again, so a comment that reads then is worked as usual.

## Which threads are resolved

Every current audit goes to `company-skills:review-resolve`, the first included, before the round fixes anything. So a thread the pull request had already addressed before the run started is resolved by the first round, with no fix from this run.

Of the threads the audit found addressed, keep a thread only when every claim on it is addressed, every source of each claim is trusted, and each claim's fix counts as fixed:

- a fix this run pushed counts once CI on its commit passed;
- any other fix counts once the checks that cover its code passed on the audited head. A failed check about other code does not hold a thread back: a lint job on another file, or a deploy preview that failed, leaves a supported resolution as it is. A check still running, or failing in the code the claim is about, holds it back until the next audit.

A thread with a claim that is unresolved, refuted, needs a decision, is held back, or has an unverified source stays open whole. A claim with no thread is listed in the run report on its own, as addressed with nothing to resolve.

Write the audit report with only the kept threads as addressed to the round's `resolve-r<round>.md` in the run directory, leaving `audit-r<round>.md` intact. Give `review-resolve` the filtered copy in filtered-report mode. If that report is stale, incomplete, or has no fetch time, resolve nothing and record why. The loop can audit again itself and reapply the trust and CI filters. `review-resolve` checks the audited head before the batch and checks for new replies before resolving each thread. A thread left open for a new reply, such as a reviewer's objection on the same head, stays open for the next audit to read, and the run report names it with the reply's link. Replies to refuted threads are a separate call, as [refutations.md](refutations.md#replying-to-refuted-threads) says.

## Thread APIs

In both routes, review-audit's `scripts/pr_feedback.py` reads thread state with GraphQL by default and records `api: graphql`. Review-resolve's `scripts/resolve_threads.py` calls `resolveReviewThread` with the GraphQL thread node ID. When GitHub refuses GraphQL with `GraphQL is not available`, the helpers use the proxy's REST routes under `repos/<owner>/<name>/pulls/<number>/`. The audit reads comments from `comments` and their threads' resolved state from `ccr/review_threads` and records `api: rest`. The resolver posts to `ccr/comments/<id>/resolve` with the first comment's numeric REST ID. If a proxy route fails, report its error.

The resolver selects its API when it reads the current head. If GraphQL availability changed since the filtered audit, the resolver reports `api_mismatch` and leaves the threads open. The next audit reads the threads using the available API and the loop reapplies its filters. If the run ends first, a separate `review-resolve` run without a report runs a fresh audit.
