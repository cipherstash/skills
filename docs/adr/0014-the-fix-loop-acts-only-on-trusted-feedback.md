# The fix loop acts only on trusted feedback, for at most three rounds

Status: proposed, 2026-11-30

Pull requests in CipherStash repositories are reviewed automatically, by the Claude review routine and by bots, and CI runs the check suite (ADR 0002). implement-tickets already fixes that feedback on the pull requests it opens, for up to two rounds. Other pull requests get no such help. Research from November 2026 found that loops which run until clean do not converge: Anthropic's own reviewer had one pull request go past fifty rounds, and full re-reviews keep finding new minor issues.

So a new skill runs a fix loop over the review feedback already on a pull request:

- It starts no review. Each round audits the feedback on the head, fixes what is confirmed, pushes new signed commits to the pull request's own branch, and waits for the automated review of the new commit and for CI. It never force-pushes or rebases.
- It acts only on trusted feedback: comments from the team the repository trusts to direct an agent, the same rule the Claude review routine uses, from the repository's automated reviewers, and failing CI. Anyone can comment on a public repository, and comment wording alone can steer an agent.
- Confirmed critical and major findings, and failing CI, keep it going. Minor findings and pre-existing findings are reported and never fixed by the loop.
- It runs at most three rounds unless the request names another number. At the cap it stops, lists what is still open, and says to rethink the approach.
- It leaves the pull request as it found it: a draft stays a draft, a ready pull request stays ready. It never approves or merges. Its run report says what it did and what is open.
- A person starts it by typing its command, or implement-tickets calls it for its Fix phase. The model never starts it on its own.

## Considered options

- **Run a fresh review in round 1.** Rejected: review is already automated, and a second review design would drift from it.
- **Keep implement-tickets' own fix rounds.** Rejected: two loops with different rules.
- **Open a separate pull request for the fixes.** Rejected: CI on the original pull request would not see a fix until it merged, so the loop could not check its own work.
- **No round cap.** Rejected: production loops cap at about three rounds, and uncapped ones ran past fifty.
- **Act on every comment, and rely on review-fix confirming each finding.** Rejected: confirmation would be the only guard against a planted comment.
- **Fix minor findings in a round that runs anyway.** Rejected: every fix is new code for the next round to review.
- **Mark a draft ready when it comes out clean.** Rejected: ready would then mean an agent was satisfied.

## Consequences

implement-tickets needs a ticket to call the new skill for its Fix phase, and its default of two rounds becomes three. The fix loop depends on review-fix never committing (#51) and on review-resolve resolving threads (#52), so those land first.

A useful comment from outside the trusted team waits for a person. A defect in code the pull request did not change is only reported, even when it is critical.
