# Collating the feedback

Read this for step 3 of review-audit, which builds the ledger from the JSON that using-github's `read.py feedback` printed, and for Repeat audits, which step 4 applies when prior records are available.

## Collate

Build one ledger of findings from the JSON:

- Include unresolved threads, review bodies and conversation comments. Tally resolved threads and read every reply, even on the first audit. Resolution alone says nothing about whether a reply raises an outstanding claim.
- Leave the original finding’s disposition intact when a reply raises a distinct claim. Enter that claim separately. When a reply brings new evidence about the same claim and a prior audit entry holds that claim, recheck it under that entry’s id and keep its history. When no prior audit entry holds that claim, such as on a first audit, enter it as a new claim. Source it from the reply, never from the resolved root, and mint its id by the new-claim rule below, so a reply that is its only source gives the reply’s URL fragment. Keep the resolved root closed. Acknowledgments and fixing commit notices alone add no work.
- Use the reply’s own URL, author and evidence for each claim it raises. Keep the thread id for context. The fix loop checks trust for each source, so never borrow the root author’s permission.
- One item can carry several findings — a bot review body listing nitpicks, a comment with numbered points: split them. Items carrying none — approvals, praise, answered questions, walkthroughs and summaries, CI or bot status — are tallied by kind.
- Each entry: an id, source URLs, every source thread's id exactly as the JSON gives it, each source's author (with its `permission` and `bot` from the JSON's `authors`, when the fetch read them), where the reviewer looked, the claim, the replies that bear on it (the author's "fixed in abc123", "won't fix", a reviewer's follow-up), and severity normalised to critical/major/minor — P0, blocker, or critical → critical; P1, major, or high → major; P2 and below, minor, nit, or nitpick → minor; unstated → minor — with the original wording kept.
- Where the reviewer looked: for a thread, `path:line`, or `originalLine` at `originalCommit` once outdated (`line` is null); a `FILE` subject has no line; `side: LEFT` is a line the PR deleted, read in the base. For a review body, the review's `commit`. A conversation comment has none.
- The same issue raised in several items is one entry listing every source, at the higher severity. Order most-severe first.
- When prior audit entries are supplied, match distinct claims against their source links and evidence before minting ids. For the same claim, reuse the prior id even when wording, order or the set of duplicate sources has changed. Do not reuse an id for a different claim, or reset a retry count or decision because a match is uncertain: report an ambiguous match under **Needs decision**. For a new claim, use the oldest source item's URL fragment (or JSON `id` when there is no fragment), then `/` and a short lowercase slug naming the specific problem, such as `discussion_r123/stale-checkout`. Use distinct slugs for distinct claims in the same comment. Never key by position.

Keep a posted question, a review comment or summary bullet led by `**question**`, the form review-post publishes, or by `needs-decision —`, separate from defects, including in review summaries. Carry its question to **Needs decision** for a person. Never classify it as unresolved or assign it to a fixer, even from a trusted source, until a trusted person answers it after it was posted: on its thread, or, for a question with no thread, such as a summary bullet in a review body, in a later review body or conversation comment that quotes or links it. Then verify an answer asking for a change as the claim, like any claim. Without a matching supplied decision, a person settles any other answer, such as one saying the code is intended, outside the audit by resolving the question's thread. A question with no thread has no thread to resolve, so that trusted answer settles it: tally it as an answered question. Until then, keep the question under **Needs decision**. Judge other claims separately.

A decision supplied to the run, as the skill's Inputs define it, can also settle a posted question. Match each decision supplied to the run to exactly one posted question, by the thread id, comment URL, finding id or quote it names. Add the decision, quoted as given, and where it came from to that question's entry. Step 4 then verifies the entry at the head, unless a trusted answer on GitHub overrides the decision or asks for the same change, as below.

Keep the question under **Needs decision**, and say what is unclear, when:

- the decision matches no question or several;
- the decision does not say which behavior the person chose;
- two decisions for the same question differ.

When a trusted answer on GitHub after the question was posted chooses differently from the decision, the rules above for that answer apply, the decision settles nothing, and the report names both choices. When that answer asks for the change the decision also chose, the answer is verified as the claim, and the question is unresolved while the head lacks the change. When a trusted reply asks for no change and agrees with a supplied decision, carry the decision to verification even if the thread is still open.

A decision supplied to the run never makes a question unresolved or sends it to a fixer. This restriction applies to the audit and the fix loop. After the audit, a person can still answer the question and invoke `review-fix` directly. The audit can only move the question to **Addressed, can resolve**, once step 4 shows that the head implements the chosen behavior. Only a trusted answer on GitHub asking for a change can make a question unresolved. A code change alone is never a decision, even when it implements one of the question's options. The rules above for answers on GitHub still apply.

### Check reply sources and answers

Run `python3 <skill dir>/../using-github/scripts/audit_snapshot.py <operation>` with JSON on stdin. The audit still identifies distinct claims and decides whether a later item answers the question. The helper checks the source and author against the feedback.

- For a claim from replies on a resolved thread, use `resolved-reply-sources` with `feedback` (the saved JSON), `thread_id` (the thread's JSON id) and `reply_urls` (only the URLs the audit identified as sources for this claim). An invalid or missing thread id, an unresolved thread, or a URL outside that thread fails the helper. The root URL may be supplied and is ignored. The returned map contains the actual reply sources, keyed by URL, with their own authors, permissions and thread id. Use those replies for the claim even when none has `trustedPerson` set. The fix loop still checks trust when building its assignment.
- For a posted question with candidate answers, use `question-answers` with `feedback`, `question_url` and `answer_urls` (the URLs of items the audit identified as answers, including the quote or link required for a threadless question). Pass `automated_reviewers` with the logins named by the repository’s review workflows at the merge base with its default branch. Read those workflows from the base commit, using the supplied base commit for prepared inputs. If the reviewer accounts cannot be verified or the saved feedback lacks `authors`, keep the question under **Needs decision** and collate the rest using the same snapshot. `needs-decision` leaves the question open. For `has-trusted-answer`, apply the question rule above using only the returned answer URLs. The helper accepts a human author with admin or write permission, a later timestamp, and the same thread or the threadless review and conversation group. If an answer check fails, keep the question under **Needs decision** pending verified evidence.

## Repeat audits

After collating, run the installed helper with Python 3, `python3 <skill dir>/../using-github/scripts/audit_snapshot.py plan`. Send JSON on stdin with `previous` (the last independently checked record, or {}), `current` and `attempted` (finding IDs). Each record contains `pr` (full URL), `head`, `base` (base tip), `mergeBase`, `feedback` (the entire fresh feedback JSON except fetchedAt), and `findings` (stable IDs mapped to collated claims, with no results). Include every attempted fix since the last audit, even on the same head. The output lists IDs to investigate: a new ID, an attempted one, and one whose claim changed. Any changed commit or feedback invalidates all findings, including those whose cited lines stayed the same. The helper ignores the order of each entry's `sources` list, so listing the same sources in another order needs no investigation. It compares every other field as written, so write an entry's other per-source fields, such as thread ids and authors, in the order of its sources.

Store each checked result under a `results` key beside `findings`: stable IDs mapped to the verdict, scope, citations and an `evidence` field. The example below is shortened. In a real record, `feedback` holds the entire feedback JSON, including the thread that `#discussion_r123` belongs to, and each `findings` entry holds every field the Collate entry has, not only `claim`, `sources` and `severity`. For example:

```json
{
  "pr": "https://github.com/acme/app/pull/7",
  "head": "3f2c1ab",
  "base": "9d8e7f6",
  "mergeBase": "9d8e7f6",
  "feedback": {"threads": ["…"], "reviews": ["…"], "comments": ["…"]},
  "findings": {"discussion_r123/stale-checkout": {"claim": "The checkout reuses a stale tree.", "sources": ["https://github.com/acme/app/pull/7#discussion_r123"], "severity": "major"}},
  "results": {"discussion_r123/stale-checkout": {"verdict": "unresolved", "scope": "change", "citations": ["src/checkout.py:41"], "evidence": "git"}}
}
```

For `evidence`, use `git` when the verdict and scope depend solely on the recorded Git objects and matching feedback, `ci` when either depends on CI, and `other` for remaining or uncertain sources. A verdict that rests on a decision supplied to the run records `other`, since a later run may not be given the decision. Reuse an omitted ID only when its prior result includes the verdict, citations and `evidence: git`, and a scope for any verdict but `addressed`, which has none. An older record may hold its results inside each `findings` entry instead. Read them from there, and the helper still compares only the claims. Independently investigate every question a decision supplied to this run matches, even when its prior verdict was `needs-decision` with `evidence: git`, and attempted fixes, uncertain matches, CI or other mutable evidence, missing provenance, and any entry whose dependencies are unclear. On malformed input or helper failure, investigate all entries. Carry any pending question, pause reason and differing assessments alongside a reused technical verdict under the same id. When the caller records a reopening event, investigate that id again even if the snapshot helper would otherwise allow reuse. Pass only entries requiring investigation to step 4 of [review-audit](../SKILL.md) and combine their checked results with the reusable entries for the report.
