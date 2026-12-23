# Reviewers

Read this at step 4, to check which reviewers can run on this host, and at step 5, to write each reviewer's assignment. Paste a reviewer's assignment into the **Assignment** field of [reviewer-brief.md](reviewer-brief.md).

## Who reviews what

`scripts/select_reviewers.py` picks the reviewers from the changed paths, and its tables are the mapping: `correctness` and `spec` always, a language's reviewer for its source files and its manifests and lockfiles, and `security` for mapped security paths. Each reviewer runs in its own agent.

| Reviewer | Claude Code | Codex |
| --- | --- | --- |
| `correctness` | the built-in `/code-review` command at level `medium` | the built-in `$review-agent` skill at medium reasoning effort |
| `spec` | the standards and spec review below | the standards and spec review below |
| `go` | the `golang-review` skill | the `golang-review` skill |
| `typescript` | the `typescript-review` skill | the `typescript-review` skill |
| `python` | the `generic-review` skill, scoped to Python | the `generic-review` skill, scoped to Python |
| `generic-<language>` | the `generic-review` skill, scoped to the assigned language | the `generic-review` skill, scoped to the assigned language |
| `rust` | the `rust-review` skill | the `rust-review` skill |
| `security` | the built-in `/security-review` command | a second, separate `$review-agent` at medium reasoning effort, with the security assignment below |

The security paths, listed in the script, are paths whose words name authentication, sessions, secrets, tokens, keys, permissions, or cryptography; `.github/workflows/` and `.github/actions/`; Dockerfiles and `.env` files; and dependency manifests and lockfiles. The scope agent adds the remaining languages as separate reviewers and can add other reviewers with evidence from the comparison.

`spec` uses the `mattpocock-skills:code-review` skill, which reviews against the repository's standards and the linked issue; when `mattpocock-skills:code-review` is not listed in the host's skills, the `spec` reviewer is unavailable and the report names it as a limit of the review. A listed skill that fails to load is a failed assignment, as the **spec** assignment below says, not an unavailable reviewer. With no linked issue, the reviewer still checks the standards, and the report says no spec was checked.

Check that the assigned skill is listed in the host's skills, or that the assigned command is among its commands, before starting a reviewer. When a language review skill is missing, record the reviewer as unavailable and name the missing skill in the coverage limits. Keep the original assignment and report partial coverage. A missing specialist does not select a generic replacement.

On Claude Code, `correctness` is also unavailable when the pinned head is not the pull request's current head. Its command takes the pull request's URL, so it would review the current head instead. Do not start it. List it as a limit of the review, with that reason.

## Assignments

Each assignment names the reviewer, what it runs, and its focus. Fill `<base>`, `<head>`, `<PR URL>`, and `<issue URLs>` (the linked issues, or "none linked") from step 2.

- **correctness, Claude Code**: Run the built-in `/code-review` command as `/code-review medium <PR URL>`, from your worktree at `<head>`. Always pass `<PR URL>`: your worktree has no uncommitted changes, so without a target the command reviews an empty diff. The command may start review agents of its own. If it cannot, because you cannot start agents, or it ends without a review, return a failed assignment saying why in `limits`, never an empty `findings` list. Report its findings as it gave them, with its severities. The command may compare with another base, such as the default branch, so check each finding against `git diff <base>...<head>`: drop one about lines the comparison does not change or make reachable, and list each dropped finding under `limits`.
- **correctness, Codex**: Run the built-in `$review-agent` skill at medium reasoning effort on the change from `<base>` to `<head>`, in your worktree at `<head>`. Report its findings as it gave them, with its priorities.
- **spec**: Run `mattpocock-skills:code-review` on the change from `<base>` to `<head>`; if `mattpocock-skills:code-review` cannot be loaded, return a failed assignment saying why in `limits`, never an empty `findings` list. Its spec is the linked issues, `<issue URLs>`; read each with `gh`. The skill tells you to start a sub-agent for each of its two axes, standards and spec. Work both axes yourself, one after the other, and start no agents. Report both its standards and its spec findings.
- **go**, **typescript**, **rust**: Run the `<lang>-review` skill on the change from `<base>` to `<head>`. Report its findings with its severities. Its verdict stays in its own report; quote it, but it approves or blocks nothing. Assign the specialist when its language appears only in embedded code. Pass the exact file and changed lines from scope evidence. If the specialist cannot assess the fragment, report partial coverage for that assignment.
- **python** and **generic-<language>**: Run `generic-review` on the pinned comparison. Pass the selector's `language` value and the changed paths and any scope evidence. Restrict the review to that language and use the pinned diff as the scope boundary. Include relevant manifests and configuration for the assigned language. For an embedded language, restrict review to its changed code and the evidence needed to assess its behavior. Report findings and coverage under this dimension. The skill's verdict stays in its own report.
- **security, Claude Code**: Run the built-in `/security-review` command on `<PR URL>`, from your worktree at `<head>`. If it cannot run its review, for the same reasons as the correctness reviewer's command, return a failed assignment saying why in `limits`, never an empty `findings` list. Report its findings with its severities. The command may compare with another base, such as the default branch, so check each finding against `git diff <base>...<head>`: drop one about lines the comparison does not change or make reachable, and list each dropped finding under `limits`.
- **security, Codex**: Run the built-in `$review-agent` skill at medium reasoning effort on the change from `<base>` to `<head>`, with these instructions: review only for security. Look for injection, broken authentication or authorization, secrets in code or logs, unsafe cryptography, unsafe deserialization, path traversal, server-side request forgery, and changes to CI workflows or dependencies that widen what untrusted code can reach. Report each with a trigger an attacker controls. This is a separate agent from the correctness reviewer.
- **any reviewer with scope evidence**: the assignment of its row, plus the files and lines the scope agent named for that reviewer. Pass the files and lines only, not the scope agent's wider reasoning.

## Checklist areas

Paste these into the **Areas** field of the brief. The run reports how far each one was covered.

| Reviewer | Areas |
| --- | --- |
| `correctness` | `correctness` |
| `spec` | `standards`, and `spec` (the linked issues) |
| `go`, `typescript`, `rust` | each row of the **Areas** table in that `<lang>-review` skill's `SKILL.md` |
| `python`, `generic-<language>` | each applicable row of **Review the scope** in `generic-review`. Record a row as full when the reviewer checked enough context to establish why it is inapplicable. |
| `security` | `security` |

An unavailable reviewer gets one entry in the coverage, not one for each area: its name, `none`, and the reason, such as `go: none, golang-review is not installed`.

## Severities

The ledger uses the Finding contract's severities, which every `<lang>-review` skill copies:

- `critical`: the review traces a realistic trigger to severe harm outside the function's result: a crash in a common path, a security exposure, or wrong data that is stored or sent outside the program.
- `major`: wrong behaviour under a concrete trigger. A dropped error, a data race, a deadlock, or a goroutine leak that grows with use is major, even when it yields a wrong result, unless the review shows it reaching critical harm.
- `minor`: a bounded defect, or a broken rule with no demonstrated runtime consequence.
