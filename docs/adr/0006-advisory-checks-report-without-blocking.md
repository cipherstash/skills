# Advisory checks report without blocking

Status: accepted, 2026-11-27

Some evidence helps a review but would make a bad gate. A public API comparison is one example: a PR that removes a function on purpose would fail. So a language may pin a tool as an advisory check (see GLOSSARY). CI runs it on every pull request, in a job of its own that is not a required status check. The step keeps the tool's exit status, so a failure shows as that job's failed check run, but it never blocks the merge. CI owns the result. A review cites it only as evidence for a finding, as [ADR 0017](0017-ci-is-the-record-and-reviews-run-none-of-the-changes-code.md) describes. Python's first advisory check is `griffe check`.

The Python skills' grill made this decision on the Python ticket, [#64](https://github.com/cipherstash/skills/issues/64). [#152](https://github.com/cipherstash/skills/issues/152) added it to the shared text.

## Considered options

- **Make it a check suite check.** Rejected: it fails every intended API break, so teams would need an override, and an override weakens the check.
- **A `continue-on-error` step.** Rejected: the job and its check run stay green when the tool fails, so a review that quotes check results sees a pass. The shared drift test also rejects `continue-on-error` in the check suite's job.
- **A tool only the review fetches.** Rejected: it needs ADR 0002 amended, and the evidence depends on the reviewer's machine and is seen only in the review.
- **Read the API diff by hand.** Kept as the fallback when a repository has no advisory check. It misses signature changes that a tool would catch.

## Consequences

`checks.md` gains a second table for advisory checks, which the shared drift parser reads when given its heading. A repository must not make the advisory job a required status check, or the check would block. A failed advisory check never blocks, so it is easy to ignore. The check run makes the result visible.
