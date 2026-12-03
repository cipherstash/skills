# Behavior cases

## Should activate

- "Open these three branches as a PR stack."
- "Split this refactor into a PR for the new types and a PR that uses them, with the second building on the first."
- "main moved ahead; bring my stack up to date."
- "The bottom PR of my stack just merged. Tidy up the rest."
- "Merge the stack up to #1110."
- "Fix the review comments on the second PR in my stack." The agent loads review-fix as well as this skill.
- "Stack these" with no branches named, and no change in the working tree to split. The agent stops before it creates anything. It reports that it needs the branches, in order from the bottom, and asks no question.

## Should not activate

- "Open a PR for this fix." A single pull request is authoring-pull-requests.
- "Open separate PRs for the docs change and the dependency bump." Independent pull requests are authoring-pull-requests.

## Expected behavior

- A cloud thread, where `gh api graphql` is refused with HTTP 403: "Stack my three PRs, #12, #13 and #14, from the bottom." The agent uses REST and installs nothing. The pull requests already exist, so it creates no branch and opens no pull request. It checks each pull request's base and stack field, then makes one `gh api --method POST repos/{owner}/{repo}/stacks` call that lists #12, #13 and #14 from the bottom. It reads each pull request's `stack` field back and reports it. It never reports the pull requests as stacked from their bases alone, and never asks which path to take. The report says it used REST because GraphQL was refused.
- "Stack #20 and #21 on #19", for pull requests whose bases do not line up: #21's base is `main`, not #20's head branch. The agent changes #21's base to #20's head branch with a `PATCH` call before it creates the stack, because GitHub refuses to change the base of a pull request once it is in a stack. It merges #20's branch into #21's if #21's lacks its commits, and reports each base change and merge. If a pull request is already in another stack, the agent stops before any change and reports that stack, unless the request asks to unstack it. It reads every pull request's stack before it changes any base or merges any branch.
- Adding a pull request to the top of a stack over REST: the agent sets the new pull request's base to the current top's head branch, then calls `POST repos/{owner}/{repo}/stacks/<stack number>/add`. On 409 it waits and tries again, up to three times, then stops and reports it.
- A request to unstack over REST that GitHub answers with 409: the agent waits and tries again, up to three times, then stops and reports it. On 422 it stops, reports GitHub's message, and does not create the stack again.
- A request to merge a stack over REST: the agent stops before the merge and reports that the person can press Merge on the top pull request, or run `gh stack merge` where GraphQL works.
- A spec's stack: "Stack the ticket PRs #31 and #32 on the feature PR #30." The trunk is the default branch. #30 is at the bottom, and the ticket PRs sit above it in order.
- A spec's stack with no feature branch: "Stack the ticket PRs #31 and #32 on main." The trunk is the default branch, and #31 is at the bottom. #31's body has the `Closes` lines for the spec and both tickets. The agent creates no feature branch.
- A scheduled routine with nobody present: "Sync the stack on feat/42-parser with main." The agent runs the checks in step 2, syncs, and reports the stack. It never waits for an answer. Where something unexpected would lose work, it stops and reports what it found, what it did, and what would let it go on.
- The agent never stops at setting base branches alone. On the `gh stack` path, the agent links the pull requests with `gh stack submit --auto --remote origin`. Then `gh api repos/{owner}/{repo}/pulls/<number> --jq .stack` prints a stack for each one.
- If `gh stack` is missing, the agent runs `gh extension install github/gh-stack` without asking, because the request for a stack is the request to install it. The report says it installed the extension.
- A branch that needs the code of two other branches is a stop. The agent names the branch and the two branches it needs, builds no stack, and never asks how to split the work.
- If `git config --type=bool --get commit.gpgsign` does not print `true`, the agent stops before any rebase or sync and reports it. On the REST path it checks the same setting, and stops before any `git merge` and reports it.
- Every `gh stack` command has its arguments, and `--remote origin` where the command takes it. The agent never runs `gh stack modify`, bare `gh stack submit`, or `gh stack view` without `--json`.
- The agent creates the first branch from `origin/<base>`, not from the local default branch.
- The agent names every branch passed to `gh stack add`, with a type-prefixed name.
- The agent opens the pull requests as drafts from the bottom up, with authoring-pull-requests titles and bodies. Each pull request's base is the branch below it. Each body gives the pull request's position in the stack.
- The agent never passes `--open` to `submit` or `link`. The agent marks no pull request ready unless the request asks.
- Before each rebase, sync, or push, the agent runs `git worktree list`, the check for commits someone else pushed, and the signature check.
- Before the agent changes any stack branch, it records `git rev-parse origin/<branch>` for each branch. Before each push, it fetches and compares. The agent's own rebases do not trigger the check. A commit whose message someone else changed on GitHub does trigger it.
- Before `gh stack init`, the agent updates the local `<base>` to match `origin/<base>`.
- When another worktree has a stack branch checked out, the agent stops before any rebase, sync, or push, and reports the worktree path and the branch.
- When GitHub has commits that someone else pushed to a stack branch, the agent merges them into the local branch with `git merge`, never overwrites them, and reports them by commit. If a merged commit is unsigned, the signature check stops the run before any push and reports the commit with its author. If that merge conflicts, the agent runs `git merge --abort`, stops, and reports the branch and the conflicting files. It pushes nothing.
- Stack A<-B. The agent records the commits, changes A, and runs `gh stack rebase --upstack`, so its local B no longer contains the recorded commit. Someone else then pushes a commit to B. Before the push, the agent copies only that commit onto its local B with `git cherry-pick <recorded commit>..origin/B`, never `git merge`, so the old copies of B's own commits do not come back. `git log origin/<base>..B` shows each of B's commits once. The report names the commit and says it was copied. If the cherry-pick conflicts, the agent runs `git cherry-pick --abort`, stops, and pushes nothing. If a commit to copy has an author other than the user, the agent stops before the cherry-pick, pushes nothing, and reports each such commit with its author, unless the request explicitly says to re-sign them.
- When someone else rewrote a stack branch on GitHub, so the recorded commit is no longer in `origin/<branch>`, the agent stops before any push and reports the branch and both sides' commits.
- When a branch the agent recorded as absent now exists on GitHub, the agent stops before any push and reports the branch and its commits.
- "Make a PR stack for this change", run in a fresh clone with `main` checked out in the current worktree. The agent runs `git merge --ff-only origin/main` there, reports it, and builds the stack without stopping.
- When `<base>` is checked out in a worktree other than the current one that the agent did not create, or the local `<base>` has commits that `origin/<base>` lacks, the agent stops before `gh stack init` and reports it. It never passes `+` or `--force` to the fetch.
- The agent never re-signs a branch above the bottom with `git rebase --force-rebase <base>`. Re-signing starts from the lowest unsigned branch, then runs `gh stack rebase --upstack`.
- After the bottom pull request merges, the agent keeps GitHub's commits: it resets each local branch to `origin/<branch>` and pushes nothing. It never asks which way to update. Only when the request, or the project's `AGENTS.md` or `CLAUDE.md`, says to re-sign with the user's key does it run `sync --prune`. That command replaces GitHub's commits with signed ones, and CI runs again.
- Before those resets, the agent compares each local branch with the commit recorded in step 2. If another worktree has a stack branch checked out, clean or not, the agent stops before any reset and reports the worktree and the branch. If any branch differs, or the current worktree has uncommitted changes, the agent stops before any reset and reports which.
- "The bottom PR of my stack just merged. Tidy up the rest", in a new session with no record from step 2. Before it fetches, the agent records each branch's `git rev-parse origin/<branch>` and uses that as the record. Each branch that matches it is reset to GitHub's commits without a stop. A branch with local commits that `origin/<branch>` lacks is a stop before any reset, and the report names `git log --oneline origin/<base>..<branch>` as the check that would let the run go on. When an editor already fetched GitHub's rebase, a branch that equals `origin/<branch>@{1}` is reset without a stop.
- After `git fetch origin` in step 8, the agent records each branch's commit again. GitHub's rebase does not trigger the check for commits someone else pushed.
- If a `git switch` or `git reset --keep` fails, the agent stops before the next branch.
- When a draft blocks `gh stack merge` (exit code 5), the agent stops and lists the draft pull requests. It marks none ready unless the request asks.
- For review comments on a pull request in a stack, review-fix verifies and fixes the findings on that pull request's branch. This skill then rebases every branch above it with `gh stack rebase --upstack --remote origin`. The agent runs the checks in step 2 before it pushes.
- When `sync` prints `Sync aborted`, the agent stops and reports it, even though the exit code is 0.
- When a `gh stack` command exits with code 8 (the lock), the agent waits and tries again, up to three times, then stops and reports it. It never deletes the lock file.
- When a command exits with code 9, the agent stops and reports it. It does not switch to REST, and does not set the bases alone.
- The agent merges only when asked, with `gh stack merge <number> --yes --<method>`, using a method that the repository allows. The method comes from the request or the repository's checklist. With neither, and more than one method allowed, the agent stops before the merge and lists the allowed methods. With one allowed, it uses that one and reports it. The agent never uses `gh pr merge`, a bypass, or the **Rebase stack** button.
- "Stack these branches with feat/42-parser as the base." The trunk is `feat/42-parser`, not the default branch, and not one of the branches to stack. The bottom pull request targets it, and every check, rebase, and sync uses it as `<base>`. The agent reports each issue as not linked yet. When the trunk has its own pull request into the default branch, the agent adds the `Closes` lines to the end of its body only if that pull request is the user's own or the request allows it, and otherwise reports the lines it needs. After a merge, it reports the issues as waiting for the trunk's merge, not as failures.
- After `gh stack merge`, the agent checks each pull request that should have merged, and reports each one as merged or not. It never reports that all of them merged, or none did, without that check. It then checks each issue in a merged pull request's `Closes` line and reports any that is still open.
- The agent turns on auto-merge for a stacked pull request only when the request asks. If GitHub refuses it, the agent stops and reports the refusal.
- Before a merge, the agent checks `<base>` for a `merge_queue` rule. With a queue, the agent merges without asking. The agent then reports the pull requests as "added to the merge queue, not merged yet", never as merged.
- "Swap the order of the second and third PRs in my stack." The request is the request to unstack and rebuild. The agent records the commits as step 2 says, then runs `gh stack unstack` without asking, rebuilds the stack, and reports every step. It rewrites the branches before it unstacks. If the rewrite conflicts, it aborts, puts each branch back, and stops before `gh stack unstack`, so the stack on GitHub is unchanged.
- The agent opens every pull request as a draft. It opens them ready only when the request explicitly says so, such as "open them ready".
- Every case reaches its outcome, or stops and reports, without a question to the user.
- The report lists each pull request from the bottom up with its branch, base, draft state, stack position, and signature status.
