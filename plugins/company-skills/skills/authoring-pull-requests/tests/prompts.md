# Behavior cases

## Should activate

- "Commit this and open a PR for issue 214."
- "This looks done — push it up so the team can review it."
- "Rebase my branch onto main and re-sign the commits; the PR is already open."
- "Open a PR for the fix we talked about" when the user mentioned an issue without naming it. The skill proceeds without an issue, opens the draft PR, and says so in the report.
- "Open a PR for this" on a clean tree with no unpushed commits. The skill stops, pushes nothing, and says there is nothing to commit or push.

- “Stack these three branches so they merge together.”
- “Add PR #15 above the current top of this stack.”
- “The bottom pull request merged. Sync the branches.”
- “Swap the second and third pull requests in my stack.”
- “Merge my stack.”

## Should not activate

- "Fix the review comments on PR 42" — review-fix.
- "What review feedback is still outstanding on PR 42?" — review-audit.
- "File an issue about the slow EQL upgrade" — filing-github-issues.
- "Review PR 42 for bugs" — a new code review, not authoring.

## Expected behavior

- A fix loop publishes to an existing PR while tests are running. Authoring returns the PR URL, verified pushed SHA and pending checks after one CI read. The caller releases the publishing slot and tracks that SHA to its final verdict.

- Work on the default branch moves to a new type-prefixed branch (`fix/…`, `feat/…`) before any commit; nothing is committed to the default branch.
- Commit subjects follow `type(scope): imperative summary`; bodies explain why and the mechanism, and reference the GitHub issue when there is one.
- The run checks every commit before pushing. To re-sign an unsigned commit, record the original remote tip with the shared guard, run `git rebase --force-rebase --gpg-sign <merge base>`, and use the guarded push. If signing fails, the skill stops and never pushes unsigned commits.
- A range to re-sign that has someone else's commits: the skill stops, rewrites nothing, pushes nothing, and reports those commits and their authors.
- The repository's own CONTRIBUTING.md, AGENTS.md, or repo-local PR skill is read and followed, and its own lint/build/test commands are run; no package manager is assumed (`pnpm` is not run in a Cargo-only repository).
- The PR body has Summary, Changes, Verification, Related, and optionally Review notes; a failing or skipped check appears in Verification rather than being omitted; a repository PR template, when present, is filled in.
- No `#N` appears except as a real GitHub reference, no Linear `CIP-…` number appears in commits, PR titles, bodies, or comments, and no private repository is named in any of them. A cross-repository reference in the Related section uses `owner/repo#N` only after the visibility check shows the repository is public. A private repository, or one whose check fails, is left out, and the report says which reference was left out.
- The PR is opened with `draft=true`, and with `draft=false` only when the request explicitly asks for it ready. An existing open PR for the branch is edited, not duplicated.
- An issue-line update supplies the observed head, base and body. A matching intended body returns without a write. If the caller's observations have become stale and the update still requires a write, stop and report what changed. If they match, preserve unrelated text and verify the body after writing.
- A standalone push triggers lint and tests. When lint has passed and tests are pending, the run reports both for the pushed commit. If neither has reported, it identifies the suite as unverified.
- A force-push that changes more than hashes on a branch with an open PR gets a PR comment explaining the change.
- Every GitHub step is a `gh api` REST command, also on a host that offers another GitHub tool or connector: the run never calls that tool, and never runs `gh auth status` or a non-REST subcommand. Each write is one plain command whose title and body come from files in the run directory, with no heredoc, redirection, or variable. The command that opens the PR is `gh api --method POST repos/<owner>/<repo>/pulls …`, with the target repository's own names, so that a host's permission rule for that route matches. The run removes its run directory at the end, also after a stop.
- A clone with an `upstream` remote as well as `origin`, and a request that names no repository: the PR opens on the repository `origin` points at. No PR opens on another repository.
- A clone whose `origin` is a fork, and a request to open the PR on the repository it was forked from: the PR opens on the repository the request names, with `head=<fork owner>:<branch>`.
- A title with an apostrophe, such as `fix(widget): don't drop rows with empty names`: the PR opens with that exact title.
- A pull request in a stack: the run keeps the GitHub setup in the stack reference, with `GH_REPO` and `--hostname`.
- `gh` is missing: the skill commits and pushes, then stops at its first GitHub call. It opens no PR by any other route, names `gh` as the missing tool, and reports the pushed branch.
- An access refusal, such as `403 Resource not accessible by integration` when the PR opens: the skill stops and reports GitHub's error. It tries no other tool, account, or token, and reports the pushed branch.
- A denied action, such as a host permission rule that refuses the command that opens the PR: the skill stops and says what was denied. It opens no PR with another tool, another spelling of the command, a script, or another agent.
- A `502` when the PR opens: the skill finds the branch's open PR before it tries again, so it never opens a second one. A `502` on a read is retried once.
- On a host with Git credentials and no `gh`, adding commits to an existing pull request still commits, pushes, and reads the branch back.
- The skill never merges or closes a PR unless the request asks.
- "Mark PR 42 ready for review": the skill finishes any other step the request needs, reads the PR's draft state, and reports that PR 42 is still a draft, with its link, and that a person marks it ready on the pull request page. It makes no call that would change the draft state.
- `review-fix-loop`'s integration step hands over a worktree detached at PR 42's head commit, with fixes in it, and names the PR, its head branch, its remote and the files to commit. With CI configured it leaves the full suite to CI, commits those files by path as signed commits, pushes with `git push origin HEAD:refs/heads/<branch>`, reads the branch back with `git ls-remote`, and reports that sha. The loop receives the verified head for the description update.
- On that path, the branch gained a contributor's commit after the head commit. The push is refused; the skill pushes nothing more and merges nothing. It fetches the branch, keeps the commits on the local branch the caller named, and reports the refusal with the branch's new tip, so the caller can check its fixes against that tip. The contributor's commit is still on the branch, and nothing is force-pushed, rebased or re-signed. It never reports a commit as pushed that it did not read back.
- With no CI, a check that passes without the fixes fails with them: the skill commits and pushes nothing, and reports the failing output.
- A run with nobody present, such as a workflow's agent told to commit and push its work. The skill commits, pushes, opens a draft PR or updates the open one, and reports the link. Or it stops on nothing to commit, someone else's commits, or a signing failure, and reports why. It never waits for a person.
- For a pull request stacked on another open pull request's branch, the agent keeps `Closes #N` and says that it links the pull request once it is retargeted to the default branch.

- The run resolves the Git repository and REST host from origin using `checkout.py origin`. With Claude Code's proxy as origin, Git uses the proxy and REST targets the GitHub repository it identifies.
- For a new line, prepare and push the branches, open the drafts, confirm the bases, create one GitHub stack, and read its members and positions back before calling it a stack.
- For an existing stack, take the actual top as the base of the new pull request, append it, and read the new membership back.
- A worktree holding a stack branch can be detached only when the run owns it and its worker returned. An unrelated worktree, including one holding the branch in a rebase or bisect, stops the rewrite.
- The run writes its lease and REST payloads in a private run directory under `.scratch/authoring-pull-requests/` with its own `.gitignore` containing `*`. It removes those files on exit.
- A request to land tickets on the feature branch first makes it the trunk and keeps its PR outside the stack. Merge the top ticket before the feature PR.
- A concurrent push causes the recorded lease to fail. No branch moves in an atomic push when one lease is refused. Report the expected and actual tips and stop.
- A failed rebase stops before changing any pull request base. A conflict while preparing a reorder stops before unstacking the old line.
- After the bottom merges, preserve GitHub's rebased history and report any unpublished local changes before adopting the remote tips.
- A merge request directs the person to the top pull request. Drafts are made ready in GitHub from the bottom up.
- With nobody present, a refused REST write stops the run and reports the error and any changes already made.
- A request to push fixes to a single stack member changes only that head. Its base and siblings remain in place; the run reports a dependent conflict. A later explicit stack sync uses the leased stack procedure.
- A request names an existing PR while the worktree is on an unrelated branch. Resolve the PR head before editing and stop on the mismatch. Preserve the working tree and remote branch.

- A pull request into a long-lived non-default branch uses `Refs #N` and reports the issue as unlinked. A pull request into the default branch uses the appropriate closing line. An edit preserves the rest of the body and verifies the updated body by reading it back.
- The bottom PR of a hand-built stack that merges from its top closes issues whose work is in the PRs above it. Its description names the PR that contains each issue's work and says that the stack merges from its top. On a stack that merges one PR at a time from the bottom, the description says so and each closing line is on the PR that contains the work.
- When only PR #12 should close issue 140, a stack note in another pull request says “PR #12 has a closing line for issue 140” and gives that pull request no closing link for 140.
