# Skills reach GitHub through gh and its REST API

Status: accepted, 2026-12-13. Issue #417. Replaces #415's shared rule, under which skills tried the GitHub MCP (Model Context Protocol) server first. Amends [ADR 0021](0021-stack-operations-target-origin.md): stacks no longer use the gh-stack extension.

Published skills disagreed about how to reach GitHub. Some used the GitHub MCP server first, some used `gh` first, and some used whichever the host had. Each route has its own login and permissions, so one can work on a host where the other fails. The MCP server refused an agent following `authoring-pull-requests` with `403 Resource not accessible by integration`. The host had a working `gh`, but the skill allowed it only where the MCP server was missing, so the run stopped.

`gh` itself has two routes. `gh api repos/...` uses REST. Commands such as `gh pr view` and `gh repo view` use GraphQL. Claude Code cloud sessions and routines refuse GraphQL. Skills must work in routines, so no skill can depend on it.

## Decision

1. **`gh` is the only route, and a prerequisite.** Every host that runs a skill that uses GitHub has `gh`, authenticated for the target repository, scheduled and cloud runs included. No skill uses the GitHub MCP server.
2. **Every GitHub call is `gh api` over REST.** The one exception is reading and resolving review threads. GitHub's REST API cannot do either.
   - The shared scripts handle this, and no skill text does. They try GraphQL first. Where the host refuses GraphQL, they use the endpoints that Claude Code's GitHub proxy adds: `pulls/<number>/ccr/review_threads` and `pulls/<number>/ccr/comments/<id>/resolve`.
   - A caller never chooses the route or passes it. A thread has the same id on both, the REST id of its first comment.
   - When neither route works, the script fails and says so. It never reports a thread's state as known when it is not.
   - Where REST cannot do something else, the skill does not do it. It reports the requested operation left undone. This covers marking a draft ready and merging a stack. A pull request can link to the issue its branch delivers through a closing line in the pull request body.
3. **A skill stops when it cannot get through.**
   - On an access refusal, it stops and reports GitHub's error. It never switches to another route, account, or token.
   - On a denied action, it stops and never reaches the same result another way.
   - On a temporary failure, such as a 5xx or a network error, it retries a read once. It never repeats a write before checking whether the first one landed.
   - It runs no `gh auth status` check first, because that can fail in a cloud session where `gh` works. The first real call is the test.
   - A route refusal (“GitHub GraphQL is not available”) happens only inside the thread scripts. They move to the proxy's endpoints.
4. **Writes stay visible.** A skill writes plain `gh api` commands in its own text so the host can match permission rules against them. A script may write only when the write needs a check in the same step. CONTRIBUTING.md gives a separate permission rule for each guarded operation. `resolve_threads.py` resolves review threads. `guard_push.py` force-pushes one branch, or a stack's branches together, over recorded commits. `publish_attestation.py` stages and submits a review-pr attestation under the account's pending review slot. None opens a pull request.
5. **A bare pull request number means the repository at `origin`.** The skill passes that repository's host on every call, as [ADR 0021](0021-stack-operations-target-origin.md) does for stacks. A full URL overrides it. The report names the pull request it resolved.
6. **Each local `git` step has one form**, including a step only one skill uses:
   - Default branch: `git ls-remote --symref origin HEAD`. Without a clone, `.default_branch` over REST.
   - Force-push: `--force-with-lease=<ref>:<commit>`, with the commit recorded before the rewrite starts. Never the bare form.
   - Reading a pull request's code: fetch `refs/pull/<number>/head` from its own repository into a detached worktree the skill creates.
   - Changing a pull request's code: check out its real head branch, forks included. [ADR 0020](0020-an-agent-detaches-its-own-worktrees-and-stops-on-anyone-elses.md) decides whose worktree it is.
7. **CI checks the rule.** The check fails when a published skill does any of these:
   - names a GitHub MCP tool
   - uses `gh pr`, `gh issue`, `gh repo`, or `gh search`
   - calls GraphQL, or uses `gh stack`, anywhere but the shared thread scripts' GraphQL calls
   - uses a bare `--force-with-lease`

   The check covers every published skill from the day it is added. It lands in the pull request that moves the last of them.

## Considered options

- **MCP first, with `gh` as the fallback.** Rejected: every GitHub step is written and tested twice, and choosing between two logins caused the failure above.
- **`gh` first, with MCP as the fallback.** Rejected: it has the same two forms of every step. The fallback would also hide a host that is set up wrongly.
- **Any `gh` command, with REST where GraphQL is refused.** Rejected: `gh pr view` and `gh api` are two routes again. The commands are shorter, but they fail in cloud sessions.
- **GraphQL for anything REST cannot do, with a stop where it is refused.** Rejected: a skill would then do less in a routine than on a laptop, and every exception needs its own fallback.
- **No GraphQL at all.** Rejected: outside Claude Code's proxy, no other route can read or resolve a review thread.
- **Put ordinary writes in scripts too.** Rejected: a permission rule for a plain pull request creation command would miss a script that wraps that command.
- **Read the default branch from the local `origin/HEAD`.** Rejected: it can be unset or out of date.
- **A bare `--force-with-lease`.** Rejected: it compares against the local remote-tracking ref, so a fetch between the check and the push lets it overwrite someone else's commit.

## Consequences

A host with only the GitHub MCP tools can no longer run these skills. They stop and name `gh` as missing. Nobody has checked whether every scheduled run has an authenticated `gh`.

Skills do less than before on hosts where GraphQL works. A person marks a draft ready, makes the links REST cannot, and merges a stack from its top pull request. Review feedback no longer says whether a comment is hidden, because REST does not.

The proxy's endpoints are not in GitHub's REST documentation. They can change without notice. Test `review-resolve` in a real routine before a release that changes the thread scripts.

Commands are longer than their `gh pr` forms. The shared scripts in [ADR 0027](0027-skills-share-one-copy-of-their-github-scripts.md) contain most of them.
