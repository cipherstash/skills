# Skills reach GitHub through gh and its REST API

Status: accepted, 2026-12-13. Issue #417. Replaces #415's shared rule, under which skills tried the GitHub MCP (Model Context Protocol) server first.

Published skills disagreed about how to reach GitHub. Some used the GitHub MCP server first, some used `gh` first, and some used whichever the host had. Each route has its own login and permissions, so one can work on a host where the other fails. The MCP server refused an agent following `authoring-pull-requests` with `403 Resource not accessible by integration`. The host had a working `gh`, but the skill allowed it only where the MCP server was missing, so the run stopped.

`gh` itself has two routes. `gh api repos/...` uses REST. Commands such as `gh pr view` and `gh repo view` use GraphQL. Several skills record that Claude Code cloud sessions and scheduled tasks refuse GraphQL.

## Decision

1. **`gh` is the only route, and a prerequisite.** Every host that runs a skill that uses GitHub has `gh`, authenticated for the target repository, scheduled and cloud runs included. No skill uses the GitHub MCP server.
2. **Every GitHub call is `gh api` over REST.** GraphQL is allowed only for these, and each skill says what it does when GraphQL is refused:
   - reading and resolving review threads
   - "relates to" links, linked branches, the target of a duplicate, and a closing link that a `Closes` line cannot make
   - `gh stack`
3. **A skill stops when it cannot get through.**
   - On an access refusal, it stops and reports GitHub's error. It never switches to another route, account, or token.
   - On a denied action, it stops and never reaches the same result another way.
   - On a temporary failure, such as a 5xx or a network error, it retries a read once. It never repeats a write before checking whether the first one landed.
   - It runs no `gh auth status` check first, because that can fail in a cloud session where `gh` works. The first real call is the test.
   - GraphQL refused by the host closes only that route. The skill does what item 2 has it say.
4. **Writes stay visible.** A skill creates and edits pull requests, issues, and comments with plain `gh api` commands in its own text. A host's permission rules match on that command text. A script may write only when the write needs a check in the same step. Such a script does one kind of write, and CONTRIBUTING.md gives its permission rule. Today these are `resolve_threads.py` and `guard_push.py`.
5. **A bare pull request number means the repository at `origin`.** The skill passes that repository's host on every call, as [ADR 0021](0021-stack-operations-target-origin.md) does for stacks. A full URL overrides it. The report names the pull request it resolved.
6. **Each local `git` step has one form**, including a step only one skill uses:
   - Default branch: `git ls-remote --symref origin HEAD`. Without a clone, `.default_branch` over REST.
   - Force-push: `--force-with-lease=<ref>:<commit>`, with the commit recorded before the rewrite starts. Never the bare form.
   - Reading a pull request's code: fetch `refs/pull/<number>/head` from its own repository into a detached worktree the skill creates.
   - Changing a pull request's code: check out its real head branch, forks included. [ADR 0020](0020-an-agent-detaches-its-own-worktrees-and-stops-on-anyone-elses.md) decides whose worktree it is.
7. **CI checks the rule.** The check fails when a published skill does any of these:
   - names a GitHub MCP tool
   - uses `gh pr`, `gh issue`, `gh repo`, or `gh search`
   - calls GraphQL outside item 2
   - uses a bare `--force-with-lease`

   The check covers every published skill from the day it is added. It lands in the pull request that moves the last of them.

## Considered options

- **MCP first, with `gh` as the fallback.** Rejected: every GitHub step is written and tested twice, and choosing between two logins caused the failure above.
- **`gh` first, with MCP as the fallback.** Rejected: it has the same two forms of every step. The fallback would also hide a host that is set up wrongly.
- **Any `gh` command, with REST where GraphQL is refused.** Rejected: `gh pr view` and `gh api` are two routes again. The commands are shorter, but they fail in cloud sessions.
- **Put writes in scripts too.** Rejected: a rule that asks before a pull request opens would not match the script's command.
- **Read the default branch from the local `origin/HEAD`.** Rejected: it can be unset or out of date.
- **A bare `--force-with-lease`.** Rejected: it compares against the local remote-tracking ref, so a fetch between the check and the push lets it overwrite someone else's commit.

## Consequences

A host with only the GitHub MCP tools can no longer run these skills. They stop and name `gh` as missing. Nobody has checked whether every scheduled run has an authenticated `gh`.

Where GraphQL is refused, `linking-github-issues` can no longer record a duplicate's target. It reports that the link needs the issue's sidebar. To read back a closing link there, the skill uses REST search. Search results can lag.

Commands are longer than their `gh pr` forms. The shared scripts in [ADR 0027](0027-skills-share-one-copy-of-their-github-scripts.md) contain most of them.
