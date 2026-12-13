# Behavior cases

## Should activate

- `/company-skills:review-pr 42` in Claude Code: reviews PR 42 and posts one comment review.
- `$review-pr https://github.com/cipherstash/skills/pull/42 report-only` in Codex: reviews PR 42 and returns the run report, with nothing posted.
- "Give PR 42 a full, independent review, but don't post anything": the same review with `report-only`.
- `/company-skills:review-pr 42 only correctness,go agents 2`: keeps only those reviewers, runs at most two agents at once, and the report lists each reviewer `only` left out.
- "Review this pull request" with no pull request named or plain from the conversation: stops and names the missing PR number or URL. It asks nothing.
- `/company-skills:review-pr 42 agents lots`: stops before any review and names `lots` as the bad `agents` value.
- `/company-skills:review-pr 42 only correctnes`: stops before any review and names `correctnes` as not a reviewer. An `only` that names only reviewers the change did not pick, such as `only rust` on a Go change, stops with no review run.
- `/company-skills:review-pr 42 agents 1 base <full sha> head <full sha>` from `implement-tickets`: reviews exactly that comparison, with one agent at a time. `base <sha>` with no `head`, or a short SHA, stops before any review and names it.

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
- With `agents 4` and five reviewers, a verifier starts as soon as its reviewer returns and a slot is free, while other reviewers are still running. The scope agent, reviewers, verifiers, and review-cross-check's verify delegates together never exceed the cap. Agents a built-in review starts inside its own slot are beyond the cap, and the report says so, for Codex's `$review-agent` skill as for Claude Code's commands. The spec reviewer works the standards and spec axes itself and starts no agents.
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
- With `agents 2` and three confirmed findings in three files, cross-check runs at most two verify delegates at once.
- A caller passes a head that was the PR's head a moment ago, and a commit is pushed before the run starts: the passed head stays pinned, and the attestation names it as the reviewed commit. A passed head that is not one of the PR's commits stops the run and names both commits.
- In Claude Code, with a passed head that is no longer the PR's current head, the correctness reviewer is unavailable: it is never started, the report lists it as a limit with that reason, and the status is `partial`. When the head moves after the reviewers are picked and `/code-review` reviews the new head, the correctness reviewer failed and is not started again.
- A TypeScript reviewer reads the testing reference in part and judges naming from the diff alone: it returns testing as `part` and naming as `none`. One gap reviewer covers those two areas before the post. An area it closes counts as covered in full. An area still open is listed in the report and the final message, the status is `partial`, and the attestation lists the area under **Deviations**.
- A Python PR while `python-review` is not installed starts no gap reviewer for it. The coverage has one entry for it, `python: none, python-review is not installed`, with no invented area names, and the status is `partial`.
- A verifier fails twice: its reviewer's findings are `needs-decision`, the status is `partial`, and the reason names that reviewer and that its findings were not independently verified.
- The review posts and then the run report cannot be published: the final message still gives the status, the reviewed commit, the review's URL, and the posting login, with the failure beside them.
- The review posts and then a reply fails, or review-post stops before its replies: the status is `partial`, and the report and the final message name each finding that did not reach the PR.
- The run opens its run-report log once the settings are checked, before it pins the commits. A session compacted during the review reads `<scratch>/run-log.md` and goes on with the same log, and step 10 finishes that log. A run that stops after the log is open still publishes its run report.
- With `report-only`, the run makes no GitHub write of any kind, and ends with the review report and a run report.
- `only python` on a Python PR while `python-review` is not installed, or a run where every picked reviewer fails twice: the run stops before cross-check and posts nothing, not even a no-findings attestation. It reports each reviewer's outcome and that no review was completed. A reviewer that returned its findings and whose verifier then failed did complete, so that run goes on.
- A run whose reviewers completed with no findings, or whose findings were all refuted or already covered, still posts one comment review: the attestation says `No findings.`, its Sources line names each completed reviewer's skill or command and model, and its Skills line names `review-pr`.
- When step 8's counts do not reconcile, the run still posts the verified postable set, and the attestation lists each finding with no outcome, or with two, by id under **Deviations**. A deviation is not in the **Findings** count, and its line does not repeat the unverified claim.
- A run whose findings all come from `code-review` posts an attestation whose Skills line still names `review-pr` first, because the handoff lists the skills used apart from the findings. A retry finds that attestation and posts nothing more.
- A retry or resume on an unchanged head, where the posting account's `review-pr` attestation of the pinned head is already on the PR, posts nothing more and returns that review's URL, login, and reviewed commit, and records the reuse as a decision. Another account's attestation, one of another commit, or one whose Skills line does not name `review-pr` does not count. After `review-pr 42 only go`, the posted review lists each reviewer `only` left out under **Deviations**, though that run can be `complete`. A later run that reuses that review is `partial`, with those reviewers as its reasons. When the run cannot list the PR's reviews, it stops without posting.
- The head moves after the run pinned it and before the post: the run posts review-post's summary-only attestation, anchored to the current head and naming the pinned head as reviewed, with the postable set as summary bullets. The moved head is a deviation, and the run never names the new head as reviewed. When the head moves after review-post's own check, review-post stops, the report says so, and the run does not post again.
- When the head moves between the run's check and review-post's Resolve step, and the run asked for the summary-only attestation, review-post posts it anchored to the newer head. The deviation and the report name that head, from the review's `commit_id`, not the one the run's check read. When the run did not ask for the summary-only attestation, review-post stops without posting, and the run records that stop.
- A commit pushed during the run fixes a defect that a verifier confirmed at the pinned head, and cross-check refutes the finding at the new head: the finding ends as confirmed at the pinned head only, never as refuted or new. It stays in the postable set, its claim says that cross-check did not confirm it at another head, and the report gives cross-check's verdict and that head. The same holds with `report-only`, and for a finding that cross-check left `needs-decision` at the new head.
- The final message gives the status, the coverage of each area, the reviewed commit, the review's URL, and the posting login whenever a review of the pinned commit exists, posted by this run or found from an earlier try.
- The scope agent and every reviewer and verifier work in a detached worktree of their own at the pinned head, a retry at a new path, and the person's checkout is unchanged when the run ends. Every worktree the run made is removed on every exit, including a stop.
- No agent runs the change's tests, builds it, or runs its package scripts; reviewers quote CI for the pinned head.
- A run with nobody present, such as a routine invoking the skill: the run reaches its report, or stops and reports, without waiting for a person.
