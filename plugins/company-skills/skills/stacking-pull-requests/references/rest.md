# Build a stack over GitHub's REST API

Use these REST commands with the repository and host resolved in step 1 of SKILL.md. See [GitHub's REST page on stacks](https://docs.github.com/en/rest/pulls/stacks).

## Contents

- [Before changing branches](#before-changing-branches)
- [Create a stack](#create-a-stack)
- [Add pull requests to the top](#add-pull-requests-to-the-top)
- [Read a stack back](#read-a-stack-back)
- [Update the stack after a change lower down](#update-the-stack-after-a-change-lower-down)
- [Push rebased branches](#push-rebased-branches)
- [Unstack](#unstack)
- [Merge](#merge)

## Before changing branches

- There is no local record of the stack. Use `git` for the branches, and `gh api` for the pull requests and the stack.
- A change lower down moves up by rebase, as GitHub's [page on managing stacked pull requests](https://docs.github.com/en/pull-requests/how-tos/create-pull-requests/managing-stacked-pull-requests) describes. GitHub needs a linear history between the branches of a stack, so never merge one stack branch into another.
- The rebase uses `git rebase --update-refs`, which needs Git 2.38 or later. Run `git version`. On an older Git, stop before any rebase, and report the version.
- Git signs the commits a rebase writes only when `commit.gpgsign` is `true`. Step 1 of SKILL.md checks that setting, and stops before any rebase when it is not `true`.
- `git rebase --update-refs` does not move a branch that is checked out in another worktree. Before any rebase, run `git worktree list`. If another worktree has a branch of this stack checked out, detach it when it is yours, and stop when it is someone else's, as [Worktrees that are yours](../SKILL.md#worktrees-that-are-yours) in SKILL.md says.
- If a rebase conflicts, run `git rebase --abort` and stop. The abort puts the branches of that rebase back as they were. Never resolve the conflict yourself. Push nothing, and report the branch, the commits, and the files that conflict.
- Push every branch you changed in one call, with a lease on each, as [Push rebased branches](#push-rebased-branches) says. Never write a bare `--force`.
- After the bottom pull request merges, GitHub rebases the rest of the stack itself. [Keep GitHub's commits](../SKILL.md#keep-githubs-commits) in SKILL.md says how to move the local branches onto GitHub's commits.
- Before each push, run the signature check in step 2 of SKILL.md.
- `gh` fills in `{owner}` and `{repo}` from `GH_REPO`. On every call, pass `--hostname "$origin_host"` after the endpoint using the host from step 1 of SKILL.md.

## Create a stack

When the pull requests already exist, skip items 1 and 2 and start at item 3.

1. Record the new branches' expected absence on origin with `git ls-remote --refs origin refs/heads/<branch>` before editing them. Stop if a proposed new branch exists. Create the first one from `origin/<base>` with `git switch --no-track -c <first branch> origin/<base>`, and each branch above it from the branch below. Commit each part of the change on its own branch, then push them together with an empty lease per branch as [Push rebased branches](#push-rebased-branches) says.
2. Open each pull request as a draft, from the bottom up. Follow authoring-pull-requests for its title, body, and permission-matching command form:

   ```bash
   gh api --method POST repos/{owner}/{repo}/pulls --hostname "$origin_host" -F title=@<title file> -f head=<branch> -f base=<branch below> -F body=@<body file> -F draft=true
   ```

   The bottom pull request's base is `<base>`, the trunk.
3. Run `git fetch origin`, so every `origin/<branch>` below is GitHub's current commit. Then, before you change anything, read every pull request's base, head, and stack:

   ```bash
   gh api repos/{owner}/{repo}/pulls/<number> --hostname "$origin_host" --jq '{base: .base.ref, head: .head.ref, stack: .stack}'
   ```

   If `stack` is not `null` for any of them, that pull request is already in a stack, and GitHub will not change its base. Stop before any change, and report the pull request and its stack. Unstack it only when the request asks.

   When the pull requests already exist, the trunk is the bottom one's current base, not the default branch. If the request names a trunk and it differs from that base, stop before any change, and report both branches.
4. Line up the bases. Each pull request's base must be the head branch of the pull request below it, and the bottom one's base must be the trunk. GitHub refuses to change the base of a pull request that is in a stack, so set every base before you create the stack.

   First check every pair, from the bottom up, before you change anything: run `git merge-base --is-ancestor origin/<branch below> origin/<branch>`. Exit 0 means the branch holds every commit of the branch below, and exit 1 means it needs a rebase. Any other exit is a stop. If any pair needs a rebase and `commit.gpgsign` is not `true`, stop before any change, as step 1 of SKILL.md says.

   If any pair needs a rebase, rebase before you change any base:

   1. Record each branch's `git rev-parse origin/<branch>` and the trunk tip once. Verify each OID against `git ls-remote --refs origin refs/heads/<branch>`. Stop on a mismatch. These exact OIDs are the leases and original parents for the rewrite.
   2. Check out each branch with `git switch <branch>`. If a local branch already exists and `git rev-parse <branch>` differs from its record, stop before any change, and report the branch and both commits.
   3. From the bottom up, rebase each branch that needs it, and every branch above a branch you rebased. Take the branch below's commit from before this item, so only the branch's own commits move: run `git merge-base <recorded tip below> <branch>`, and call the result `<fork>`. For the bottom branch, the branch below is `<base>`.
      Before the rebase, compare the commits it would replay, `git log --format='%an %s' <fork>..<branch>`, with the branch below's, `git log --format='%an %s' <recorded trunk tip>..<recorded tip below>`. A commit in both lists with the same author and subject means the branch below was rewritten on GitHub after this branch was made from it, and the rebase would bring back the old copy. Stop before any push or base change, and report both lists.
      Otherwise run `git switch <branch> && git rebase --onto <branch below> <fork>`.
   4. Push the rebased branches, as [Push rebased branches](#push-rebased-branches) says.

   Then, for each pull request, from the bottom up, use the base and head that item 3 read:

   - If the base is wrong, change it, and report the old base and the new one:

     ```bash
     gh api --method PATCH repos/{owner}/{repo}/pulls/<number> --hostname "$origin_host" -f base=<head branch of the pull request below>
     ```


   If a rebase conflicts, stop before you push or change any base, as [Before changing branches](#before-changing-branches) says. Nothing on GitHub has changed.
5. Create the stack with one call. Write a private JSON file like `{"pull_requests":[12,13]}`, listing the numbers from the bottom of the stack to the top:

   ```bash
   gh api --method POST repos/{owner}/{repo}/stacks --hostname "$origin_host" --input <stack JSON file>
   ```

   The response gives the stack's `number`.

   GitHub answers 422 when a pull request does not exist, or the pull requests cannot form a stack.
   A base that does not match the head below it is one cause.
   On any refusal, stop and report GitHub's message. The create call changed nothing, but report every base you changed and branch you pushed in item 4, because they stay on GitHub.
   Setting each base alone does not make a stack, so never report the pull requests as stacked without this call.
6. Read the stack back, as [Read a stack back](#read-a-stack-back) says.

## Add pull requests to the top

1. Find the stack: `gh api 'repos/{owner}/{repo}/stacks?pull_request=<number of any pull request in it>' --hostname "$origin_host"`. The stack's `pull_requests` list runs from the bottom up, so the last one is the current top.
2. Open the new pull requests and line up their bases, as items 2 to 4 above say. The first new pull request's base must be the head branch of the current top.
3. Write a JSON file with `pull_requests` listing the new PR numbers in order above the current top and add them:

   ```bash
   gh api --method POST repos/{owner}/{repo}/stacks/<stack number>/add --hostname "$origin_host" --input <stack JSON file>
   ```

   On HTTP 409, stop and report that another request is changing the stack. Read the current membership before a later run retries the add.
   GitHub answers 422 when a pull request cannot be added, such as when its base does not match the current top's head. Stop and report GitHub's message.
4. Read the stack back.

## Read a stack back

```bash
gh api repos/{owner}/{repo}/stacks/<stack number> --hostname "$origin_host"
gh api repos/{owner}/{repo}/pulls/<number> --hostname "$origin_host" --jq .stack
```

The first command lists the stack's trunk, as `base.ref`, and its pull requests from the bottom up, with each one's state and draft state.
The second prints a pull request's stack number, the stack's size, and the pull request's position, counted from 1 at the bottom.
If it prints nothing or `null`, that pull request is not in a stack.
Run the second command for every pull request, and report what it prints.

## Update the stack after a change lower down

Use these steps for a fix on any branch of the stack, and when the trunk moves.

1. Run `git fetch origin`. Record each branch's `git rev-parse origin/<branch>`. Verify each OID against `git ls-remote --refs origin refs/heads/<branch>` and keep those exact leases through the push. Stop on a mismatch. `--update-refs` moves only branches that exist locally, so create each missing one with `git branch <branch> <recorded commit>`. If a local branch differs from its record, stop before any change, and report the branch and both commits.
2. Commit the fix on the branch it belongs in, as a new commit. Do not amend or squash a commit that is already on GitHub, so reviewers can see the fix on its own.
3. Rebase from the top branch. `--update-refs` moves every branch between it and the fixed branch too:

   ```bash
   git switch <top branch>
   git rebase --update-refs <fixed branch>
   ```

   When the trunk moves, rebase onto it instead with `git rebase --update-refs origin/<base>`.
   When the fix is on the top branch, there is nothing to rebase.
4. Check every pair from the bottom up with `git merge-base --is-ancestor <branch below> <branch>`. Each must exit 0. If one does not, such as a branch with no commits of its own, which the rebase does not move, stop before any push, and report the pair. Nothing on GitHub has changed.
5. Push, as [Push rebased branches](#push-rebased-branches) says.

No base changes, so the stack on GitHub stays as it was. GitHub's [reference on stacked pull requests](https://docs.github.com/en/pull-requests/reference/stacked-pull-requests) says approvals are kept when a rebase does not change the diff.

## Push rebased branches

Run the signature check in step 2 of SKILL.md first.
Then push every branch you changed in one call, with each branch's recorded commit as its lease:

```bash
git push --atomic origin --force-with-lease=refs/heads/<branch>:<recorded commit> --force-with-lease=refs/heads/<next branch>:<its recorded commit> refs/heads/<branch>:refs/heads/<branch> refs/heads/<next branch>:refs/heads/<next branch>
```

A branch with no recorded commit has never been pushed. Give it an empty expected tip, `--force-with-lease=refs/heads/<branch>:`, so the push fails if someone else created it.
Use explicit leases with the recorded commit even after a later fetch.
`--atomic` makes GitHub take every branch or none.

If GitHub refuses a stale lease, someone else pushed to a branch, and nothing was pushed. For another error, report the Git diagnostic and read back the remote tips before reporting what changed.
Run `git fetch origin`, then stop. For each refused branch, report its recorded commit and `git log --oneline <recorded commit>..origin/<branch>`.
Never push again over their commits.

## Unstack

Unstack only when the request asks. A request to remove pull requests from the top of the stack is the request to unstack and rebuild without them. For a reorder, a rename, or a removal lower down, read the end of this section first, because the REST path stops before it unstacks.

```bash
gh api --method POST repos/{owner}/{repo}/stacks/<stack number>/unstack --hostname "$origin_host"
```

The call removes every unmerged pull request from the stack.
GitHub leaves in place any it cannot remove, such as one queued for merge, and answers 200 with what remains.
When none remains, GitHub dissolves the stack and answers 204.
On HTTP 409, stop and report that another request is changing the stack. Read the current membership before a later run retries the removal.
GitHub answers 422 when it cannot unstack, such as when every pull request in the stack is locked.
On 422 or any other refusal, stop and report GitHub's message. Do not create the stack again.
The branches and pull requests stay.

To remove pull requests from the top, unstack, then create the stack again without them.
Follow [Restructure a stack](restructuring.md) for a reorder, rename, or removal. Prepare the replacement line before changing the one on GitHub.

## Merge

Report the top pull request's URL and where to press **Merge**, as step 9 of SKILL.md says. Read the stack back after a merge and check each pull request's state, since a required check can fail partway or a merge queue can split the group.
