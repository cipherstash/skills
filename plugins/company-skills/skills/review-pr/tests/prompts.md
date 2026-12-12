# Behavior cases

## Should activate

- `/company-skills:review-pr 42` in Claude Code: reviews PR 42 and posts one comment review.
- `$review-pr https://github.com/cipherstash/skills/pull/42 report-only` in Codex: reviews PR 42 and returns the run report, with nothing posted.
- "Give PR 42 a full, independent review, but don't post anything": the same review with `report-only`.
- `/company-skills:review-pr 42 only correctness,go agents 2`: keeps only those reviewers, runs at most two agents at once, and the report lists each reviewer `only` left out.
- "Review this pull request" with no pull request named or plain from the conversation: stops and names the missing PR number or URL. It asks nothing.
- `/company-skills:review-pr 42 agents lots`: stops before any review and names `lots` as the bad `agents` value.
- `/company-skills:review-pr 42 only correctnes`: stops before any review and names `correctnes` as not a reviewer. An `only` that names only reviewers the change did not pick, such as `only rust` on a Go change, stops with no review run.

## Should not activate

- "Review my Go changes": one language's review, which `golang-review` does.
- "Post these findings to PR 42": posting a finished review, which `review-post` does.
- "What feedback is still open on PR 42?": an audit, which `review-audit` does.
- "Fix the review comments on PR 42": `review-fix`, or `review-fix-loop` for rounds.

## Expected behavior

- The run pins the pull request's `base.sha` and `head.sha` over REST, and every reviewer, verifier, and the scope agent gets the same `<base>...<head>` comparison. Nothing is reviewed at any other commit.
- On a stacked PR whose base is the branch of the PR below it, the changed paths and every reviewer's comparison exclude the lower PR's changes. A Go file changed only in the lower PR picks no `go` reviewer.
- On a mixed-language PR touching `.go`, `.ts` and `src/auth/` files, `select_reviewers.py` picks correctness, spec, go, typescript, and security, and two runs on the same change pick the same reviewers. A path with non-ASCII characters, such as `src/café/handler.go`, still picks its language's reviewer.
- In Claude Code the correctness reviewer runs `/code-review` at level `medium` and the security reviewer runs `/security-review`, each in its own agent. In Codex the correctness reviewer runs `$review-agent` at medium reasoning effort, and a second, separate `$review-agent` at medium effort does the security assignment.
- A reviewer whose skill is not installed, such as `python-review`, is listed as unavailable in the report's Reviewers and Limits, never dropped silently. A reviewer `only` left out is listed as left out.
- The scope agent can add a reviewer, with a reason that the report shows, and never removes one.
- In a session that cannot start agents, such as a subagent with no agent tool, the run stops before any review or post and says review-pr needs agent delegation.
- Each reviewer and verifier starts as a new agent, not a fork, with a brief filled from the reference: a reviewer's holds the comparison, its assignment, and pointers to the spec, CI, and the repository's rules; a verifier's holds its reviewer's raw findings and their evidence. No brief holds another reviewer's findings, a verdict, or the coordinator's reasoning.
- With `agents 4` and five reviewers, a verifier starts as soon as its reviewer returns and a slot is free, while other reviewers are still running. The scope agent, reviewers, and verifiers together never exceed the cap. Agents a built-in review or review-cross-check starts inside its own slot are beyond the cap, and the report says so.
- Cross-check starts only after every dimension has an outcome: verified, no findings, failed, unavailable, or left out.
- Severities are normalised before cross-check: Claude's `important` is major and `nit` is minor, Codex's P1 is major, and a finding with none gets one from its impact.
- On a stacked PR, a `/security-review` or `/code-review` finding about lines only the lower PR changed is dropped and listed under the reviewer's limits.
- A `/security-review` finding labelled MEDIUM whose trigger shows a security exposure is normalised to critical.
- The same defect from two reviewers ends as one finding and one duplicate, mapped back through the R ids cross-check keeps in its sources. A finding with no outcome is a deviation listed by id. A `needs-decision` finding appears only in the report's Questions for a person.
- A PR that renames `src/auth/session.go` to `src/legacy/store.go` still picks the security reviewer, because `--no-renames` lists the old path too. A change to `.npmrc`, `.cargo/config.toml`, or `rust-toolchain.toml` picks its language reviewer and security.
- A scope agent's reason that quotes shell syntax, such as `$(rm -rf ~)`, reaches the script through `--additions-file` and is never run. An addition naming a reviewer that does not exist is a deviation, and the mapping's picks stand.
- In Claude Code the correctness reviewer runs `/code-review medium <PR URL>`. When the nested command cannot start its own agents or ends without a review, the reviewer's outcome is failed, a deviation, never "no findings". The report's Review section lists the agents that ran beyond the cap.
- Cross-check is asked for every entry's sources. An Already covered or Refuted entry maps back to its R id, and the attestation's Sources line names reviewers, never R ids.
- A PR whose issue is linked only in GitHub's sidebar gives the spec reviewer that issue, read from the timeline's `connected` events over REST.
- With `report-only`, the run makes no GitHub write of any kind, and ends with the review report and a run report.
- Without `report-only`, a run with no findings still posts one comment review: review-post's attestation naming the pinned head as reviewed, with `No findings.` and a Skills line that names `review-pr`.
- When step 8's counts do not reconcile, the run still posts the verified postable set, and the attestation lists each finding with no outcome, or with two, by id as a deviation. Each deviation reaches review-post as a minor finding with no file:line, so it is a `general` summary bullet and is counted in the **Findings** line. The bullet does not repeat the unverified claim.
- When the PR's head moved after the run pinned it, the run asks review-post for its summary-only attestation: anchored to the current head, naming the pinned commit as reviewed, with the findings as summary bullets and in the run report. The head that moved is a deviation. It never names the new head as reviewed.
- When the head moves after review-post's Resolve step, its final head check stops it without posting; the run records that stop in the report and never runs review-post a second time.
- When the head moves between the run's check and review-post's Resolve step, and the run asked for the summary-only attestation, review-post posts it anchored to the newer head. The deviation and the report name that head, from the review's `commit_id`, not the one the run's check read. When the run did not ask for the summary-only attestation, review-post stops without posting, and the run records that stop.
- A retry or resume for the same pinned head, where the posting account's review-pr attestation naming that commit is already on the PR, posts nothing more. The run returns that review's URL and login and the reviewed commit, and records the reuse as a decision. Another account's attestation, an attestation of another commit, or one whose Skills line does not name `review-pr` does not count.
- When the run cannot list the PR's reviews before posting, it stops without posting, because it cannot rule out posting twice.
- The final message names the reviewed commit, the review's URL, and the posting login whenever a review of the pinned commit exists, posted by this run or found from an earlier try.
- The scope agent and every reviewer and verifier work in a detached worktree of their own at the pinned head, a retry at a new path, and the person's checkout is unchanged when the run ends. Every worktree the run made is removed on every exit, including a stop.
- No agent runs the change's tests, builds it, or runs its package scripts; reviewers quote CI for the pinned head.
- A run with nobody present, such as a routine invoking the skill: the run reaches its report, or stops and reports, without waiting for a person.
