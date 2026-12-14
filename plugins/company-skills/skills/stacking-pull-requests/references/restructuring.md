# Restructure or re-sign a stack

Read this when you need to reorder, rename, or remove a branch in a stack.
Read it also when you need to re-sign commits in a branch above the bottom.

## Re-sign a branch in a stack

Do not run `git rebase --force-rebase <base>` on a branch above the bottom of a stack.
That command replays the commits of the branches below as well.
The branch then no longer starts from the top commit of the branch below it.

Re-sign from the lowest branch that has an unsigned commit.
First check that every commit you will re-sign is the user's or yours, as authoring-pull-requests says.
Check also that `git config --type=bool --get commit.gpgsign` prints `true`.
`--gpg-sign` signs only the commits of the first rebase below.
`gh stack rebase` signs the branches above only when that setting is on.

Use the saved leases for this operation. If you are starting a new one, [record the starting tips once](../SKILL.md#record-the-starting-tips-once) before the first command.
Then run:

```bash
gh stack checkout <lowest branch with an unsigned commit>
git rebase --force-rebase --gpg-sign <branch below it>
gh stack rebase --upstack --remote origin
git log --format='%h %G? %s' origin/<base>..<top branch>
```

If the lowest unsigned branch is the bottom branch, use this rebase instead of the second command:

```bash
git rebase --force-rebase --gpg-sign --keep-base origin/<base>
```

`--keep-base` keeps the branch on the same `<base>` commit.
Without it, the rebase also moves the branch onto newer `<base>` commits.
That move changes the pull request's content, and can stop on conflicts.

`gh stack rebase --upstack` replays every branch above the one you re-signed.
Then run the [checks before each rebase or push](../SKILL.md#checks-before-each-rebase-or-push) and push with `python3 "<skill dir>/../using-github/scripts/guard_push.py" push "<lease file>"`.

A test on 25 November 2026 ran this sequence on a stack of three branches, with a local remote and no GitHub.
Every commit ended up signed.
Each branch still started from the top commit of the branch below it.
The changes in each branch stayed the same.
After you run it, check every commit's signature and each pull request's diff, and report the result.

## Reorder, rename, or remove a branch

`gh stack` has no command that reorders a stack without a full-screen view.
A request to reorder, rename, or remove a branch is the request to unstack and rebuild. Do not ask first.
`gh stack unstack` removes the stack on GitHub, and `gh stack submit` force-pushes the rewritten branches in step 5.
So rewrite the branches on your machine before you unstack: a rewrite that fails then leaves the stack on GitHub as it was.

Before step 1, [record the starting tips once](../SKILL.md#record-the-starting-tips-once) if this operation has no saved leases yet. Include newly named branches in the record.
Record also each branch's local commit with `git rev-parse <branch>`, so that step 2 can put it back.
The rewrite signs the commits it copies with the user's key.
So check that every commit that the rewrite will copy is the user's or yours, as authoring-pull-requests says.
`git log --format='%h %an <%ae> %s' origin/<base>..<top branch>` lists them.
If any is someone else's, stop before step 1, and report each of those commits with its author.
A request that explicitly says to re-sign them would let the run go on.
Report every step you ran.

1. Change the branches with git. Put the commits in the new order first.
2. If the rewrite conflicts, run `git rebase --abort` or `git cherry-pick --abort`. For each branch you changed, run `git switch <branch> && git reset --keep <its recorded local commit>`. Then stop before `gh stack unstack`. Report the branch, the commits, and the files that conflict. Nothing on GitHub has changed.
3. Run `gh stack unstack`. The command removes the stack on GitHub and the local record. The branches and pull requests stay.
4. Run `gh stack init --base <base> <branches from the bottom up>`.
5. Run the [checks before each rebase or push](../SKILL.md#checks-before-each-rebase-or-push). Then run `python3 "<skill dir>/../using-github/scripts/guard_push.py" submit "<lease file>"` to push the branches and link the pull requests again.
6. Check each pull request with `gh api repos/{owner}/{repo}/pulls/<number> --hostname "$origin_host" --jq .stack`.

GitHub keeps merged and queued pull requests in their stack.
`unstack` cannot remove them.

## Link pull requests without a local record

`gh stack link <PR URL> <PR URL> ... --remote origin` creates a stack on GitHub without a local record.
Use full PR URLs for every argument, only when another tool manages the branches. Branch arguments can cause `link` to push.
Navigation commands such as `gh stack up` do not work on a stack that `link` made.
Never pass `--open` to `link`.
