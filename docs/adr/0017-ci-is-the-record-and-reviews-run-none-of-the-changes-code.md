# CI is the record, and reviews run none of the change's code

Status: accepted, 2026-12-03. Supersedes [ADR 0002](0002-reviews-run-no-code-from-the-change-without-a-yes.md).

CI is the complete, trusted record of a change's builds, checks, tests, and every other deterministic gate. An agent is never that record, because an agent cannot be relied on to follow its instructions.

This ADR applies to reviews only. Building or fixing a change still runs its code as usual.

A review checks that CI meets the standards the practices skill sets. Each check is in place, configured as the practices say, and its result for the reviewed head commit is quoted. A check that is not in place is reported as missing.

A review may run a tool only to understand the code, such as Go's exported-API comparison, or a type checker that needs none of the change's dependencies. Its output is context for a finding, never a pass or a fail.

A review never runs the change's tests, builds it, or runs its package scripts. No request, `AGENTS.md`, or `CLAUDE.md` changes that, so there is no yes to look for. A review reads the tests and quotes CI's result for them.

A tool a review runs for context runs no code from the repository. Each language's skills list their execution surface (see GLOSSARY): the files and flags through which a tool would run code from the repository, such as an oxlint JavaScript plugin or Go's `-toolexec`. The review reads tool configuration at the trusted commit: the base, or for a stacked pull request, whose base is another unmerged pull request, where the base meets the default branch (`git merge-base <base> <default branch tip>`). The change counts from that commit. When the change touches a tool's execution surface, or the trusted configuration already loads code from the repository, such as an oxlint JavaScript plugin, the review does not run that tool, and records it as not run with the reason.

A language's review skill may fetch only its check suite's own tools, at the versions the practices skill pins, into `.<lang>-review-tools/`, with install scripts turned off. It never installs the change's dependencies. A tool that needs them, such as TypeScript's type-aware lint or Python's mypy, is not run, and the review relies on CI's result.

## Considered options

- **Keep ADR 0002: run the change's tests and builds with a yes from the request or from `AGENTS.md` or `CLAUDE.md` on the default branch.** Rejected: it made review skills read like CI, and grew three amendments on where the yes comes from.
- **Run the change's tests only when the request asks.** Rejected: it keeps the execution-surface rules for tests and a second path through every review, for a result CI already records.
- **Run no tool at all, and only read the code and CI.** Rejected: it loses context that read-only tools give cheaply, such as Go's API comparison.

## Consequences

Each language's review skill drops its steps for running the change's tests and builds, and the rules for where a yes comes from. Its execution-surface list shrinks to what can make a tool it runs for context run code. Its behaviour cases expect tests and builds as CI results, never as local runs.

CONTRIBUTING.md and the shared tests that enforce ADR 0002 change to match. Go's skills, which predate this ADR, change through their own ticket. The TypeScript, Python, and Rust review skills follow this ADR before they reach main.
