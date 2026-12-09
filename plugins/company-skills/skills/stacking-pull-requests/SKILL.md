---
name: stacking-pull-requests
description: Builds and maintains a GitHub stack of pull requests, so pull requests that each need the code in the one below are linked and merged as one stack. Uses GitHub's gh-stack extension where it runs, and GitHub's REST API where it cannot, such as a cloud session that refuses GraphQL. Use when the user asks for a stack, a PR stack, or stacked pull requests; when splitting one change into pull requests that each need the one below; when stacking ticket PRs on a feature PR; or when updating, syncing, re-signing, restructuring, or merging an existing stack. Not for a single pull request or independent ones (authoring-pull-requests).
---

# stacking-pull-requests

Build pull requests that depend on each other as a GitHub stack.
The gh-stack extension adds the `gh stack` command.
Use it where it runs, and GitHub's REST API where it cannot, as step 1 says.
Setting each pull request's base branch to the branch below it does not make a stack.
GitHub treats each of those pull requests on its own until a `gh stack` command or a REST call links them.

This skill adds to authoring-pull-requests.
Use that skill's rules for branch names, commit messages, signed commits, the repository's checks, and each pull request's title and body.
This skill covers what changes when the pull requests form a stack.

The commands were checked against gh-stack 0.3.0 on 20 November 2026.
When checking a newer release, verify the version-specific instructions and update their pinned source links together.
On another version, run `gh stack <command> --help` to check the flags.
The facts about what GitHub does with a stack come from GitHub's documentation and changelog.
The [reference on what GitHub does with a stack](references/github-behavior.md#sources) lists the pages and the date they were checked.

## What a stack is

A stack is an object that GitHub stores.
The stack links two or more pull requests in a single line.
The bottom pull request targets the stack's trunk.
GitHub's [reference on stacked pull requests](https://docs.github.com/en/pull-requests/reference/stacked-pull-requests) says the trunk is the default branch unless you choose another, such as a release branch or a long-lived feature branch.
Each pull request above it targets the branch of the pull request below it.

A spec's ticket PRs form one stack, in one of two ways:

- **No feature branch:** `<default branch> ← PR 1 ← PR 2`. The bottom ticket PR targets the default branch.
- **With a feature branch:** `<default branch> ← feature PR ← PR 1 ← PR 2`. The feature PR is the bottom pull request, from the feature branch into the default branch.

Either way, the person presses Merge on the top pull request, and everything lands in the default branch.
Merge a spec's stack only from the top. Its bottom pull request has the spec's version bump and `Closes` lines, so it must not merge without the rest.
The workflow that builds the spec, such as implement-tickets, puts them there.

When pull requests are in a stack, GitHub:

- shows a stack map on each pull request
- applies the trunk's rules and checks to every pull request in the stack, whatever branch the trunk is, as the [reference](https://docs.github.com/en/pull-requests/reference/stacked-pull-requests) says
- merges a pull request together with every unmerged pull request below it
- rebases the rest of the stack after the bottom pull request merges

For detail on merges, CI, and GitHub's rebase, read the [reference on what GitHub does with a stack](references/github-behavior.md).

## When to use a stack

Build a stack in these cases:

- The user asks for a stack, a "PR stack", or stacked pull requests.
- You split one change into several pull requests, and each needs the code in the pull request below it.

Open independent pull requests against the default branch instead, with authoring-pull-requests.
Each branch in a stack has one branch below it and at most one above it.
A branch might need the code from two other branches.
A stack cannot hold that branch, so stop before you create anything.
Report the branch and the two branches it needs.
Say that the work must form a single line before it can be stacked.
Do not choose a split yourself.
Every branch must be in the same repository, because GitHub does not support stacks across forks.

## Never wait for a person

Invoking this skill is the request for its outcome: a stack that is built, updated, or merged as the request says.
Never ask the user a question or wait for an answer. Behave the same whether or not a person is present.
Where this skill says to **stop**, take no further action.
Report what you found, what you had already done, and what would let the run go on.
Stop when a required input is missing.
Stop also when something is unexpected and you cannot settle it without losing work.
Where an action loses nothing, take it and report it.

## Worktrees that are yours

Git refuses to check out a branch that another worktree has checked out.
gh-stack rebases such a branch anyway, as step 2 says.
`git rebase --update-refs` leaves it behind, as the [REST reference](references/rest.md#what-changes-without-gh-stack) says.
So when another worktree has a stack branch checked out, first decide whose worktree it is.

A worktree in the middle of a rebase or a bisect shows `(detached HEAD)` in `git worktree list`, but Git still holds the branch.
So run `git -C <path> status` in each other worktree that shows `(detached HEAD)`. A stack branch that it names as rebasing or bisecting counts as checked out there.

A worktree is yours when this session created it, either itself or for a subagent it started.
Examples are `git worktree add`, an Agent call with worktree isolation, and a workflow step with `isolation: 'worktree'`.
Match the path to your own command or a returned subagent's result. A path in `worktreesLeft` from an earlier run in this session counts when the worker has returned. An entry with no path cannot establish ownership.

Every other worktree is someone else's.
That includes the person's, another session's, and one an earlier session created, even under `.claude/worktrees/`.
A worktree's path or branch name never makes it yours.

When a worktree of yours has a stack branch checked out, free the branch and go on:

1. Make sure the subagent that worked in it has returned. While an agent still works in a worktree, treat the worktree as someone else's.
2. Run `git -C <path> status --porcelain`, and keep its lines for the report.
3. Run `git -C <path> switch --detach`. The worktree stays on the same commit, and Git leaves its uncommitted and ignored files where they are, so the detach loses nothing. If it fails, such as during a cherry-pick or a rebase in that worktree, stop, and report the path, the branch, and Git's message. Never abort that cherry-pick or rebase, because it may contain resolved conflicts.
4. Leave the worktree in place. Never remove, reset, clean, or stash it. `git worktree remove` deletes ignored files such as `.env`, and the other commands can discard changes.
5. Report the path, the branch it had checked out, and the lines from item 2. Say that `git worktree remove <path>` removes it once nothing in it is needed.

When someone else's worktree has a stack branch checked out, stop before you rebase, sync, push, or reset any branch.
Report the worktree's path, its branch, and `git -C <path> status --porcelain`.
The run can go on once whoever works there detaches or removes it, or the request says the worktree is yours to detach.
Do not get past this stop by working from a fresh clone or another directory.
The branch in that worktree would no longer match GitHub.
Whoever works there would find out only when their next push fails.

## Inputs

- **The repository**: the user's clone, with `origin` on GitHub.
- **The work**: the change to split, or the branches that already exist, in order from the bottom. With no branches named and no change to split, stop and report that you need the branches, in order from the bottom.
- **An existing stack**, if any: a stack number, pull request number, or branch.
- **Draft or ready**: draft, unless the request explicitly says to open or mark the pull requests ready.
- **The trunk**: the branch the bottom pull request targets. For an existing stack, it is the bottom pull request's base. For pull requests that exist but are not in a stack, it is the bottom one's current base, unless the request names a trunk. For a new stack, it is a branch the request calls the base, target, or trunk, such as "stack these with feat/42-parser as the base". A branch to be stacked is never the trunk. With none named, it is the default branch.
- **Merge method**: from the request, or from the repository's checklist. With neither, the only method the repository allows. When it allows more than one, stop before the merge and report the allowed methods, as step 9 says. Needed only to merge.
- **Signatures after GitHub's rebase**: keep GitHub's commits. Re-sign with the user's key only when the request, the project's `AGENTS.md`, or its `CLAUDE.md` says so.

## 1. Check the tools

`gh stack submit` and `gh stack merge` need GitHub's GraphQL API.
In gh-stack 0.3.0, `submit` finds and opens pull requests with GraphQL, and `merge` reads the repository's merge settings with it.
Some sessions refuse GraphQL, such as a Claude Code cloud session, and some cannot install the extension.

Use `gh stack` where it is installed, or installs, and GraphQL works.
Otherwise use GitHub's REST API, as the [reference on building a stack over REST](references/rest.md) says.
Both make the same stack on GitHub.

Read the fetch URL with `git remote get-url origin`. If it uses an SSH alias, resolve its hostname with `ssh -G <alias> | awk '/^hostname /{print $2}'`.
Shell tool calls start independently. In each call that runs `gh` or the push guard, set `origin_host` to origin’s GitHub hostname and export [`GH_REPO`](https://cli.github.com/manual/gh_help_environment) as origin’s host, owner, and repository name (strip the trailing `.git`).
For example, both `git@github.com:cipherstash/skills.git` and `https://github.com/cipherstash/skills.git` give `origin_host=github.com` and `GH_REPO=github.com/cipherstash/skills`.
`gh api` fills in `{owner}` and `{repo}` from `GH_REPO` and selects its API host separately. Pass `--hostname "$origin_host"` after the endpoint on every `gh api` call in this workflow, including the REST examples. This also targets the right host when origin is on github.com and `gh` defaults to an enterprise host.

1. Run `gh api graphql --hostname "$origin_host" -f query='{ viewer { login } }'`. If GitHub refuses it, such as with HTTP 403, use REST. Skip item 2, and install nothing.
2. Run `gh stack --version`. If the command is not found, install the extension with `gh extension install github/gh-stack`. The request for a stack is the request to install it, so do not ask. Report that you installed it. If the install fails, use REST, and report why.
3. Run `git config --type=bool --get commit.gpgsign`. `gh stack rebase`, `gh stack sync`, and the REST path all run `git rebase` on your machine. Git signs the new commits only when this command prints `true`. Without that setting, a rebase also removes signatures from the commits it replays. If the command does not print `true`, stop before any rebase and report it. On the REST path, you may still create, add to, read, or unstack a stack whose branches need no rebase.
4. Find the trunk, as **Inputs** says, and call it `<base>` below. Find the default branch as authoring-pull-requests says.

On the REST path, follow the [REST reference](references/rest.md) in place of the `gh stack` commands in steps 2 to 9.
These steps still give the rules for branch names, pull request bodies, `Closes` lines, merges, and the report.

On the CLI path, follow [GitHub's unattended setup](https://github.com/github/gh-stack/blob/main/skills/gh-stack/SKILL.md#setup):

- Before `gh stack init`, run `git config --local rerere.enabled true` so Git remembers conflict resolutions and the first run can proceed without a confirmation prompt.
- For every `gh stack checkout` and `gh stack trunk`, use the command-scoped Git settings below. These commands select the fetch remote separately from the API repository. A branch's `pushRemote` takes precedence over `remote.pushDefault`.

Set `selection_branch` to the branch whose `pushRemote` gh-stack reads to choose the fetch remote. For `checkout`, set it to the target stack's actual trunk from step 1, including a release or feature branch. When importing a remote stack, use the bottom PR's base on origin. For `trunk`, set `selection_branch` to the currently checked-out stack branch (`git branch --show-current`), which gh-stack uses when it needs to fetch a missing trunk. With `GH_REPO` set as above, run:

```bash
env GIT_CONFIG_COUNT=2 \
  GIT_CONFIG_KEY_0=remote.pushDefault GIT_CONFIG_VALUE_0=origin \
  GIT_CONFIG_KEY_1="branch.${selection_branch}.pushRemote" GIT_CONFIG_VALUE_1=origin \
  gh stack checkout <target>
```

Use the same prefix with `gh stack trunk`. Both overrides apply only to that command. If the environment already sets `GIT_CONFIG_COUNT`, keep its entries: number these two after them and raise the count by two, or they replace the settings it already gives. See [gh-stack's remote selection](https://github.com/github/gh-stack/blob/v0.3.0/internal/git/gitops.go).

Run every `gh stack` command with all of its arguments, so that it never opens a prompt or a full-screen view.
Pass `--remote origin` to `push`, `submit`, `sync`, `rebase`, and `link`.
Never run `gh stack modify`, because it works only in a full-screen view.
The [command and exit code reference](references/commands.md) lists the commands to use and avoid. The same reference explains each exit code.

## 2. Check before every rebase or push

### Record the starting tips once

Before any edit or rewrite, run `git fetch origin`. Run the bundled [push guard](scripts/guard_push.py) from the target repository with Python 3. Its installed path is `<skill dir>/scripts/guard_push.py`. Here and below, substitute the installed skill directory’s literal absolute path for `<skill dir>`. Keep the lease file in a run folder, `.scratch/stacking-pull-requests/<stack name>/`, at the root of the working tree you run in. `<stack name>` is the bottom branch's name with each `/` replaced by `-`. `git rev-parse --show-toplevel` prints that root. Before writing anything in `.scratch/`, run this command from it:

```bash
test ! -L .scratch && test ! -L .scratch/stacking-pull-requests && test ! -L .scratch/stacking-pull-requests/.gitignore && test -z "$(git ls-files -- .scratch/stacking-pull-requests)" && mkdir -p .scratch/stacking-pull-requests/<stack name> && printf '*\n' > .scratch/stacking-pull-requests/.gitignore
```

When it fails, write nothing in `.scratch/`, and edit and push nothing. Stop, and report that `.scratch/stacking-pull-requests/` is not safe to write in. The command writes `*` to `.scratch/stacking-pull-requests/.gitignore` on every run. Then the lease file is never committed and never shows as untracked. Git also leaves it in place through checkouts and rebases. The skill writes nothing else in `.scratch/`, where a person may keep their own files.

The lease file is `.scratch/stacking-pull-requests/<stack name>/lease`. A later run on the same stack may find a lease file that a stopped run kept. Before it records, that run reports the old file's `branch=OID` lines, because they are the tips from before the stopped rewrite. Then the record below writes over the file.

The guard keeps its own hook folder in the system temp directory while one guarded command runs, and removes it before it exits: the script makes it, nothing of it outlives the command, and you never write to it. The folder sits outside every checkout because the guarded command checks out and rebases branches while it runs. A branch can put files at any path in the working tree, `.scratch/` included. A hook folder there could change under the push it checks. Use the lease file's literal absolute path for `<lease file>` in every shell call:

```bash
python3 "<skill dir>/scripts/guard_push.py" record <bottom branch> <next branch> <top branch> > "<lease file>"
```

On the CLI path it reads the branch tips directly from origin. The REST path uses the explicit Git leases in its reference. For every existing remote branch it requires the local branch to contain that exact tip. If it fails, stop before rewriting or pushing and report the branch and commits. Recover a missing branch at the fetched tip, or bring the remote work into the local branch before starting over. A successful record writes one `branch=OID` line per branch to the lease file, including `branch=` for an absent branch. Keep the file across shell calls, fetches and rewrites. When a lease advances, update only that branch’s line. If you add a new stack branch, record its lease before editing it and append that entry.

Run this initial check once per branch, before changing it. A local rewrite can remove the original remote commit from its history. Keep its saved lease for the checks below.

### Checks before each rebase or push

Use the saved leases when repeating these checks before each rebase, push, submit, or sync.

1. **Other worktrees.** Run `git worktree list`. gh-stack keeps one list of stacks for the whole clone, and every worktree uses it. `rebase` and `sync` also rebase a stack branch that is checked out in another clean worktree. If another worktree has a branch of this stack checked out, follow [Worktrees that are yours](#worktrees-that-are-yours): detach it when it is yours, and stop when it is someone else's.
2. **Commits that someone else pushed.** Compare each remote tip with its saved lease.

   - Before each push, get each branch's current tip with `git ls-remote --refs origin refs/heads/<branch>`. Save that exact OID as `<fetched commit>`. If it matches the saved lease, the branch needs no reconciliation, even when a local rebase changed its history. If a recorded branch disappeared, stop and report the deletion. For a changed tip, fetch its objects, and use the saved OID throughout the checks and recovery below.
   - If a branch you recorded as absent now exists on GitHub, stop before you push and report the branch and `git log --oneline <fetched commit>`.
   - If an existing branch's commit has changed, someone else pushed to it. `git log --oneline <recorded commit>..<fetched commit>` lists their commits. Never overwrite them. Before you push, bring them into your local branch, as below.
   - First check that they added commits on top of the recorded one: run `git merge-base --is-ancestor <recorded commit> <fetched commit>`. If it fails, someone rewrote the branch on GitHub. Stop before you push, and report the branch, the recorded commit, and `git log --oneline <branch>...<fetched commit>`.
   - Then check whether your local branch still contains the recorded commit: run `git merge-base --is-ancestor <recorded commit> <branch>`. It does not when you rewrote the branch after you recorded it, such as with `gh stack rebase`, a re-sign, or a restructure.
   - If your local branch still contains the recorded commit, put your new commits on top of theirs:

     ```bash
     gh stack checkout <branch>
     git rebase <fetched commit>
     gh stack rebase --upstack --remote origin
     ```

     If the rebase conflicts, run `git rebase --abort` and stop. Push nothing, and report the branch, the commits, and the files that conflict.
     The rebase replays only your commits, so their commits keep their author and signature. If one is unsigned, the signature check in item 3 finds it. It is someone else's commit, so authoring-pull-requests' rule stops the run there before any push.
   - If you rewrote your local branch, rebasing onto theirs would bring back the old copies of your own commits. Copy only their commits onto your branch instead. If `git rev-list --merges <recorded commit>..<fetched commit>` prints anything, their commits include a merge, so stop before you push, and report the branch and those commits.
     The copies are signed with the user's key, so check their authors first with `git log --format='%h %an <%ae> %s' <recorded commit>..<fetched commit>`. If any of them is not the user's or yours, stop before the cherry-pick. Push nothing, and report each of those commits with its author. As authoring-pull-requests says, a request that explicitly says to re-sign them would let the run go on. Otherwise:

     ```bash
     gh stack checkout <branch>
     git cherry-pick <recorded commit>..<fetched commit>
     gh stack rebase --upstack --remote origin
     ```

     The copies have new commit IDs and the user's signature, and keep each author and change. If the cherry-pick conflicts, run `git cherry-pick --abort` and stop. Push nothing, and report the branch, the commits, and the files that conflict.
   - Then advance only that branch's lease to the exact `<fetched commit>` you incorporated, and run the checks again. Report each commit you brought in, and whether you rebased onto it or copied it.
   - Run every `gh stack push`, `gh stack submit`, and `gh stack sync` in this skill and its references through the guard. Each invocation uses the installed script, the operation name, and the saved lease file. For example:

     ```bash
     python3 "<skill dir>/scripts/guard_push.py" submit "<lease file>"
     ```

     The script supplies `--auto` for submit and `--remote origin` for all three operations. Run the displayed command directly so the host can match its submission permission rule. The extension can fetch again before it constructs its own leases. The guard installs a command-scoped pre-push hook that checks the remote OIDs advertised to the actual push against the saved leases. Git checks those advertised OIDs again when updating the refs. The guard preserves existing client hooks and enables the CLI's default atomic push even when `GH_STACK_NO_ATOMIC` was set. If the guard, Git, or an existing hook refuses an update, stop and report the branch and error.
   - After each push, submit, or sync, read the active local branch tips and compare them with `git ls-remote --refs origin refs/heads/<branch>`. Stop on a mismatch or a push failure in the command output, even if the command exited zero. In particular, treat `Push failed` from `sync` as a failure. Advance each lease only to the exact local OID verified as published. Keep the old lease for any branch skipped. Never advance a lease just because a later fetch observed another commit.

3. **Signatures.** Run `git log --format='%h %G? %an %s' origin/<base>..<top branch>`. Read the result as authoring-pull-requests says. To re-sign a branch in a stack, follow the [re-sign steps](references/restructuring.md#re-sign-a-branch-in-a-stack). Never re-sign with `git rebase --force-rebase <base>` on a branch above the bottom, because it replays the branches below as well.

If you push one branch yourself, use `git push origin --force-with-lease=refs/heads/<branch>:<recorded commit> refs/heads/<branch>:refs/heads/<branch>`. Leave the expected commit empty for a branch recorded as absent. Never write a bare `--force`.

## 3. Create the stack

Before you create or adopt stack branches, [record the starting tips once](#record-the-starting-tips-once). Create the stack before you write the code.
Put the code that other code depends on in the lowest branch.

First, bring your local `<base>` up to date with GitHub's.
`init` records your local `<base>` commit as the start of the stack.
The first `gh stack rebase` or `sync` replaces an out-of-date record.
Before then, the out-of-date record can cause problems if GitHub retargets the stack.

```bash
git fetch origin <base>:<base>
```

Git refuses this command when `<base>` is checked out in any worktree, including the current one.
A fresh clone usually has `<base>` checked out.
In that case, run `git fetch origin`, then run `git merge --ff-only origin/<base>` in the worktree that has `<base>` checked out.
The current worktree is yours, so run the merge there when it has `<base>` checked out, and report it. `--ff-only` refuses to replace commits, and Git refuses to overwrite uncommitted changes, so the merge loses nothing.
If the worktree that has `<base>` checked out is neither the current one nor [yours](#worktrees-that-are-yours), stop, and report its path and `git status --porcelain` from it.

Git also refuses when your local `<base>` has commits that GitHub's does not.
If Git refuses for that reason, stop, and report `git log --oneline origin/<base>..<base>`.
Never add `+` to the fetch, and never pass `--force`, because either one discards the user's commits.

Then create the first branch and the stack:

```bash
git switch --no-track -c <first branch> origin/<base>
gh stack init --base <base> <first branch>
```

Create the first branch from `origin/<base>` yourself, so that it starts from GitHub's latest commit.
`--no-track` stops a plain `git pull` on that branch from pulling `<base>`.
Write the first part of the change and commit it.

To turn branches that already exist into a stack, update your local `<base>` as above. Then name the branches from the bottom up:

```bash
gh stack init --base <base> <bottom branch> <next branch> <top branch>
```

`init` adopts the branches that exist and creates the others.
`init` pushes nothing.
`init` leaves the current worktree on the top branch, so switch back afterwards if you need another branch.

## 4. Add a branch

Commit your changes first, then add the next branch from the top of the stack:

```bash
gh stack top
gh stack add <next branch>
```

Always name the branch.
With `-m` and no name, `add` makes a name from the date and the commit message.
That name does not follow the type-prefixed branch names.
Uncommitted changes stay in the working tree and move to the new branch.

To change a lower branch, check it out first with `gh stack checkout <branch>`.
Never commit a lower branch's change on a higher branch.

## 5. Push and open the pull requests

Open the pull requests yourself, then link them.
This order keeps the titles and bodies that authoring-pull-requests asks for.

1. Run the [checks before each rebase or push](#checks-before-each-rebase-or-push).
2. Push every branch: `python3 "<skill dir>/scripts/guard_push.py" push "<lease file>"`.
3. Open each pull request as a draft, from the bottom up, as authoring-pull-requests says, with two changes. Set each pull request's base to the branch below it, and the bottom one's base to `<base>`. In each body, give the pull request's position in the stack, and name the pull requests below and above it.
   Give every pull request a `Closes #N` line for its issue.
   GitHub reads the line only while the pull request targets the default branch, as the [page on linking a pull request to an issue](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue) says.
   - When the trunk is the default branch, the line links the bottom pull request now. It links a pull request higher up only when GitHub retargets it to the trunk, after the pull requests below it merge.
   - A merge from higher up lands several pull requests at once. GitHub does not retarget the ones above the bottom first, so their lines may close nothing. Nobody has tested this in a run.
   - When the trunk is not the default branch, no line in the stack links, and none closes its issue when the stack merges. Report each issue as not linked yet. If the trunk has its own pull request into the default branch, that merge is the one that lands the work, so that pull request's body needs every issue's `Closes` line. Add them only when that pull request is the user's own or the request allows it, and add them at the end of its body without replacing the rest. Otherwise report the lines it needs.

   After any pull request in the stack merges, check each issue as step 9 says.
   Make no other linking call, unless the person needs the links sooner, or no pull request will ever carry them: then use the linking-github-issues skill, which also covers pull requests into a branch that is not the default.
4. Link them into a stack: `python3 "<skill dir>/scripts/guard_push.py" submit "<lease file>"`. `submit` finds the open pull requests and creates the stack on GitHub. `submit` does not change their titles or bodies.
5. Check that every pull request is in the stack:

   ```bash
   gh stack view --json
   gh api repos/{owner}/{repo}/pulls/<number> --hostname "$origin_host" --jq .stack
   ```

   `gh` fills in `{owner}` and `{repo}` from `GH_REPO`, as step 1 says. The second command prints the stack number, its size, and the pull request's position. If it prints nothing, that pull request is not in a stack.

Never pass `--open` to `submit` or `link`.
That flag marks every pull request in the stack ready for review, including drafts that already exist.

If you skip the third item, `submit --auto` opens draft pull requests itself.
`submit` takes titles from the branch's commit or name, and adds a gh-stack footer to the body.
Then edit each one to meet authoring-pull-requests.

If a command exits with code 9, GitHub refused the Stacks API for the repository.
The REST path uses the same API, so do not switch to it.
Stop and report it.
Do not set the bases alone instead, because that makes no stack.

## 6. Update the stack after a change lower down

Before editing, [record the starting tips once](#record-the-starting-tips-once) if this operation has no saved leases yet.

```bash
gh stack checkout <branch to change>
# edit, then commit
gh stack rebase --upstack --remote origin
```

Then run the [checks before each rebase or push](#checks-before-each-rebase-or-push), push with `python3 "<skill dir>/scripts/guard_push.py" push "<lease file>"`, and return to the top with `gh stack top`.

If a rebase stops on a conflict, it exits with code 3 and lists the files.
Fix the files, run `git add`, then run `gh stack rebase --continue`.
To undo the whole rebase, run `gh stack rebase --abort`.

## 7. Sync when the trunk moves

If you have no saved leases for this operation, [record the starting tips once](#record-the-starting-tips-once). Run the [checks before each rebase or push](#checks-before-each-rebase-or-push), then `python3 "<skill dir>/scripts/guard_push.py" sync "<lease file>"`.
`sync` fetches, rebases the whole stack onto `<base>`, and pushes.

- If `sync` stops on a conflict, it restores every branch and exits with code 3. Run `gh stack rebase --remote origin` to repeat the rebase, and resolve the conflict. `gh stack rebase` does not push. Then run the [checks before each rebase or push](#checks-before-each-rebase-or-push) and push with `python3 "<skill dir>/scripts/guard_push.py" push "<lease file>"`.
- If `sync` prints `Sync aborted`, the local stack and the stack on GitHub have diverged, and nothing changed. `sync` still exits with code 0, so check the output for that message, then stop and report it.

## 8. After the bottom pull request merges

GitHub retargets the next pull request to `<base>`, rebases the remaining branches, and force-pushes them.
[GitHub's changelog](https://github.blog/changelog/2026-10-06-stacked-pull-requests-generally-available) says GitHub signs the commits of this rebase when the branch rules require signed commits, or when any of the original commits was signed.
Otherwise the rebased commits may be unsigned.
GitHub's commits are never signed with the user's key, so the signature check in step 2 does not show `G` for them.
That result is expected after GitHub's rebase.

Your local branches still hold the commits from before GitHub's rebase.
Keep GitHub's commits.
Use the user's signatures instead only when the request, or the project's `AGENTS.md` or `CLAUDE.md`, says to re-sign with the user's key.
Never ask which.

### Keep GitHub's commits

Nothing is pushed.
CI does not run again.

1. For each remaining branch, compare `git rev-parse <branch>` with the commit you recorded in step 2. A different commit means the branch has local work that GitHub does not have. If you have no record, such as in a new session, do not fetch first. Record each branch's `git rev-parse origin/<branch>` now, before the `git fetch origin` in item 3 below, and use it as the record. It is the commit your clone last fetched from GitHub. If something already fetched GitHub's rebase, such as an editor, that commit is GitHub's, and every local branch differs from it. So when a branch differs, compare it also with `git rev-parse origin/<branch>@{1}`, the commit before the last fetch. A branch that equals that commit has no local work, so use it as that branch's record. If any branch differs from both, or has no `origin/<branch>`, stop before any reset. Report each branch, its local commit, and the recorded one. Report also what would let the run go on: the user runs `git log --oneline origin/<base>..<branch>`, then pushes the commits worth keeping, or says in the request that the branch may be reset to GitHub's commits.
2. Run `git worktree list`. If a worktree other than the current one has a stack branch checked out, clean or not, detach it when it is yours, or stop before any reset when it is someone else's, as [Worktrees that are yours](#worktrees-that-are-yours) says. Run `git status --porcelain` in the current worktree. If it prints a line, stop before any reset, and report the lines.
3. Run `git fetch origin`. Record each remaining branch's `git rev-parse origin/<branch>` as its fetched tip for item 4.
4. For each remaining branch, run `git switch <branch> && git reset --keep <fetched tip>`. `--keep` never discards uncommitted changes. Git keeps them in the working tree, or stops if they would conflict. If either command fails, stop before the next branch, and report it. After each successful reset, verify that `git rev-parse HEAD` equals the fetched tip from item 3. On a match, update only that branch's lease to that exact OID before moving to the next branch. On a mismatch, stop and report both OIDs. Keep the old leases for branches you have yet to verify.
5. Run `gh stack view --json`, and report what it shows for each branch.

Leave the local branch of the merged pull request in place, and report that it is there.

The local record that gh-stack keeps may still list the merged branch, with the old commit IDs, until it gets GitHub's data.
That was seen in a test without GitHub, so check the output of `gh stack view --json` carefully.

### Use the user's signatures

First follow **Keep GitHub's commits** above to preserve local work and adopt the server tips. Use the leases updated after the verified resets. Re-sign from the lowest branch needing the user's signature, following the [re-sign steps](references/restructuring.md#re-sign-a-branch-in-a-stack), including their author and signature checks. Then run the [checks before each rebase or push](#checks-before-each-rebase-or-push) and `python3 "<skill dir>/scripts/guard_push.py" sync "<lease file>" --prune`.

Publishing the signed replacements starts CI again on each changed pull request.
`--prune` deletes the local branch of the merged pull request.
After the push, verify the published commits as step 2 says.

After every pull request in the stack has merged, GitHub closes the stack.

## 9. Merge only when the request asks

Do not merge a pull request in a stack unless the request asks.
When it asks, use `gh stack merge`, because `gh pr merge` cannot merge a pull request in a stack:

```bash
gh stack merge <pull request number> --yes --<method>
```

- Merging a pull request also merges every unmerged pull request below it. Do not report that all of them merged, or that none did, without checking. GitHub's pages disagree on whether the merge is all or nothing. The [troubleshooting page](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-stacked-pull-requests) says that a failure stops the merge at that pull request, and the ones below it that merged stay merged. With a merge queue, they can land in separate groups.
- Replace `<method>` with `merge`, `squash`, or `rebase`. Always pass a method. Without one, gh-stack uses the method you used last.
- Use a method the repository allows. To list the allowed methods, run `gh api repos/{owner}/{repo} --hostname "$origin_host" --jq '{merge: .allow_merge_commit, squash: .allow_squash_merge, rebase: .allow_rebase_merge}'`. Take the method from the request, or from the repository's checklist. With neither, use the method if only one is allowed, and report it. If more than one is allowed, stop before the merge, and report the allowed methods.
- `gh stack merge` refuses a draft, and exits with code 5. Stop, and report each draft pull request in the stack. Mark a pull request ready only when the request asks for that.
- Do not bypass the repository's rules. `gh stack merge --help` says that bypassing merge requirements is not supported for stacks.
- Turn on auto-merge only when the request asks for it. [GitHub's changelog of 6 October 2026](https://github.blog/changelog/2026-10-06-stacked-pull-requests-generally-available) says auto-merge for stacks was rolling out over the following weeks, so GitHub may still refuse it. If GitHub refuses, stop and report the refusal.
- Before the merge, check whether `<base>` has a merge queue. Run `gh api repos/{owner}/{repo}/rules/branches/<base> --hostname "$origin_host"`, and look for a rule of type `merge_queue`.
- With a merge queue, `gh stack merge` adds the stack to the queue, and GitHub merges it later if CI passes. Merge as the request says.
- After a merge into a queue, report the pull requests as "added to the merge queue, not merged yet". Never report them as merged. To see whether a pull request has merged, run `gh pr view <number> --json state,mergedAt`.
- After the merge, check each pull request that should have merged, as above, and report each one as merged or not.
- When the trunk is the default branch, then check the issue in each merged pull request's `Closes` line: run `gh api repos/{owner}/{repo}/issues/<N> --hostname "$origin_host" --jq .state`. Report each issue that is still open, with the pull request that should have closed it. When the trunk is not the default branch, report each issue as waiting for the trunk's own merge into the default branch.

## Restructure a stack

To reorder, rename, or remove a branch, or to re-sign a branch in the middle, follow the [reference on restructuring a stack](references/restructuring.md).

## Boundaries

- Do not merge, close, unstack, or mark a pull request ready unless the request asks. A request to reorder, rename, or remove a branch is the request to unstack and rebuild.
- Do not use the **Rebase stack** button on GitHub. The button's commits never carry the user's signature.
- Do not delete gh-stack's lock file. Exit code 8 means another `gh stack` command has taken the lock. Wait 30 seconds, then try again, up to three times. If it still exits with code 8, stop and report it.
- A single pull request, or several independent ones, is authoring-pull-requests.
- Do not fix review findings here. review-fix fixes them on the pull request's branch. This skill then rebases the branches above it, as step 6 says. On the REST path, it rebases them with `git rebase --update-refs`, as the [REST reference](references/rest.md#update-the-stack-after-a-change-lower-down) says.

## Report

Say which path you used, `gh stack` or REST, and why.

Give the stack number and each pull request from the bottom up, with its branch, base, draft state, and stack position as `gh api` reported it.
Give each branch's signature status.
Name each issue that no `Closes` line links yet, as step 5 says.
Name anything you installed or configured, such as `rerere.enabled`, each worktree of yours that you detached, any commits you brought in from GitHub and whether you merged or copied them, anything skipped, and any check you could not run.
If you stopped, say what you found, what you had already done, and what would let the run go on.

When the operation ends with every push, submit, or sync it set out to run done, the skill removes its run folder, `.scratch/stacking-pull-requests/<stack name>/`, with the lease file in it. After a stop, it keeps the run folder, because the lease file holds the tips recorded before the rewrite, and the report gives the lease file's path. It never removes `.scratch/stacking-pull-requests/.gitignore` or another stack's folder.
