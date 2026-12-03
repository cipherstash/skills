# Reviews run no code from the change without a yes

Status: superseded by [ADR 0017](0017-ci-is-the-record-and-reviews-run-none-of-the-changes-code.md), 2026-12-03. Accepted, 2026-11-26. Amended 2026-11-27: who runs checks, and which tools wait for a yes. Amended 2026-11-30: where the yes comes from, after ADR 0013. Amended 2026-12-01: the yes is read only where the base meets the default branch.

CI runs the check suite, and CI is the hard gate on every pull request. An agent is never responsible for running checks. A review confirms that each check is in place and quotes CI's results.

An agent may run a tool when the tool gives useful insight or analysis. A language's review skill may fetch only its check suite's own tools, at the versions pinned in the practices skill, into `.<lang>-review-tools/`, with install scripts turned off. It never installs the change's dependencies. A tool that needs them, such as TypeScript's type-aware lint or Python's mypy, is reported as a limit of the review.

Each language's skills list their execution surface (see GLOSSARY). The review reads tool configuration from the base commit. The change may touch anything on that list. Then the agent runs no tool that would run the change's code, such as its tests or build scripts, without a yes. A tool that only reads the code may still run.

The yes comes from the request, such as "review it and run its tests", or from the repository's `AGENTS.md` or `CLAUDE.md` as it stands at the base commit. A review never reads it from the change, which could otherwise grant itself the yes. The base commit counts only on the default branch: a review reads the files at `git merge-base <base> <default branch tip>`. A stacked pull request's base is the head of another unmerged pull request, which could otherwise grant the yes to the one above it. A review never asks for it (ADR 0013). Without it, the review records each held-back tool as not run, gives the exact command, and finishes the rest. The only trigger is the execution surface: who wrote the change does not matter. A language ADR that holds back more, such as building a dependency change, takes its yes the same way.

For example, a change to a `.syso` file makes golang-review hold back `go test`. golang-review still runs `go vet`, because vet does not link.

This replaces the "No installs during a review" gotcha in `building-language-skills`, which contradicted golang-review: golang-review fetches its pinned tools. #128 makes that change to the gotcha.

## Considered options

- **Fetch nothing, and report every missing tool as a limit.** Rejected: reviews would be weak wherever tools are not already installed.
- **Also allow a frozen dependency install with scripts off.** Rejected: it runs package-manager logic on a lockfile the change controls.
- **Never run any tool on the change, and only quote CI.** Rejected: it loses read-only probes such as Go's API comparison.

## Considered options for the 2026-11-30 amendment

- **The yes from the request only.** Rejected: every routine prompt that wants tests run would have to say so.
- **No yes: CI already runs the change's code.** Rejected: CI runs in a throwaway sandbox, and a review may run on a laptop with credentials.
- **Also hold back any change that someone other than the requester wrote.** Rejected: in a scheduled review the requester is a bot, so nearly every review would hold back its tests.

## Considered options for the 2026-12-01 amendment

- **Read the yes at the base, whatever branch it is on.** Rejected: a lower, unmerged pull request in a stack could add the line and grant the yes to the one above it.
- **Read the yes at the tip of the default branch.** Rejected: the tip moves while a review runs, so two reviews of one head could differ, and a line added after the change branched would apply to code written before it.
- **Give a stacked pull request no yes from the files at all.** Rejected: stacks are routine here, as the implement-tickets workflow builds them, so their reviews would never run tests even where the repository allows it.

## Consequences

Rust's review holds back tools more often than Go's, because even `cargo check` runs the change's build scripts.
