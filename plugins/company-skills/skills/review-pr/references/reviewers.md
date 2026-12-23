# Reviewers

Read this at step 4, to check which reviewers can run on this host, and at step 5, to write each reviewer's assignment. Paste a reviewer's assignment into the **Assignment** field of [reviewer-brief.md](reviewer-brief.md).

## Who reviews what

`scripts/select_reviewers.py` picks the reviewers from the changed paths, and its tables are the mapping: `correctness` and `spec` always, a language's reviewer for its source files and its manifests and lockfiles, and `security` for mapped security paths. Each reviewer runs in its own agent.

| Reviewer | Claude Code | Codex |
| --- | --- | --- |
| `correctness` | `/company-skills:review-correctness` | `$company-skills:review-correctness` |
| `spec` | the standards and spec review below | the standards and spec review below |
| `go` | the `golang-review` skill | the `golang-review` skill |
| `typescript` | the `typescript-review` skill | the `typescript-review` skill |
| `python` | the `generic-review` skill, scoped to Python | the `generic-review` skill, scoped to Python |
| `generic-<language>` | the `generic-review` skill, scoped to the assigned language | the `generic-review` skill, scoped to the assigned language |
| `rust` | the `rust-review` skill | the `rust-review` skill |
| `security` | `/company-skills:review-security` | `$company-skills:review-security` |

The security paths, listed in the script, are paths whose words name authentication, sessions, secrets, tokens, keys, permissions, or cryptography; `.github/workflows/` and `.github/actions/`; Dockerfiles and `.env` files; and dependency manifests and lockfiles. The scope agent adds the remaining languages as separate reviewers and can add other reviewers with evidence from the comparison.

`spec` uses the `mattpocock-skills:code-review` skill, which reviews against the repository's standards and the linked issue; when `mattpocock-skills:code-review` is not listed in the host's skills, the `spec` reviewer is unavailable and the report names it as a limit of the review. A listed skill that fails to load is a failed assignment, as the **spec** assignment below says, not an unavailable reviewer. With no linked issue, the reviewer still checks the standards, and the report says no spec was checked.

Check that the assigned skill is listed in the host's skills before starting a reviewer. When a language review skill is missing, record the reviewer as unavailable and name the missing skill in the coverage limits. Keep the original assignment and report partial coverage. A missing specialist does not select a generic replacement.

## Assignments

Each assignment names the reviewer, what it runs, and its focus. Fill `<base>`, `<head>`, `<host>`, `<owner>`, `<repo>`, `<number>`, and `<issue URLs>` (the linked issues, or "none linked") from step 2. Leave `<stack number>` as it is: the reviewer reads it from the `number` in `stack`.

- **correctness**: Run company-skills:review-correctness yourself with the common brief, assigned worktree, `<base>` and `<head>`. If the skill is missing or fails to load, return a failed assignment in `limits`. Start no agents.
- **spec**: Run `mattpocock-skills:code-review` on the change from `<base>` to `<head>`; if `mattpocock-skills:code-review` cannot be loaded, return a failed assignment saying why in `limits`, never an empty `findings` list. Its spec is the linked issues, `<issue URLs>`; read each with `gh`. The skill tells you to start a sub-agent for each of its two axes, standards and spec. Work both axes yourself, one after the other, and start no agents. Report both its standards and its spec findings. Then apply the stack rule. Read `stack` from `gh api repos/<owner>/<repo>/pulls/<number> --hostname <host>`, and the stack's members from `gh api repos/<owner>/<repo>/stacks/<stack number> --hostname <host>`. On a stack's bottom pull request into the default branch, a closing line for an issue whose work is in another pull request of the stack is not a defect. The same is true of a closing line for a parent spec that the stack's pull requests deliver together. The bottom pull request is the only one in the stack that can close issues. Do not report that issue's work as missing from this change, and do not ask to move its closing line. Use the note beside the closing lines and the members' descriptions only to find the work, then confirm that the pull request they name is in the stack and that its changes contain the issue's work. Report a closing line for work that no pull request in the stack contains. Report a missing note when the description does not name the pull request that contains each such issue's work, or does not say that the stack merges from its top. Without that order, merging the bottom pull request alone would close those issues early. If you cannot read the stack or another member's changes, say so in `limits`.
- **go**, **typescript**, **rust**: Run the `<lang>-review` skill on the change from `<base>` to `<head>`. Report its findings with its severities. Its verdict stays in its own report; quote it, but it approves or blocks nothing. Assign the specialist when its language appears only in embedded code. Pass the exact file and changed lines from scope evidence. If the specialist cannot assess the fragment, report partial coverage for that assignment.
- **python** and **generic-<language>**: Run `generic-review` on the pinned comparison. Pass the selector's `language` value and the changed paths and any scope evidence. Restrict the review to that language and use the pinned diff as the scope boundary. Include relevant manifests and configuration for the assigned language. For an embedded language, restrict review to its changed code and the evidence needed to assess its behavior. Report findings and coverage under this dimension. The skill's verdict stays in its own report.
- **security**: Run company-skills:review-security yourself with the common brief, assigned worktree, `<base>` and `<head>`. If the skill is missing or fails to load, return a failed assignment in `limits`. Start no agents.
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
