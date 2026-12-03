# Build a stack over GitHub's REST API

Read this when step 1 of SKILL.md chooses REST, because `gh stack` cannot run.
The calls make the same stack on GitHub that `gh stack submit` makes.
The calls were checked against GitHub's [REST page on stacks](https://docs.github.com/en/rest/pulls/stacks) on 2 December 2026, and against the REST calls in the gh-stack 0.3.0 source.

## Contents

- [What changes without `gh stack`](#what-changes-without-gh-stack)
- [Create a stack](#create-a-stack)
- [Add pull requests to the top](#add-pull-requests-to-the-top)
- [Read a stack back](#read-a-stack-back)
- [Update the stack after a change lower down](#update-the-stack-after-a-change-lower-down)
- [Unstack](#unstack)
- [Merge](#merge)

## What changes without `gh stack`

- There is no local record of the stack. Use `git` for the branches, and `gh api` for the pull requests and the stack.
- Never rebase or force-push a branch that is on GitHub. A change lower down moves up by merging each branch into the one above it.
- Push with a plain `git push origin <branch>`. Git refuses that push when someone else pushed to the branch, so the push never loses their commits. When Git refuses, run `git fetch origin`, then `git merge-base --is-ancestor origin/<branch>@{1} origin/<branch>`. `origin/<branch>@{1}` is GitHub's commit before this fetch. Exit 0 means GitHub's branch only gained commits, so run `git merge --no-edit origin/<branch>` on that branch, and push again. Any other exit, or a fetch that reports a forced update for that branch, means the branch was rewritten, such as by GitHub's rebase after the bottom pull request merges. Merging would bring back both copies of each rewritten commit, so stop before any merge. Report the branch, its local commit, and `origin/<branch>`. After the bottom pull request merges, [Keep GitHub's commits](../SKILL.md#keep-githubs-commits) in SKILL.md says how to move the local branches onto GitHub's commits, with [Read a stack back](#read-a-stack-back) in place of its last item. If the merge conflicts, run `git merge --abort` and stop. Report the branch, the commits, and the files that conflict.
- A `git merge` makes a new commit, and Git signs it only when `commit.gpgsign` is `true`. Item 3 of step 1 of SKILL.md checks that setting on this path too, and stops before any `git merge` when it is not `true`.
- Before each push, run the signature check in step 2 of SKILL.md.
- `gh` fills in `{owner}` and `{repo}` from the current clone.

## Create a stack

When the pull requests already exist, skip items 1 and 2 and start at item 3.

1. Create the branches. Create the first one from `origin/<base>` with `git switch --no-track -c <first branch> origin/<base>`, as step 3 of SKILL.md says, and each branch above it from the branch below. Commit each part of the change on its own branch, then push each branch with `git push -u origin <branch>`.
2. Open each pull request as a draft, from the bottom up, with the title and body that step 5 of SKILL.md asks for:

   ```bash
   gh api --method POST repos/{owner}/{repo}/pulls -f title='<title>' -f head=<branch> -f base=<branch below> -f body='<body>' -F draft=true
   ```

   The bottom pull request's base is `<base>`, the trunk.
3. Run `git fetch origin`, so every `origin/<branch>` below is GitHub's current commit. Then, before you change anything, read every pull request's base, head, and stack:

   ```bash
   gh api repos/{owner}/{repo}/pulls/<number> --jq '{base: .base.ref, head: .head.ref, stack: .stack}'
   ```

   If `stack` is not `null` for any of them, that pull request is already in a stack, and GitHub will not change its base. Stop before any change, and report the pull request and its stack. Unstack it only when the request asks.

   When the pull requests already exist, the trunk is the bottom one's current base, not the default branch. If the request names a trunk and it differs from that base, stop before any change, and report both branches. A request to change a feature stack into a two-step stack, or back, is the exception. Follow SKILL.md's [What a stack is](../SKILL.md#what-a-stack-is).
4. Line up the bases. Each pull request's base must be the head branch of the pull request below it, and the bottom one's base must be the trunk. GitHub refuses to change the base of a pull request that is in a stack, so set every base before you create the stack.

   First check every pair, from the bottom up, before you change anything: run `git merge-base --is-ancestor origin/<branch below> origin/<branch>`. Exit 0 means the branch holds every commit of the branch below, and exit 1 means it needs a merge. Any other exit is a stop. If any pair needs a merge and `commit.gpgsign` is not `true`, stop before any change, as item 3 of step 1 of SKILL.md says.

   Then, for each pull request, from the bottom up, use the base and head that item 3 read:

   - If the base is wrong, change it, and report the old base and the new one:

     ```bash
     gh api --method PATCH repos/{owner}/{repo}/pulls/<number> -f base=<head branch of the pull request below>
     ```

   - If the check above found that the branch needs the branch below, merge it in with `git switch <branch> && git merge --no-edit origin/<branch below>`, then push. If the merge conflicts, run `git merge --abort` and stop before you create the stack. Report the branch, the files that conflict, and every base you changed and merge you pushed in this item.
5. Create the stack with one call. List the pull request numbers from the bottom of the stack to the top:

   ```bash
   gh api --method POST repos/{owner}/{repo}/stacks --input - <<'EOF'
   {"pull_requests": [<bottom number>, <next number>, <top number>]}
   EOF
   ```

   The response gives the stack's `number`.

   GitHub answers 422 when a pull request does not exist, or the pull requests cannot form a stack.
   A base that does not match the head below it is one cause.
   On any refusal, stop and report GitHub's message. The create call changed nothing, but report every base you changed and merge you pushed in item 4, because they stay on GitHub.
   Setting each base alone does not make a stack, so never report the pull requests as stacked without this call.
6. Read the stack back, as [Read a stack back](#read-a-stack-back) says.

## Add pull requests to the top

1. Find the stack: `gh api 'repos/{owner}/{repo}/stacks?pull_request=<number of any pull request in it>'`. The stack's `pull_requests` list runs from the bottom up, so the last one is the current top.
2. Open the new pull requests and line up their bases, as items 2 to 4 above say. The first new pull request's base must be the head branch of the current top.
3. Add them, listed from the current top upward:

   ```bash
   gh api --method POST repos/{owner}/{repo}/stacks/<stack number>/add --input - <<'EOF'
   {"pull_requests": [<first new number>, <next new number>]}
   EOF
   ```

   GitHub answers 409 when another request is changing the stack. Wait 30 seconds, then try again, up to three times. Then stop and report it.
   GitHub answers 422 when a pull request cannot be added, such as when its base does not match the current top's head. Stop and report GitHub's message.
4. Read the stack back.

## Read a stack back

```bash
gh api repos/{owner}/{repo}/stacks/<stack number>
gh api repos/{owner}/{repo}/pulls/<number> --jq .stack
```

The first command lists the stack's trunk, as `base.ref`, and its pull requests from the bottom up, with each one's state and draft state.
The second prints a pull request's stack number, the stack's size, and the pull request's position, counted from 1 at the bottom.
If it prints nothing or `null`, that pull request is not in a stack.
Run the second command for every pull request, and report what it prints.

## Update the stack after a change lower down

Commit the change on its own branch, and push it.
Run `git fetch origin`, so `origin/<base>` and each `origin/<branch>` are GitHub's current commits.
Then, from that branch upward, merge each branch into the one above it, and push each one:

```bash
git switch <branch above>
git merge --no-edit origin/<branch below>
git push origin <branch above>
```

When the trunk moves, merge `origin/<base>` into the bottom branch first, then work up the same way.
If a merge conflicts, run `git merge --abort` and stop before the next branch. Report the branch, the commits, and the files that conflict.
No base changes, so the stack on GitHub stays as it was.

## Unstack

Unstack only when the request asks. A request to remove pull requests from the top of the stack is the request to unstack and rebuild without them. So is a request to change a feature stack into a two-step stack, or back. For a reorder, a rename, or a removal lower down, read the end of this section first, because the REST path stops before it unstacks.

```bash
gh api --method POST repos/{owner}/{repo}/stacks/<stack number>/unstack
```

The call removes every unmerged pull request from the stack.
GitHub leaves in place any it cannot remove, such as one queued for merge, and answers 200 with what remains.
When none remains, GitHub dissolves the stack and answers 204.
GitHub answers 409 when another request is changing the stack. Wait 30 seconds, then try again, up to three times. Then stop and report it.
GitHub answers 422 when it cannot unstack, such as when every pull request in the stack is locked.
On 422 or any other refusal, stop and report GitHub's message. Do not create the stack again.
The branches and pull requests stay.

To remove pull requests from the top, unstack, then create the stack again without them.
A reorder, a rename, or the removal of a pull request lower down rewrites branches that are on GitHub.
The REST path never rewrites them. So stop before you unstack, and report that the change needs `gh stack`, as the [reference on restructuring a stack](restructuring.md) says.

Removing the feature PR from the bottom of a feature stack, to make a two-step stack, rewrites no branch. The bottom ticket branch already sits on the feature branch. So that removal does not stop.

## Merge

`gh stack merge` needs GraphQL, so the REST path merges nothing.
When the request asks for a merge, stop before it.
Report that the person can press Merge on the top pull request. That merges every pull request below it too, unless a required check fails partway or a merge queue splits them, as step 9 of SKILL.md says. Afterwards, read the stack back and check each pull request's state. Report also that `gh stack merge` works where GraphQL works.
