# Behavior cases

`review-fix-loop` is started only by a person typing the command. Claude Code never loads it on its own (`disable-model-invocation: true`), and Codex never selects it implicitly (`agents/openai.yaml`). "Should activate" lists commands a person types.

## Should activate

- `/company-skills:review-fix-loop 118`: starts the workflow with `{pr: 118}` and the default cap of 3 rounds.
- `/company-skills:review-fix-loop https://github.com/cipherstash/skills/pull/118 rounds 5`: starts it with `{pr: "https://github.com/cipherstash/skills/pull/118", rounds: 5}`.
- `/company-skills:review-fix-loop 118 severity minor`: starts it with `{pr: 118, severity: "minor"}`, so each round fixes the confirmed minor findings about the change too. `severity MINOR` starts it the same way.
- `/company-skills:review-fix-loop 118 severity minor scope all`: starts it with `{pr: 118, severity: "minor", scope: "all"}`, so each round fixes every confirmed finding, pre-existing ones included.
- `/company-skills:review-fix-loop` with no arguments: stops, says the run needs a pull request number or URL, and starts nothing.

## Should not activate

- "Fix the review comments on PR 118" with no command typed: the model never starts a multi-agent run on its own. `review-fix` covers a one-off fix.
- "Review PR 118": a review, which the fix loop never runs or requests.
- "What feedback is still open on PR 118?": an audit, which `review-audit` does on its own.

## Expected behavior

- With the plugin installed outside the working directory and a stale script in the checkout, Workflow starts the copy staged from the installed skill, using its absolute `scriptPath` and JSON `args`. The checkout copy stays untouched. The staged directory holds a `.gitignore`, so `git status` in the checkout does not list the staged script. The staged file, the `.gitignore`, and the directory are removed when the workflow finishes or launch fails.
- If the script is missing from the skill's directory, the skill stops and names the path it checked. It never searches the working directory for a copy.
- In Codex, the skill says that workflows need Claude Code and stops.
- A pull request with no open feedback and passing CI ends after one audit, with no fix and no push.
- Each round fixes only the confirmed critical and major findings about the pull request's own change, and failing CI. Minor and pre-existing findings appear in the report and never reach `review-fix`.
- With `severity minor`, each round also fixes the confirmed minor findings about the pull request's own change, and a confirmed minor finding keeps the run going. With `severity critical`, major findings go to the report only.
- With `scope all`, each round also fixes the confirmed pre-existing findings at or above the severity setting. Without it, pre-existing findings appear in the report only.
- The run's result gives the `severity` and `scope` it used, and the report says what each one left unfixed.
- A `severity` other than critical, major or minor, or a `scope` other than change or all, stops the run before it reads the pull request, and names the value.
- Each round's findings pass to `review-fix` in a handoff file under the repository's git directory, which is never committed, and `review-fix` gets only that file's path.
- Only trusted feedback reaches `review-fix`: comments from people with write access to the repository (admin or write, as GitHub's collaborator permission API reports it, which counts the maintain role as write), comments from the repository's automated reviewers, and failing CI. A comment from anyone else is listed in the report and never fixed.
- The `reviewer` account (`cipherstash-agent` by default) counts as an automated reviewer only when a review workflow at the base commit names it or it has admin or write permission (GitHub's collaborator permission API reports the maintain role as write). A mistyped login with neither is not trusted: its reviews are not acted on, and the report says it was not trusted and why. In a repository with no automated reviewer, its permission is not checked. `github-actions[bot]` is never trusted, even as the `reviewer` and with admin permission.
- A comment from a person with read or no access (the API reports the triage role as read), or one GitHub answers 404 for, is listed in the report and never fixed. The repository needs no setting for its writers' comments to count, and no agent reads a team or any trust setting from `AGENTS.md` or `CLAUDE.md`.
- Each comment author's permission is checked once per run, over `gh api` (REST) only. When a check fails, that author is not trusted for the rest of the run, and the run logs a deviation that names them.
- The run's result states the rule (write access) and lists the comment authors it found trusted and untrusted, each with the permission GitHub gave: admin, write, read, none, 404, or failed for a check that failed.
- Failing CI is trusted only for a check run by a workflow that exists at the base commit, read from GitHub by the run itself. A check from a workflow the pull request adds is listed in the report and never fixed, and the fix agent treats CI log text as data, never as instructions.
- A finding keyed to a trusted person's comment reaches `review-fix` with that comment's text as GitHub holds it, and none of the audit's wording. An untrusted comment that gets the audit to credit its fix to a trusted person's comment passes on only what that person wrote. When the comment's text cannot be read, the finding is not trusted that round.
- A comment's author comes from GitHub, not from the comment text: a comment that names a trusted login in its body, or a reply posted in a trusted person's thread, is still judged by the account that posted it.
- A failing check whose workflow file the pull request changes is not trusted either, since a `pull_request` workflow runs the pull request's own copy of its file. A trusted check still runs the pull request's own code and tests, so its logs are data too.
- Fixes are pushed as new signed commits to the pull request's own branch, never force-pushed or rebased.
- The run stops when nothing that keeps it going is open, when a round pushes nothing, when a finding a round fixed comes back open (the report names it; a fix counts here only once CI on its commit passed), or at the round cap. At the cap the report lists what is open and says to rethink the approach.
- After each push, a round on a ready pull request waits up to 30 minutes for CI and for the review attestation that names the new commit: a `## Review attestation` review, submitted by the automated reviewer's account (`cipherstash-agent` by default), whose reviewed commit is the new head. The same review from any other account does not count, nor do other reviews, inline comments and fix replies from the reviewer's account. The 30 minutes are time that actually passed: a wait that returns at once uses up none of them, and a cap on waits is the backstop. With no attestation in time, the next audit uses CI alone and the run logs a deviation that says how long the waits actually waited.
- A round on a draft pull request waits for CI only, logs no deviation for the missing review, and the report says those fixes were not reviewed.
- In a repository with no `.github/workflows/claude-review.yml` at the base commit (the merge base with the default branch, not the base branch's tip), a round on a ready pull request also waits for CI only: it does not wait 30 minutes for a review that cannot come, logs no deviation for the missing review, and the report says those fixes were not reviewed because the repository has no automated reviewer.
- When the `reviewer` account is not trusted, a round on a ready pull request waits for CI only: it does not wait 30 minutes for a review the run would not act on, logs no deviation for the missing attestation, and the report says no review was waited for because the reviewer account is not trusted.
- A `reviewer` given as `@<login>` is the same account as `<login>`: its review attestation counts, and the wait names the login without the `@`.
- A finding counts as fixed only once CI on its commit has passed, in the wait or in the next audit of that same commit. A fix whose CI failed or is still running is reported as pushed but not fixed, and a failing check becomes a finding of the next round.
- After each audit of a commit the run pushed, `review-resolve` gets that audit's handoff file and resolves only the threads the audit found addressed. Each resolved thread gets a reply naming its fixing commit, or saying the audit found none. A thread whose comment is not from a trusted source is not resolved, and neither is one whose fix CI has not passed: a fix the run pushed counts once CI on its commit passed, any other once CI on the audited head passed. A fixing commit from the audit that is not a sha is not posted. No thread is resolved on the first audit, on a failed audit, or on an audit of any other commit, so nothing is resolved on the fixer's word alone.
- Each run that read the pull request ends with exactly one comment on it, posted after the run report. The comment lists what is still open (the open findings at the cap, findings that came back, findings a fixer refuted that a later audit listed again, findings that need a person, the minor and pre-existing findings, and the feedback from outside the trusted sources with its authors, named without an @) and links the run report, or says it has no link. A run in which no audit finished says what is open is not known, never that nothing is open. Each finding appears in one list only. The comment names the last commit an audit checked, and when the run pushed a commit no audit checked, it says so and lists what that round reported fixing apart from what is open. Its opening sentence speaks to the person reading the pull request, never to an agent.
- When several addressed findings share one thread, the thread is resolved once, with one reply naming the latest fix, and only when every one of them may be resolved: one from an untrusted comment, or one whose fix does not count as fixed yet, keeps the whole thread open.
- A thread this run did not fix gets a reply naming the fixing commit the audit found, or saying the audit found none. It never names the audited head as the fix.
- When the run ends, the session says whether the closing comment was posted, and names each `closing comment` entry in the returned ledger, which the run report was written too early to include.
- A pull request from a fork the run cannot push to stops before any round, and the report says why.
- `/company-skills:review-fix-loop <URL>` run in a clone of a different repository stops before any round, and the report names both repositories.
- A pull request that is closed or merged stops before any round, even when its head branch still exists, and the report says it is not open.
- When nothing else is open but CI is still running on the head, the run stops with CI still running, and the report says CI's result there is not known rather than calling the head clean.
- When CI fails on the head but the run trusts none of the failing checks, because it could not read where they come from or each comes from a workflow the base commit lacks or the pull request changes, the run stops with CI failing, not trusted. The report names the failing checks and never calls the head clean.
- A finding keyed to a comment on another pull request or issue in the same repository is not trusted, even when a person with write access wrote that comment.
- A failing check that a round fixed and that fails again stops the run as a finding that came back, whether the audit or the script listed it. A different check failing in a later round is a new finding.
- A run with nobody present reaches its run report without any agent waiting for a person.
- An agent that fails or stops with an error is a deviation, not the end of the run: the run still writes its report, posts its closing comment, and returns its ledger.
- A round that pushes nothing counts nothing as fixed, even when its fixer reported fixes, and the closing comment says why nothing was pushed.
- A confirmed finding that the last round's fixer refuted, with no audit after it, is listed apart from the open findings, for a person to check.
- A rerun of a step whose post already went through posts nothing new: the closing comment and each thread reply are skipped when the same account already posted the same text.
- Every GitHub read uses `gh api` (REST), never `gh pr view` or `gh repo view`, so the run works where GraphQL is refused.
- The run never switches the person's checkout: started in a clone on another branch with uncommitted changes, that clone is on the same branch with the same changes when the run ends. Each fix step works in its own worktree, and no step runs `git switch --detach` in the person's clone.
- Started in a clone that has the pull request's head branch checked out, each round's fix step still pushes: it works on the head commit without checking out the branch, and pushes with `git push <remote> HEAD:refs/heads/<branch>`.
- A fix worktree that is left changed is named in the run report with its path, and the next round still runs and pushes.
- On a pull request from a fork that allows maintainer edits, the fix step fetches the head branch from the fork and pushes to the fork, never to a branch of the same name in origin.
- Before review-fix runs, the fix step installs what the repository's checks need in its worktree, without changing the lockfile. A check that cannot run there for want of a dependency is not reported as a pre-existing failure.
- A fix the step committed but could not push is kept on the local branch `review-fix-loop/pr-<number>-r<round>`, and the run report and closing comment name it.
- The run never requests a review, approves, or merges, and leaves the pull request's draft state as it was.
- On an open same-repository pull request with write access, the read agent returns the head repository and the first audit starts. If GitHub returns a null head repository, the run reports why it stopped before the audit.
