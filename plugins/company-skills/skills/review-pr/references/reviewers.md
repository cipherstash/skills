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
| `python` | `python-review` (not yet shipped) | `python-review` (not yet shipped) |
| `rust` | the `rust-review` skill | the `rust-review` skill |
| `security` | the built-in `/security-review` command | a second, separate `$review-agent` at medium reasoning effort, with the security assignment below |

The security paths, listed in the script, are paths whose words name authentication, sessions, secrets, tokens, keys, permissions, or cryptography; `.github/workflows/` and `.github/actions/`; Dockerfiles and `.env` files; and dependency manifests and lockfiles. The scope agent can add a reviewer the paths did not pick, with a reason.

`spec` uses the `mattpocock-skills:code-review` skill, which reviews against the repository's standards and the linked issue; when `mattpocock-skills:code-review` cannot be loaded on the host, the `spec` reviewer is unavailable and the report names it as a limit of the review. With no linked issue, the reviewer still checks the standards, and the report says no spec was checked.

A language reviewer whose skill is not installed is unavailable in the same way. `python-review` is not yet shipped, because Python is outside the v1.0.0 release, so today a Python change always lists its language reviewer as unavailable. That alone does not make the run `partial`: the correctness reviewer covers Python files until `python-review` ships. Check that a skill is listed in the host's skills, or a command among its commands, before starting its reviewer.

On Claude Code, `correctness` is also unavailable when the pinned head is not the pull request's current head. Its command takes the pull request's URL, so it would review the current head instead. Do not start it. List it as a limit of the review, with that reason.

On Claude Code, the built-in `/code-review` and `/security-review` commands read the session's working directory, not a worktree path that a brief names. `/security-review` also builds its comparison with `git diff origin/HEAD...` and `git log --no-decorate origin/HEAD...`, whatever pull request it is given. So start the `correctness` and `security` agents with the host's worktree isolation, the Agent tool's `isolation: "worktree"`: the agent's own working directory is then a new worktree of the session's clone, which it detaches at the pinned head. Isolation can only make a worktree of the session's clone. When the session's working directory is not a clone of the pull request's repository, such as a run that uses a scratch repository, both reviewers are unavailable on Claude Code, because their commands would review another checkout or nothing.

## Assignments

Each assignment names the reviewer, what it runs, and its focus. Fill `<base>`, `<head>`, `<PR URL>`, and `<issue URLs>` (the linked issues, or "none linked") from step 2.

- **correctness, Claude Code**: You start in your own working directory, a worktree that the host's worktree isolation made. Before anything else, run `git rev-parse HEAD` and `git branch --show-current` there, and give both in `reviewed` as the commit and branch your worktree started at: the run removes that branch by them. Then run `GIT_LFS_SKIP_SMUDGE=1 git -c core.hooksPath=/dev/null checkout --detach <head>`, which runs none of the clone's hooks or LFS filters, and check that `git rev-parse HEAD` prints `<head>`; if either fails, return a failed assignment at once that names the failed check. Then run the built-in `/code-review` command as `/code-review medium <PR URL>` from that directory. Always pass `<PR URL>`: your worktree has no uncommitted changes, so without a target the command reviews an empty diff. The command may start review agents of its own. If it cannot, because you cannot start agents, or it ends without a review, return a failed assignment saying why in `limits`, never an empty `findings` list. Report its findings as it gave them, with its severities. The command may compare with another base, such as the default branch, so check each finding against `git diff <base>...<head>`: drop one about lines the comparison does not change or make reachable, and list each dropped finding under `limits`.
- **correctness, Codex**: Run the built-in `$review-agent` skill at medium reasoning effort on the change from `<base>` to `<head>`, in your worktree at `<head>`. Report its findings as it gave them, with its priorities.
- **spec**: Run `mattpocock-skills:code-review` on the change from `<base>` to `<head>`; if `mattpocock-skills:code-review` cannot be loaded, return no findings and a limit saying so. Its spec is the linked issues, `<issue URLs>`; read each with `gh`. The skill tells you to start a sub-agent for each of its two axes, standards and spec. Work both axes yourself, one after the other, and start no agents. Report both its standards and its spec findings.
- **go**, **typescript**, **python**, **rust**: Run the `<lang>-review` skill on the change from `<base>` to `<head>`. Report its findings with its severities. Its verdict stays in its own report; quote it, but it approves or blocks nothing.
- **security, Claude Code**: You start in your own working directory, a worktree that the host's worktree isolation made. Before you run `/security-review`, run `git rev-parse HEAD` and `git branch --show-current` there, and give both in `reviewed` as the commit and branch your worktree started at: the run removes that branch by them. Then run these checks, and if one fails, return a failed assignment at once that names the failed check: `GIT_LFS_SKIP_SMUDGE=1 git -c core.hooksPath=/dev/null checkout --detach <head>` succeeds and `git rev-parse HEAD` then prints `<head>`; and `git rev-parse --verify origin/HEAD` succeeds. For a missing `origin/HEAD`, name the fix in `limits`: `git remote set-head origin --auto`. Never run it yourself: a person runs it, because it changes a ref that every worktree of the clone shares. Then run the built-in `/security-review` command on `<PR URL>` from that directory. If it cannot run its review, for the same reasons as the correctness reviewer's command, return a failed assignment saying why in `limits`, never an empty `findings` list. Report its findings with its severities. The command may compare with another base, such as the default branch, so check each finding against `git diff <base>...<head>`: drop one about lines the comparison does not change or make reachable, and list each dropped finding under `limits`.
- **security, Codex**: Run the built-in `$review-agent` skill at medium reasoning effort on the change from `<base>` to `<head>`, with these instructions: review only for security. Look for injection, broken authentication or authorization, secrets in code or logs, unsafe cryptography, unsafe deserialization, path traversal, server-side request forgery, and changes to CI workflows or dependencies that widen what untrusted code can reach. Report each with a trigger an attacker controls. This is a separate agent from the correctness reviewer.
- **an added reviewer**: the assignment of its row, plus the files and lines the scope agent named as the reason it was added. Pass the files and lines only, not the scope agent's wider reasoning.

## Checklist areas

Paste these into the **Areas** field of the brief. The run reports how far each one was covered.

| Reviewer | Areas |
| --- | --- |
| `correctness` | `correctness` |
| `spec` | `standards`, and `spec` (the linked issues) |
| `go`, `typescript`, `python`, `rust` | each row of the **Areas** table in that `<lang>-review` skill's `SKILL.md` |
| `security` | `security` |

An unavailable reviewer gets one entry in the coverage, not one for each area: its name, `none`, and the reason, such as `python: none, python-review is not installed`.

## Severities

The ledger uses the Finding contract's severities, which every `<lang>-review` skill copies:

- `critical`: the review traces a realistic trigger to severe harm outside the function's result: a crash in a common path, a security exposure, or wrong data that is stored or sent outside the program.
- `major`: wrong behaviour under a concrete trigger. A dropped error, a data race, a deadlock, or a goroutine leak that grows with use is major, even when it yields a wrong result, unless the review shows it reaching critical harm.
- `minor`: a bounded defect, or a broken rule with no demonstrated runtime consequence.
