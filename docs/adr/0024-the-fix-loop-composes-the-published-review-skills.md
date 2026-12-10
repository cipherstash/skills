# The fix loop composes the published review skills

Status: accepted, 2026-12-10. Supersedes parts of [ADR 0014](0014-the-fix-loop-acts-only-on-trusted-feedback.md), as listed below. Spec #383, ticket #384.

ADR 0014 made the fix loop audit, fix, push and wait in rounds, and resolve threads only after the audit of a commit it pushed. The loop also made its own decisions about each finding: it read comment authors and their permissions itself, gave findings keys of its own, and judged each thread's eligibility before review-resolve judged it again. Running the published skills one by one could then give a different outcome for the same pull request. Spec #383 has the loop compose `review-audit`, `review-fix` and `review-resolve` instead, and carry each finding through them.

This ADR records the decisions for the route where the session runs the rounds, the skill's normal entry. The typed command's workflow keeps ADR 0014's behaviour until a change to it is planned: spec #383 puts the workflow out of scope. Later tickets of spec #383 extend this ADR.

## Decision

1. **The audit carries the finding record.** Each round starts with `review-audit` on the current head, asked for each author's permission. For each distinct claim it gives a stable id, the source comment links, the author's permission, the scope (`change` or `pre-existing`), the evidence at the audited head, and every thread the claim belongs to. The id comes from the claim's oldest source comment, so it is the same on every run. The loop decides trust from that record, under ADR 0014's trust rules, and carries the id through the fix, the resolution and the report.
2. **Provenance that cannot be read is unverified, not untrusted.** The audit retries a failed permission read once, and the loop once more. An author still unread is listed as unverified: its findings stay open, are never fixed and never resolved, and the run's result is partial. The trusted findings go on. Before this, an unread author silently became untrusted, and the run could end as if nothing were open (#321).
3. **Every current audit is resolved, the first included.** Before any fix, `review-resolve` resolves the threads whose claims the audit found all addressed, from trusted sources, with the checks that cover each fix passed. A failed check about other code does not hold a thread back. A thread with any claim not addressed stays open whole, and a claim with no thread is reported on its own.
4. **Resolution rechecks the head and the replies.** `review-resolve` checks, just before each call, that the head is the audited head and that no one replied on the thread since the audit's fetch time. A reply the audit never read, such as a reviewer's objection on the same head, keeps its thread open for the next audit.

This supersedes, for the session's route, ADR 0014's rules that review-resolve runs only after the audit of a commit the loop pushed, and that a commenter whose permission cannot be checked is not trusted.

## Considered options

- **Keep resolving only after a commit the loop pushed.** Rejected: a thread the author had already fixed stayed open through the whole run, and the closing comment listed it as open when the audit had found it addressed.
- **Treat an unread author as untrusted, as before.** Rejected: on #321 a dropped read turned trusted findings into untrusted ones, and the run reported nothing open.
- **Hold every resolution back while any check fails.** Rejected: an unrelated failure, such as a flaky deploy preview, would keep supported resolutions open for the whole run.
- **Number findings per run (F1, F2, …).** Rejected: the numbers change from one run to the next, so a rerun could not tell which finding it had seen.

## Consequences

`review-audit`'s fetch script gains `--permissions` and a fetch time, and `review-resolve`'s script gains `--since`, which reads each thread's replies before resolving it. A session run can now end partial. The workflow still resolves only after its own pushes and still treats an unread author as untrusted; the skill says so where it describes the session's route.
