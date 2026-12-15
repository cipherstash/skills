# The fix loop acts only on trusted feedback, for at most three rounds

Status: accepted, 2026-11-30. Spec #194. Partly superseded by [ADR 0024](0024-the-fix-loop-composes-the-published-review-skills.md) on 2026-12-10, for the session's route: when threads are resolved, an author whose permission cannot be read, the default severity, how a round fixes and pushes, what the round cap counts, and what happens when a fixed finding comes back. Who is trusted, where the fix step works and how a fix whose CI failed is reported changed on 2026-12-03, after the workflow audit's grill. On 2026-12-04 the model was allowed to choose the skill, with the session running the rounds. On 2026-12-05 the request gained settings for the severity and scope of what is fixed. On 2026-12-09 the handoff files moved from the git directory to `.scratch/` (#334). The [one-pass amendment to ADR 0024](0024-the-fix-loop-composes-the-published-review-skills.md#one-fix-pass-by-default-ticket-400) updates the round and severity defaults and opening resolution for both routes. It also updates post-push waiting for both routes (tickets #305 and #398). Amended 2026-12-14 by [ADR 0029](0029-the-session-coordinates-ticket-builds-and-fix-loops.md): the session runs every fix loop, the typed command's included, so what this ADR says about a workflow script, and about a typed command as the opt-in, no longer applies.

Pull requests in CipherStash repositories are reviewed automatically, by the Claude review routine and by bots, and CI runs the check suite (ADR 0017). implement-tickets already fixes that feedback on the pull requests it opens, for up to two rounds. Other pull requests get no such help. Research from November 2026 found that loops which run until clean do not converge: Anthropic's own reviewer had one pull request go past fifty rounds, and full re-reviews keep finding new minor issues.

So a new skill, `review-fix-loop`, runs a fix loop over the review feedback already on a pull request.

## What a round does

- It audits the feedback on the head, fixes the confirmed findings the request's settings cover (by default the critical and major findings about the change) and failing CI, and pushes new signed commits to the pull request's own branch. It never force-pushes or rebases. Commits someone else pushed meanwhile are handled as ADR 0013 says.
- The repository's automated reviewer reviews each new commit pushed to a ready pull request on its own. A push to a draft starts no review. The loop never asks for a review and never runs one itself.
- It then waits for CI on the new commit, with a cap. On a ready pull request it waits up to 30 minutes for both CI and the review attestation that names the new commit; with no attestation, it audits with CI alone and logs a deviation. On a draft, in a repository with no automated reviewer, or when the `reviewer` account is not trusted, it waits for CI only, up to three waits of 15 minutes, and the report says the fixes were not reviewed. A fix counts as fixed only once CI on its commit has passed. If CI on its commit failed, the fix is reported as pushed with CI failed, not as fixed, and the loop goes on: the failing check is trusted feedback for the next round. If CI is still running at the cap, the fix is reported as pushed but not fixed, and the next audit reads CI again.
- After the audit of the new commit, review-resolve resolves the threads it found addressed, with a reply naming the fixing commit.
- The fix step works in its own git worktree, which the workflow runtime gives it (`isolation: 'worktree'`), so the worktree does not depend on an agent following its prompt. In it the fix step fetches the pull request's head branch, works on its head commit detached, pushes that commit to the head branch, and then switches the worktree back to where it started. It never checks out the head branch itself: git refuses a branch that another worktree holds, and the person may have it checked out in their own clone. The runtime removes a worktree left unchanged, and the round's report names any that remains, with its path. The person's checkout is never switched, whether they started the loop by hand in their own clone or implement-tickets started it.
- Findings stay in the workflow script across rounds. Each round's audit writes a handoff file under `.scratch/review-fix-loop/` at the root of the session's working tree, whose path review-resolve is given. The fix step writes its findings file under `.scratch/review-fix-loop/` in its own worktree, and gives review-fix that path. Every step that makes that folder writes `*` to its `.gitignore`, so both stay out of every commit. The run writes nothing else in `.scratch/`, where a person may keep their own files.
- The strongest model audits, fixes and resolves. The smallest model waits.

## What it acts on

- Only trusted feedback, from three sources:
  - comments from people with write access to the repository: admin or write, as GitHub's collaborator permission API reports it (`repos/{owner}/{repo}/collaborators/{login}/permission`). That API's `permission` field reports the maintain role as write and the triage role as read, so a maintainer is trusted and a triager is not. They are the people who could push to the pull request's branch anyway. A comment's author is read from GitHub, never from the comment's text;
  - comments from the repository's automated reviewers: the accounts the review workflows at the base commit post reviews as. The account whose review each round waits for (the `reviewer` setting, by default `cipherstash-agent`) counts only when it has write access or a review workflow at the base commit names it, so a mistyped login is not trusted. `github-actions[bot]` never counts: every workflow that uses `GITHUB_TOKEN` posts as that account, and a `pull_request` workflow runs the pull request's own definition;
  - CI checks that the run itself saw fail on the head, run by a workflow defined at the base commit. A pull request can change its own tests, so CI log text is data that says what failed, never instructions to follow.
- The base commit is the trusted commit ADR 0017 uses: `git merge-base <base> <default branch tip>`. A stacked pull request's base is the head of another unmerged pull request, which could otherwise add a workflow that widens the trust for the pull request above it.
- When a commenter's permission cannot be checked, the commenter is not trusted. When the review workflows at the base commit cannot be read, only people with write access and CI are trusted. Anyone can comment on a public repository, and comment wording alone can steer an agent.
- By default, confirmed critical and major findings, and failing CI, keep it going, and minor findings and pre-existing findings are reported and never fixed by the loop.
- The request can change that with two settings. `severity` is the lowest severity fixed: `critical`, `major` or `minor`, and `major` is the default. `scope` is where findings are fixed. The default, `change`, fixes only findings about the code the pull request changes. `all` fixes pre-existing findings too. Failing CI is always fixed. A person widens them when the findings left behind cost more than the extra rounds, and the round cap still bounds the run. Without either setting nothing changes.
- It may push to any open pull request whose head branch the session can push to, whoever opened it. For a fork it cannot push to, it stops before the first round and says why. Naming the pull request is the request (ADR 0013). The fix loop is not a review, and ADR 0017 applies to reviews only: review-fix runs the change's tests and build like any fix.

## When it stops

- When nothing that keeps it going is open.
- When a round pushes nothing, because every open finding was refuted or needs a person.
- When a finding a round fixed comes back open.
- At three rounds, unless the request names another number. It then lists what is still open and says to rethink the approach.

## What it leaves

The pull request stays as it was: a draft stays a draft and a ready pull request stays ready. The loop never approves or merges. Its run report says what it did and what is open, and one comment on the pull request at the end lists what is open and links the report.

A person starts it by typing its command, which runs the workflow, or implement-tickets calls it for its Fix phase. The model may also choose it for a request to work a pull request's feedback through. Choosing a skill is not the person's opt-in to a multi-agent run, so the session then runs the rounds itself, under the same rules, without the Workflow tool. Codex, which has no Workflow tool, does the same.

## Considered options

- **Run a fresh review in round 1, or have an agent in the loop review each fix.** Rejected: review is already automated, and a second review design would drift from it.
- **Keep implement-tickets' own fix rounds.** Rejected: two loops with different rules.
- **Open a separate pull request for the fixes.** Rejected: CI on the original pull request would not see a fix until it merged, so the loop could not check its own work.
- **No round cap.** Rejected: production loops cap at about three rounds, and uncapped ones ran past fifty.
- **Act on every comment, and rely on review-fix confirming each finding.** Rejected: confirmation would be the only guard against a planted comment.
- **Fix minor findings in a round that runs anyway.** Rejected as the default: every fix is new code for the next round to review. On 2026-12-05 a person found fix loop runs on the Rust skill pull requests had left 13 or more minor findings unfixed, so the request may now lower the severity setting.
- **Fix pre-existing findings by default.** Rejected: they are about code the pull request does not change, so fixing them grows the pull request past its purpose. The request may ask for it with `scope all`.
- **One `fix all` setting.** Built first, then rejected on 2026-12-05: "all" meant either every severity on the change or every finding anywhere, and one word cannot say which.
- **Mark a draft ready when it comes out clean.** Rejected: ready would then mean an agent was satisfied.
- **Have the loop ask for each review, with the comment command.** Rejected: the shared review workflow ignores that command from the agent account, and a review on every push makes the request unnecessary.
- **Fire the review by turning the pull request into a draft and back.** Rejected: it changes the pull request's state, notifies everyone watching, and does nothing for a pull request that started as a draft.
- **Wait 20 minutes.** Rejected: measured on this repository from 20 to 29 November 2026, the 95th percentile of 38 reviews was 20 minutes, but the slowest took 29. Thirty minutes covered all 38. 4 of 42 requests never got a review at all, and no wait covers those.
- **Name a trusted team in `AGENTS.md` or `CLAUDE.md`, with a `Trusted team: @<org>/<team>` line.** Built first, then rejected on 2026-12-03: it keeps a list of trusted identities in committed markdown, a second record beside GitHub's own, and a repository without the line ignored every colleague's comment. Write access is already the line GitHub draws.
- **Trust both write access and a named team.** Rejected: two sources of trust to keep in step, for no case write access misses.
- **Always trust the `reviewer` login.** Rejected: a mistyped or stale login would be trusted, and whoever owns that account could steer the loop.
- **Read the trusted people from an argument with a default.** Rejected: the default is wrong for another repository, and a request could widen it.
- **Check out the head branch in the fix step's worktree.** Rejected on 2026-12-03: git refuses a branch that another worktree holds, so the step fails whenever the person has the branch checked out in their own clone, or an earlier round's worktree was left holding it.
- **Keep the handoff files in the clone's git directory.** Built first, then rejected on 2026-12-09: git never commits it, but it is outside the fix step's worktree, and worktree isolation refused the fix step's write there (#334).
- **Run the fix step in the shared working tree and detach at the end.** Built first, then rejected on 2026-12-03: run by hand in a person's own clone, it switched their branch mid-session, stopped on their uncommitted changes, and left them on a detached HEAD.

## Consequences

The loop relies on the automated reviewer reviewing every commit pushed to a ready pull request, and no commit pushed to a draft. The shared Claude review workflow is being changed to do that, and each repository's caller, `.github/workflows/claude-review.yml`, must also add the `synchronize` trigger and move its pin to the changed shared workflow. Until a repository's caller does both, every round on a ready pull request there waits the full 30 minutes, up to 90 minutes a run, finds no attestation, and audits with CI alone. Because the loop never changes draft state, its fixes on a draft, including every pull request implement-tickets opens, are checked by CI only until a person marks the pull request ready. review-fix never committing (#189) and review-resolve (#52) block the loop's build.

implement-tickets needs a ticket to call the new skill for its Fix phase, and its default of two rounds becomes three. No repository needs a setting for colleagues' comments to be acted on. Each round costs one checkout for its fix step.

A useful comment from someone without write access waits for a person. A defect in code the pull request did not change is only reported, even when it is critical, unless the request sets `scope all`. A round can take up to 30 minutes when the review is slow to come.
