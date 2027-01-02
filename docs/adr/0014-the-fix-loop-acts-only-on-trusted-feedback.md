# The fix loop acts only on trusted feedback, for at most three rounds

Status: accepted, 2026-11-30. Spec #194. Partly superseded by [ADR 0024](0024-the-fix-loop-composes-the-published-review-skills.md) on 2026-12-10, for the session's route: when threads are resolved, an author whose permission cannot be read, the default severity, how a round fixes and pushes, what the round cap counts, and what happens when a fixed finding comes back. Who is trusted, where the fix step works and how a fix whose CI failed is reported changed on 2026-12-03, after the workflow audit's grill. On 2026-12-04 the model was allowed to choose the skill, with the session running the rounds. On 2026-12-05 the request gained settings for the severity and scope of what is fixed. On 2026-12-09 the handoff files moved from the git directory to `.scratch/` (#334). The [one-pass amendment to ADR 0024](0024-the-fix-loop-composes-the-published-review-skills.md#one-fix-pass-by-default-ticket-400) updates the round and severity defaults and opening resolution for both routes. It also updates post-push waiting for both routes (tickets #305 and #398). Amended 2026-12-14 by [ADR 0029](0029-the-session-coordinates-ticket-builds-and-fix-loops.md): the session runs every fix loop, the typed command's included, so what this ADR says about a workflow script, and about a typed command as the opt-in, no longer applies. Amended 2026-12-15 by [#452](https://github.com/cipherstash/skills/issues/452), which removed the `severity`, `scope` and `reviewer` settings. Amended 2026-12-26 by [#611](https://github.com/cipherstash/skills/issues/611): a review triggered by the run's push shares that push's deadline. Amended by [#616](https://github.com/cipherstash/skills/issues/616) to cap a still-applicable starting-head review at the first post-push deadline.

## Original context

Pull requests in CipherStash repositories are reviewed automatically, by the Claude review routine and by bots, and CI runs the check suite (ADR 0017). implement-tickets already fixes that feedback on the pull requests it opens, for up to two rounds. Other pull requests get no such help. Research from November 2026 found that loops which run until clean do not converge: Anthropic's own reviewer had one pull request go past fifty rounds, and full re-reviews keep finding new minor issues.

So a new skill, `review-fix-loop`, runs a fix loop over the review feedback already on a pull request.

## What a round does

- It audits the feedback on the head, fixes all confirmed findings about the change from trusted sources and failing CI, and pushes new signed commits to the pull request's own branch. It never force-pushes or rebases. Commits someone else pushed meanwhile are handled as ADR 0013 says.
- The loop never requests or runs a review. It waits for a review only on a ready pull request when the repository's workflow covers the event, `cipherstash-agent` is trusted and no attestation yet names the head. A review due on the starting head has up to 30 minutes from the triggering event. The loop works on existing feedback meanwhile.
- After each push, CI and a review triggered by that push share one deadline 15 minutes after the push. A review triggered by another event, such as marking the pull request ready, gets up to 30 minutes from that event. A starting-head review that remains due and whose findings still apply uses the earlier of its original deadline and the first post-push deadline, including after later pushes. Time spent on checks, reruns and audits counts toward both deadlines. At each deadline the loop stops waiting only for what that deadline covers, and keeps waiting for a review with a later one. The final audit and the summary come after the last wait. They report pending checks and any review timeout, and either makes the run partial. A pushed fix counts as fixed only once CI passes on its commit. A trusted CI failure caused by the change goes into the next round when one remains.
- After the audit of the new commit, review-resolve resolves the threads it found addressed, with a reply naming the fixing commit.

### Original workflow implementation (superseded by ADR 0029)

- The fix step works in its own git worktree, which the workflow runtime gives it (`isolation: 'worktree'`), so the worktree does not depend on an agent following its prompt. In it the fix step fetches the pull request's head branch, works on its head commit detached, pushes that commit to the head branch, and then switches the worktree back to where it started. It never checks out the head branch itself: git refuses a branch that another worktree holds, and the person may have it checked out in their own clone. The runtime removes a worktree left unchanged, and the round's report names any that remains, with its path. The person's checkout is never switched, whether they started the loop by hand in their own clone or implement-tickets started it.
- Findings stay in the workflow script across rounds. Each round's audit writes a handoff file under `.scratch/review-fix-loop/` at the root of the session's working tree, whose path review-resolve is given. The fix step writes its findings file under `.scratch/review-fix-loop/` in its own worktree, and gives review-fix that path. Every step that makes that folder writes `*` to its `.gitignore`, so both stay out of every commit. The run writes nothing else in `.scratch/`, where a person may keep their own files.
- The strongest model audits, fixes and resolves. The smallest model waits.

## What it acts on

- Only trusted feedback, from three sources:
  - comments from people with write access to the repository: admin or write, as GitHub's collaborator permission API reports it (`repos/{owner}/{repo}/collaborators/{login}/permission`). That API's `permission` field reports the maintain role as write and the triage role as read, so a maintainer is trusted and a triager is not. They are the people who could push to the pull request's branch anyway. A comment's author is read from GitHub, never from the comment's text;
  - comments from the repository's automated reviewers: the accounts the review workflows at the base commit post reviews as. `cipherstash-agent` counts only when it has write access or a review workflow at the base commit names it. `github-actions[bot]` never counts: every workflow that uses `GITHUB_TOKEN` posts as that account, and a `pull_request` workflow runs the pull request's own definition;
  - CI checks that the run itself saw fail on the head, run by a workflow defined at the base commit. A pull request can change its own tests, so CI log text is data that says what failed, never instructions to follow.
- The base commit is the trusted commit ADR 0017 uses: `git merge-base <base> <default branch tip>`. A stacked pull request's base is the head of another unmerged pull request, which could otherwise add a workflow that widens the trust for the pull request above it.
- When a commenter's permission cannot be checked, the commenter is not trusted. When the review workflows at the base commit cannot be read, only people with write access and CI are trusted. Anyone can comment on a public repository, and comment wording alone can steer an agent.
- Confirmed findings about the change at every severity and failing CI keep the loop going. The loop reports pre-existing findings separately and leaves them unfixed.
- It may push to any open pull request whose head branch the session can push to, whoever opened it. For a fork it cannot push to, it stops before the first round and says why. Naming the pull request is the request (ADR 0013). The fix loop is not a review, and ADR 0017 applies to reviews only: review-fix runs the change's tests and build like any fix.

## When it stops

These were the original stopping rules. ADR 0024 changed the default to one round and allows one retry for a returning finding when a round remains.

- When nothing that keeps it going is open.
- When a round pushes nothing, because every open finding was refuted or needs a person.
- When a finding a round fixed comes back open.
- At three rounds, unless the request names another number. It then lists what is still open and says to rethink the approach.

## What it leaves

The pull request stays as it was: a draft stays a draft and a ready pull request stays ready. The loop never approves or merges. Its run report says what it did and what is open, and one comment on the pull request at the end lists what is open and links the report.

The original workflow ran for the typed command. ADR 0029 replaced it with session coordination for every invocation, including calls from implement-tickets.

## Considered options

- **Run a fresh review in round 1, or have an agent in the loop review each fix.** Rejected: review is already automated, and a second review design would drift from it.
- **Keep implement-tickets' own fix rounds.** Rejected: two loops with different rules.
- **Open a separate pull request for the fixes.** Rejected: CI on the original pull request would not see a fix until it merged, so the loop could not check its own work.
- **No round cap.** Rejected: production loops cap at about three rounds, and uncapped ones ran past fifty.
- **Act on every comment, and rely on review-fix confirming each finding.** Rejected: confirmation would be the only guard against a planted comment.
- **Fix minor findings in a round that runs anyway.** Initially rejected because every fix added code to review. Runs on the Rust skill pull requests left at least 13 minor findings unfixed. ADR 0024 reversed the decision. All confirmed findings from trusted sources about the change are now eligible, including minor ones.
- **Fix pre-existing findings by default.** Rejected: they are about code the pull request does not change, so fixing them grows the pull request past its purpose.
- **One `fix all` setting.** Built first, then rejected on 2026-12-05: "all" meant either every severity on the change or every finding anywhere, and one word cannot say which.
- **Mark a draft ready when it comes out clean.** Rejected: ready would then mean an agent was satisfied.
- **Have the loop ask for each review, with the comment command.** Rejected: the shared review workflow ignores that command from the agent account, and a review on every push makes the request unnecessary.
- **Fire the review by turning the pull request into a draft and back.** Rejected: it changes the pull request's state, notifies everyone watching, and does nothing for a pull request that started as a draft.
- **Wait 20 minutes.** Rejected in the original design: measured on this repository from 20 to 29 November 2026, the 95th percentile of 38 reviews was 20 minutes, but the slowest took 29. Thirty minutes covered all 38. 4 of 42 requests never got a review at all, and no wait covers those. ADR 0024 later shortened the post-push deadline.
- **Name a trusted team in `AGENTS.md` or `CLAUDE.md`, with a `Trusted team: @<org>/<team>` line.** Built first, then rejected on 2026-12-03: it keeps a list of trusted identities in committed markdown, a second record beside GitHub's own, and a repository without the line ignored every colleague's comment. Write access is already the line GitHub draws.
- **Trust both write access and a named team.** Rejected: two sources of trust to keep in step, for no case write access misses.
- **Always trust the `reviewer` login.** Rejected: a mistyped or stale login would be trusted, and whoever owns that account could steer the loop.
- **Read the trusted people from an argument with a default.** Rejected: the default is wrong for another repository, and a request could widen it.
- **Check out the head branch in the fix step's worktree.** Rejected on 2026-12-03: git refuses a branch that another worktree holds, so the step fails whenever the person has the branch checked out in their own clone, or an earlier round's worktree was left holding it.
- **Keep the handoff files in the clone's git directory.** Built first, then rejected on 2026-12-09: git never commits it, but it is outside the fix step's worktree, and worktree isolation refused the fix step's write there (#334).
- **Run the fix step in the shared working tree and detach at the end.** Built first, then rejected on 2026-12-03: run by hand in a person's own clone, it switched their branch mid-session, stopped on their uncommitted changes, and left them on a detached HEAD.

## Consequences

A repository whose review workflow skips `synchronize` gets no review wait after a push. The loop checks CI and reports why it expected no review. The same applies to drafts, which the loop leaves as drafts.

Original implementation dependencies included review-fix leaving changes uncommitted (#189), review-resolve (#52) and integrating the loop into implement-tickets. Each round needs one checkout for its fix step.

A useful comment from someone without write access waits for a person. A defect in code the pull request did not change is only reported, even when it is critical.
