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

`spec` uses the `mattpocock-skills:code-review` skill, which reviews against the repository's standards and the spec issues; when `mattpocock-skills:code-review` is not listed in the host's skills, the `spec` reviewer is unavailable and the report names it as a limit of the review. A listed skill that fails to load is a failed assignment, as the **spec** assignment below says, not an unavailable reviewer. With no eligible, readable spec issue, including when there is no linked or referenced issue or only issues on another host, the reviewer still checks the standards, and the report says no spec was checked and gives the step 9 reason, giving an unreadable timeline precedence.

Check that the assigned skill is listed in the host's skills before starting a reviewer. When a language review skill is missing, record the reviewer as unavailable and name the missing skill in the coverage limits. Keep the original assignment and report partial coverage. A missing specialist does not select a generic replacement.

## Assignments

Each assignment names the reviewer, what it runs, and its focus. Fill `<base>`, `<head>`, `<host>`, `<owner>`, `<repo>`, `<number>`, and `<issue URLs and saved responses>` (the eligible, readable spec issues, each referenced one followed by "(referenced, not closed)", or "none") from step 2. Leave `<stack number>` as it is: the reviewer reads it from the `number` in `stack`.

- **correctness**: Run company-skills:review-correctness yourself with the common brief, assigned worktree, `<base>` and `<head>`. If the skill is missing or fails to load, return a failed assignment in `limits`. Start no agents.
- **spec**: Run `mattpocock-skills:code-review` on the change from `<base>` to `<head>`; if `mattpocock-skills:code-review` cannot be loaded, return a failed assignment saying why in `limits`, never an empty `findings` list. Its spec is these issues: `<issue URLs and saved responses>`. Use the saved responses from step 2 for the spec criteria. The pull request only references an issue marked “(referenced, not closed)”: it can implement the whole issue before that is verified, do part of it, or only relate to it. Report an unmet criterion of a referenced issue as a finding only when the pull request claims to deliver it, and quote the claim as evidence. The title, the description and any criteria it marks as met make claims. A description that says it implements the whole issue claims every criterion except those it marks as open. A `Refs` line alone claims nothing. List each other unmet criterion in `limits` as not covered by this pull request. That is no gap in your review: the `spec` area is still `full` when you compared the change with every criterion. Always report behaviour that is wrong or contradicts the issue, whatever the pull request claims. The skill tells you to start a sub-agent for each of its two axes, standards and spec. Work both axes yourself, one after the other, and start no agents. Report both its standards and its spec findings. In `reviewed`, name each issue you read and checked the change against. Then apply the stack rule. Read `stack` from `gh api repos/<owner>/<repo>/pulls/<number> --hostname <host>`. When `stack` is null, the pull request is in no stack: skip the rest of this rule and record no limit. Otherwise read the stack's members from `gh api repos/<owner>/<repo>/stacks/<stack number> --hostname <host>`. The rule covers a stack's bottom pull request into the default branch, when it has a closing line for an issue whose work is in another pull request of the stack, or for a parent spec that the stack's pull requests deliver together. Until the bottom pull request merges, it is the only one in the stack that can close issues, because only it targets the default branch. Take the merge order only from the pull request's description, never from the stack's shape. When the description says that the stack merges one pull request at a time from the bottom, GitHub changes the next one's base to the default branch after each merge, so a closing line there works. On that stack, report a closing line on the bottom pull request that would close an issue early, and suggest moving it to the pull request that contains the work, or for a parent spec to the last one that merges. On a stack that merges from its top, and on one whose description gives no merge order, a closing line that this rule covers on the bottom pull request into the default branch is not a defect. Do not report that issue's work as missing from this change, and do not ask to move its closing line. Use the note beside the closing lines and the members' descriptions only to find the work, then confirm that the pull request they name is in the stack and that its changes contain the issue's work. Report a closing line for work that no pull request in the stack contains. Report a missing note, except on a stack that merges from the bottom, when the description does not name the pull request that contains each such issue's work, or gives no merge order, such as that the stack merges from its top. Give the early closing as that finding's trigger: merging the bottom pull request alone closes each such issue before the pull request that contains its work merges. End the trigger with what the description leaves out: the name of the pull request that contains the work, the merge order, or both. Name the issues and the pull request that contains the work of each. If you cannot read the stack or another member's changes, say so in `limits`.
- **go**, **typescript**, **rust**: Run the `<lang>-review` skill on the change from `<base>` to `<head>`. Report its findings with its severities. Its verdict stays in its own report; quote it, but it approves or blocks nothing. Assign the specialist when its language appears only in embedded code. Pass the exact file and changed lines from scope evidence. If the specialist cannot assess the fragment, report partial coverage for that assignment.
- **python** and **generic-<language>**: Run `generic-review` on the pinned comparison. Pass the selector's `language` value and the changed paths and any scope evidence. Restrict the review to that language and use the pinned diff as the scope boundary. Include relevant manifests and configuration for the assigned language. For an embedded language, restrict review to its changed code and the evidence needed to assess its behavior. Report findings and coverage under this dimension. The skill's verdict stays in its own report.
- **security**: Run company-skills:review-security yourself with the common brief, assigned worktree, `<base>` and `<head>`. If the skill is missing or fails to load, return a failed assignment in `limits`. Start no agents.
- **any reviewer with scope evidence**: the assignment of its row, plus the files and lines the scope agent named for that reviewer. Pass the files and lines only, not the scope agent's wider reasoning.

## Checklist areas

Paste these into the **Areas** field of the brief. The run reports how far each one was covered.

| Reviewer | Areas |
| --- | --- |
| `correctness` | `correctness` |
| `spec` | `standards`, and `spec` (the spec issues) |
| `go`, `typescript`, `rust` | each row of the **Areas** table in that `<lang>-review` skill's `SKILL.md` |
| `python`, `generic-<language>` | each applicable row of **Review the scope** in `generic-review`. Record a row as full when the reviewer checked enough context to establish why it is inapplicable. |
| `security` | `security` |

An unavailable reviewer gets one entry in the coverage, not one for each area: its name, `none`, and the reason, such as `go: none, golang-review is not installed`.

## Severities

The ledger uses the Finding contract's severities, which every `<lang>-review` skill copies:

- `critical`: the review traces a realistic trigger to severe harm outside the function's result: a crash in a common path, a security exposure, or wrong data that is stored or sent outside the program.
- `major`: wrong behaviour under a concrete trigger. A dropped error, a data race, a deadlock, or a goroutine leak that grows with use is major, even when it yields a wrong result, unless the review shows it reaching critical harm.
- `minor`: a bounded defect, or a broken rule with no demonstrated runtime consequence.
