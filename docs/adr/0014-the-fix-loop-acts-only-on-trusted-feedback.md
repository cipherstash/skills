# The fix loop acts only on trusted feedback, for at most three rounds

Status: accepted, 2026-11-30. Spec #194.

Pull requests in CipherStash repositories are reviewed automatically, by the Claude review routine and by bots, and CI runs the check suite (ADR 0002). implement-tickets already fixes that feedback on the pull requests it opens, for up to two rounds. Other pull requests get no such help. Research from November 2026 found that loops which run until clean do not converge: Anthropic's own reviewer had one pull request go past fifty rounds, and full re-reviews keep finding new minor issues.

So a new skill, `review-fix-loop`, runs a fix loop over the review feedback already on a pull request.

## What a round does

- It audits the feedback on the head, fixes what is confirmed, and pushes new signed commits to the pull request's own branch. It never force-pushes or rebases. Commits someone else pushed meanwhile are handled as ADR 0013 says.
- The repository's automated reviewer reviews each new commit pushed to a ready pull request on its own. A push to a draft starts no review. The loop never asks for a review and never runs one itself.
- On a ready pull request it waits up to 30 minutes for the review attestation that names the new commit. With none, it audits with CI alone and logs a deviation. On a draft it waits for CI only, and the report says the fixes were not reviewed. CI is never the wait: on this repository it took 4 minutes at most.
- After the audit of the new commit, review-resolve resolves the threads it found addressed, with a reply naming the fixing commit.
- Findings stay in the workflow script across rounds. Each round's audit writes a handoff file under the repository's git directory, never committed, whose path review-fix and review-resolve are given.
- The strongest model audits, fixes and resolves. The smallest model waits.

## What it acts on

- Only trusted feedback: comments from the team that `AGENTS.md` or `CLAUDE.md` at the base commit names, the same rule the Claude review routine uses, from the repository's automated reviewers, and failing CI. With no team named, only the automated reviewers and CI. Anyone can comment on a public repository, and comment wording alone can steer an agent.
- Confirmed critical and major findings, and failing CI, keep it going. Minor findings and pre-existing findings are reported and never fixed by the loop.
- It may push to any open pull request in a repository the session can push to, whoever opened it. Naming the pull request is the request (ADR 0013).

## When it stops

- When nothing that keeps it going is open.
- When a round pushes nothing, because every open finding was refuted or needs a person.
- When a finding a round fixed comes back open.
- At three rounds, unless the request names another number. It then lists what is still open and says to rethink the approach.

## What it leaves

The pull request stays as it was: a draft stays a draft and a ready pull request stays ready. The loop never approves or merges. Its run report says what it did and what is open, and one comment on the pull request at the end lists what is open and links the report.

A person starts it by typing its command, or implement-tickets calls it for its Fix phase. The model never starts it on its own.

## Considered options

- **Run a fresh review in round 1, or have an agent in the loop review each fix.** Rejected: review is already automated, and a second review design would drift from it.
- **Keep implement-tickets' own fix rounds.** Rejected: two loops with different rules.
- **Open a separate pull request for the fixes.** Rejected: CI on the original pull request would not see a fix until it merged, so the loop could not check its own work.
- **No round cap.** Rejected: production loops cap at about three rounds, and uncapped ones ran past fifty.
- **Act on every comment, and rely on review-fix confirming each finding.** Rejected: confirmation would be the only guard against a planted comment.
- **Fix minor findings in a round that runs anyway.** Rejected: every fix is new code for the next round to review.
- **Mark a draft ready when it comes out clean.** Rejected: ready would then mean an agent was satisfied.
- **Have the loop ask for each review, with the comment command.** Rejected: the shared review workflow ignores that command from the agent account, and a review on every push makes the request unnecessary.
- **Fire the review by turning the pull request into a draft and back.** Rejected: it changes the pull request's state, notifies everyone watching, and does nothing for a pull request that started as a draft.
- **Wait 20 minutes.** Rejected: measured on this repository from 20 to 29 November 2026, 95% of 38 reviews landed within 20 minutes but the slowest took 29. Thirty minutes covered all 38. 4 of 42 requests never got a review at all, and no wait covers those.
- **Read the trusted team from an argument with a default.** Rejected: the default is wrong for a repository that trusts another team, and a request could widen it.

## Consequences

The loop relies on the automated reviewer reviewing every commit pushed to a ready pull request, and no commit pushed to a draft. The shared Claude review workflow is being changed to do that; until it does, a round on a ready pull request finds no attestation and audits with CI alone. Because the loop never changes draft state, its fixes on a draft, including every pull request implement-tickets opens, are checked by CI only until a person marks the pull request ready. review-fix never committing (#189) and review-resolve (#52) block the loop's build.

implement-tickets needs a ticket to call the new skill for its Fix phase, and its default of two rounds becomes three. Each repository that wants colleagues' comments acted on adds one line naming its team to `AGENTS.md` or `CLAUDE.md`.

A useful comment from outside the trusted team waits for a person. A defect in code the pull request did not change is only reported, even when it is critical. A round can take up to 30 minutes when the review is slow to come.
