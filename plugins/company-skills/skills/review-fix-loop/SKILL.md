---
name: review-fix-loop
description: "Runs the review-fix-loop workflow, which works one pull request's review feedback through in rounds. Each round audits the feedback on the head, fixes the confirmed critical and major findings and failing CI, pushes new signed commits to the pull request's branch, and waits for CI and, on a ready pull request, the automated review of the new commit. After each audit of a commit it pushed, it resolves the threads that audit found addressed. It runs until nothing that keeps it going is open, a round pushes nothing, a fixed finding comes back, or it reaches the round cap. Ends with a run report and one comment on the pull request. Claude Code only. Started by the person, never by the model."
argument-hint: "<PR number or URL> [rounds <n>] [waits <n>] [reviewer <login>]"
disable-model-invocation: true
---

# review-fix-loop

Start the `review-fix-loop` workflow in this skill's `workflows/review-fix-loop.js`. The person typing this command is their opt-in to a multi-agent run on one pull request. The Workflow tool does the work. This session does not.

This runs in Claude Code only. Codex cannot run workflows. In Codex, say that and stop.

1. Find the script. It ships with this skill, at `${CLAUDE_SKILL_DIR}/workflows/review-fix-loop.js`. Claude Code fills in `${CLAUDE_SKILL_DIR}` with this skill's installed directory, which is also the "Base directory for this skill" shown when it loads. Never look for it in the working directory or its git checkout. If the file is not there, stop and say which path you checked.
2. Build `args` from the command's arguments. They carry short values only:
   - a bare number or a pull request URL is `pr`;
   - `rounds <n>` sets `rounds`, the round cap. Leave it out for the default of 3.
   - `waits <n>` sets `waitRounds`, how many times a round that waits for CI only waits while CI is still running: a round on a draft, in a repository with no automated reviewer, with an untrusted `reviewer` account, or whose draft state was not read. Leave it out for the default of 3.
   - `reviewer <login>` sets `reviewer`, the account whose review attestation counts as the automated review. Leave it out for the default, `cipherstash-agent`. The run acts on that account's reviews only when a review workflow at the base commit names it or it has write access; otherwise the report says it was not trusted and why, and a round waits for CI only. A leading `@` is dropped.

   With no pull request number or URL, stop, say the run needs one, and start nothing. Pass `args` as a JSON object, not a string, with each count as a JSON number: `rounds 5` is `"rounds": 5`, not `"rounds": "5"`, which the script refuses.
3. Call the Workflow tool with `scriptPath` set to the script's absolute path and `args`. Say in one line that it has started, on which pull request, and with what round cap.
4. When it finishes, give the person its run report: why it stopped, what each round fixed, which fixes no automated review looked at, which threads it resolved, and what is still open, including the minor and pre-existing findings it reported and never fixed, and the feedback from outside the trusted sources that it never acted on. Name each entry in the returned `worktreesLeft`, a fix worktree that may remain, with its path. Then say what happened to the closing comment, which the run posts after the report and so the report does not cover. When the returned `comment.posted` is true, say the run posted one comment on the pull request that lists what is open and links the report, and give `comment.url`. Otherwise say no closing comment was posted. In both cases, name each entry in the returned `ledger` whose step is `closing comment`, such as a report with no link or gh's error.

## Trusted feedback

The run acts only on trusted feedback (ADR 0014): comments from people with write access to the repository, comments from its automated reviewers (the accounts its review workflows at the base commit post reviews as), and failing CI that the run saw fail itself. The `reviewer` account counts as an automated reviewer only when a review workflow at the base commit names it or it has admin or write permission, so a mistyped login is not trusted. Other GitHub App accounts, such as `github-actions[bot]`, are not trusted, because their comments can repeat text the pull request's author controls. `github-actions[bot]` is not trusted even as the `reviewer`. Feedback from anyone else is listed in the run report and never reaches `review-fix`, and the run resolves no thread that it opened. A comment counts only when GitHub places it on this pull request.

A finding from a trusted comment reaches `review-fix` with the comment's own text, as the run reads it from GitHub, never the audit's wording. The audit reads every comment, so an untrusted one could otherwise credit its fix to a trusted person.

Write access means admin or write, as GitHub's collaborator permission API reports it. That API's `permission` field gives only admin, write, read or none: it reports the maintain role as write and the triage role as read, so a maintainer is trusted and a triager is not. The run checks each comment author's permission once per run, over REST, so trust follows GitHub's own access rules and needs no setting in the repository. A commenter with read or no access, or one GitHub answers 404 for, is not trusted. A commenter whose permission cannot be checked is not trusted either, and the run logs a deviation. The run's result states the rule and lists the commenters it found trusted and untrusted, each with the permission GitHub gave.

`implement-tickets` also runs this workflow, as a nested workflow, for the Fix phase of each pull request it opens, so its pull requests are fixed under the same rules.

The run never requests a review: the repository's automated reviewer reviews each push to a ready pull request on its own, and a round waits up to 30 minutes for that review. In a repository with no `.github/workflows/claude-review.yml` at the base commit, a round waits for CI only, as on a draft, and the report says those fixes were not reviewed. The same holds when the `reviewer` account is not trusted. It never force-pushes or rebases, never approves or merges, and leaves the pull request's draft state as it was. It reads GitHub through `gh api` (REST) only, since some sessions refuse GraphQL. The workflow's own rules apply to every agent it starts.

Each round's fix step makes signed commits and runs `git push` to the pull request's head branch, `gh api` POST calls resolve threads, reply on them, and post the closing comment, and the other steps run `gh` to read the pull request and its checks. The person's permission settings decide whether those commands may run, so an unattended run needs them allowed (ADR 0018). Otherwise the run can stop at a permission prompt or a refusal. A refused push ends the round, and the run report says why.

## Where it works

The loop never switches the person's checkout. Each round's fix step runs in its own git worktree, which the workflow runtime makes for it. It works there on the pull request's head commit without checking out the head branch itself, pushes that commit to the branch, and then switches that worktree back to where it started. For a fork, it fetches the branch from the fork and pushes it there, never to origin. Commits it could not push are kept on a local branch, `review-fix-loop/pr-<number>-r<round>`, and the run report names it. Git refuses a branch that another worktree holds, so no fix worktree ever holds the head branch. Every other step only reads, or writes to GitHub. So a person can run the loop in their own clone with uncommitted changes, on any branch, the pull request's head branch included, and keep working while it runs, and `implement-tickets` never finds the branch checked out in the shared working tree. The runtime removes a worktree left unchanged. The run report names any fix worktree that may remain, with its path, for the person to remove with `git worktree remove <path>`.
