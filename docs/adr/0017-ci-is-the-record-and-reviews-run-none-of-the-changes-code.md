# CI is the record, and reviews run none of the change's code

Status: accepted, 2026-12-03. Supersedes [ADR 0002](0002-reviews-run-no-code-from-the-change-without-a-yes.md).

CI is the complete, trusted record of a change's builds, checks, tests, and every other deterministic gate. An agent is never that record, because an agent cannot be relied on to follow its instructions.

When building or fixing a change, run the local tests for the changed code and any commands the repository explicitly requires locally. This applies to standalone fixes and to opening or updating a pull request. Completed CI on the starting commit supplies the baseline for findings it covers. Use a targeted pre-fix test when reproduction or attribution needs more evidence. CI verifies the full suite on the pushed commit. Until then, report which checks ran locally and which remain unverified. The execution restrictions below apply to reviews.

CI owns its check results and merge gates. A review does not collect or repeat those results, audit the existing suite, or list tools it did not run. Review a change to CI configuration as code. Report any check the change removes or weakens as a finding. Cite a result from the reviewed head only when it supports a finding caused by the change.

A review may use tools to understand the code. Examples include comparing Go exports or running a type checker that needs no project dependencies. Tool output supports a finding. It does not determine whether a check passes.

A review never runs the change's tests, builds it, or runs its package scripts. No request, `AGENTS.md`, or `CLAUDE.md` changes that, so there is no yes to look for. A review reads the tests as code. If asked to run them, direct the user to CI without repeating its results.

Context tools run no repository code. The language skills list each tool's execution surface. A file or flag is on that surface if it would make the tool run repository code.

Read tool configuration from the trusted commit. For an ordinary pull request, use the base. For a pull request stacked on another unmerged pull request, use `git merge-base <base> <default branch tip>`. Skip a tool if the change from that commit alters its execution surface. Also skip it if the trusted configuration already loads repository code.

A review may fetch only tools from its language's check suite. Use the versions pinned by the practices skill and install into `.<lang>-review-tools/` with install scripts off. Never install the change's dependencies. Skip tools that need those dependencies, such as TypeScript's type-aware lint or Python's mypy.

## Considered options

- **Keep ADR 0002: run the change's tests and builds with a yes from the request or from `AGENTS.md` or `CLAUDE.md` on the default branch.** Rejected: it made review skills read like CI, and grew three amendments on where the yes comes from.
- **Run the change's tests only when the request asks.** Rejected: it keeps the execution-surface rules for tests and a second path through every review, for a result CI already records.
- **Run no tool at all, and only read the code and CI.** Rejected: it loses context that read-only tools give cheaply, such as Go's API comparison.

## Consequences

Each language's review skill drops its steps for running the change's tests and builds, and the rules for where a yes comes from. Its execution-surface list shrinks to what can make a tool it runs for context run code. Its behaviour cases expect findings about the change, no CI results table, and no list of skipped tools.

CONTRIBUTING.md, the language-skill template, and the shared tests follow this decision.
