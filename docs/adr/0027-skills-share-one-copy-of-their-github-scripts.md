# Skills share one copy of their GitHub scripts

Status: accepted, 2026-12-13. Issue #417. Amended 2026-12-19 by [#534](https://github.com/cipherstash/skills/issues/534): `review-fix-loop`'s `publish_round.py` also pushes, as decision 3 says.

Skills repeated the same GitHub steps. `review-audit` and `review-cross-check` each carried a `pr_feedback.py`, and the copies drifted: one learned to mark comments from bots and the other did not. Reading every page of a list was written as instructions. In one test, an agent asked to join pages by hand wrote code to generate the entries from the pattern it saw.

Issue #417 first proposed generating a copy of each script for every skill. It assumed that an installed skill cannot rely on another skill's files. But the plugin installs as a whole, and skills already do rely on each other's files. `review-fix-loop` runs `../review-audit/scripts/pr_feedback.py`, and `vanta-remediate` reads `../vanta-triage/references/config.json`.

## Decision

1. **A supporting skill, `using-github`, holds the one copy.** It has the route and failure rules of [ADR 0026](0026-skills-reach-github-through-gh-rest.md), the signing and push rules, and the shared scripts.
2. **Other skills load it by name for its rules, and run its scripts by sibling path**, `<skill dir>/../using-github/scripts/`. It is hidden from Claude Code's `/` menu. Its description says that it supports other skills, so that an agent does not pick it for an ordinary GitHub request.
3. **Reading and writing are separate files.** `read.py` has every GitHub read as a subcommand and writes nothing to GitHub. `checkout.py` finds the default branch and merge base, creates a detached worktree for reading a pull request, and checks out the pull request's head branch for edits. It never pushes. `resolve_threads.py`, `guard_push.py`, and `publish_attestation.py` are the only shared scripts that write to GitHub. `find_attestation.py` reads attestations and replies. Outside `using-github`, `review-fix-loop`'s `publish_round.py` pushes a fix round's commits, as [ADR 0024 decision 25](0024-the-fix-loop-composes-the-published-review-skills.md#the-session-publishes-a-round-with-one-command-ticket-534) says. A team can then allow `read.py` and still be asked about writes.
4. **A read is complete or it fails.** A script that reads a list reads every page. If any page fails, it prints no results and exits non-zero with the error. Each one has a test for a result on the second page and for a failure part way through.

## Considered options

- **Generate a copy of each script into each skill**, as guides are rendered ([ADR 0023](0023-check-generated-guides-and-their-links.md)). Rejected: it adds a build and a freshness check to keep copies the same, when one file cannot drift.
- **Keep each shared script in the skill that uses it most.** Rejected: a skill that needs to list pull requests would depend on an unrelated skill. The route rules would also have no home.
- **One script for reads and writes.** Rejected: a permission rule that allowed its reads would be harder to keep from allowing its writes.

## Consequences

Copying a single skill's folder out of the plugin does not work for a skill that uses GitHub. That is already true of `review-fix-loop`, `vanta-remediate`, and the Rust aliases.

Callers use plain-text paths for the shared scripts in `SKILL.md`. The validator rejects Markdown links in that file that point outside the skill directory.

The two copies of `pr_feedback.py` become part of `read.py`, with `review-audit`'s extra fields, except whether a comment is hidden (ADR 0026). So does `vanta-remediate`'s `prs.py`. #415 added the includes `github-write-route.md` and `review-pr-lookup.md`. Each one goes when the last skill that uses it moves. The template build stays for the check guides.
