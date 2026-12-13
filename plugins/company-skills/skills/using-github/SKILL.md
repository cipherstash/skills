---
name: using-github
description: "Supports other company skills with the one copy of their GitHub rules and scripts: how to reach GitHub, what to do when a call fails, how to check signatures and push, and the scripts that read pull requests, check out their code, resolve threads, and guard force-pushes. Load it only when another skill names it. Not for a request about GitHub itself, such as opening a pull request (authoring-pull-requests), filing an issue (filing-github-issues), reviewing (review-pr), or stacking (stacking-pull-requests)."
user-invocable: false
---

# using-github

The GitHub rules and scripts that other company skills share. This skill has no outcome of its own. The skill that loaded it says what to do, and these rules say how. With no other skill at work, choose the skill for the request from the list in the description, and do nothing from here.

Find the directory this skill loaded from, and call it `<skill dir>`. Another skill reaches the same scripts at `<its own skill dir>/../using-github/scripts/`.

## Reach GitHub

- Use `gh api` over REST for every GitHub call. `gh` is a prerequisite, authenticated for the repository. Where `gh` is missing, stop and say so by name. Use no GitHub MCP (Model Context Protocol) server.
- Use GraphQL only for these, and say what you do on a route refusal:
  - reading and resolving review threads
  - marking a draft pull request ready for review with `gh api graphql`, when the request asks for it. On a route refusal, stop and report that the pull request is still a draft
  - links that REST and a `Closes` line cannot handle, including reading, adding, or removing one
  - `gh stack`
- A bare pull request number means the repository at the clone's `origin` remote. A full URL overrides it. Run the scripts from inside the person's clone, never from a skill's directory: that directory can be in a clone of another repository, and the number would then mean that repository's pull request. With neither a number nor a URL, stop and say the pull request is missing.
- Name the host on every call, with `--hostname <host>` after the endpoint.
- Name the pull request you resolved, by its URL, in the report.
- Create and edit pull requests, issues, and comments with plain `gh api` commands, never from a script. A person's permission rules match the command's text.

## When a call fails

| What happened | What to do |
| --- | --- |
| Access refusal: the login lacks permission or its token has expired, such as HTTP 401, 403 or 404 | Stop and report GitHub's error. Never switch to another route, account, or token |
| Denied action: a person, or a permission rule on the host, says no | Stop there. Never reach the same result another way |
| A temporary failure on a read, such as HTTP 502 or a network error | Try the read once more. The scripts do this themselves |
| A temporary failure on a write | Check whether the write landed before you repeat it |
| Route refusal: the error says that a route is unavailable in this session, such as “GitHub GraphQL is not available”, which can also come as HTTP 403 | Follow the calling skill's fallback for that operation. Where it gives none, stop and report the limitation |

Tell a route refusal from an access refusal by the error's text, not its status.

Run no `gh auth status` first. That check can fail in a cloud session where `gh` works, so the first real call is the test.

Never wait for a person. A stop takes no further action, and reports what you found, what you had already done, and what would let the run go on.

## Scripts

Each needs Python 3.9 or later. `--help` prints the full contract: every field, and what each exit status means. Each prints its result only when it is complete. On a non-zero exit, report the error.

| Script | What it does | Writes to GitHub |
| --- | --- | --- |
| `read.py` | Reads a pull request (`pr`), a repository's pull requests (`prs`), review feedback (`feedback`), reviews (`reviews`), comments (`comments`), and check runs (`checks`), to the last page. Needs `gh` 2.48 or later | No |
| `checkout.py` | Finds the default branch (`default-branch`) and the merge base (`merge-base`), and makes a worktree for reading a pull request's code (`read`) or changing it (`change`) | No |
| `resolve_threads.py` | Resolves review threads, after checking the pull request's head and any new replies. Needs `gh` 2.48 or later | Yes |
| `guard_push.py` | Force-pushes one branch (`push-branch`) or a stack (`push`, `submit`, `sync`) over recorded commits only | Yes |

For example:

```bash
python3 "<skill dir>/scripts/read.py" feedback 42
python3 "<skill dir>/scripts/checkout.py" read https://github.com/cipherstash/skills/pull/42 --path "<new directory>"
```

## Worktrees

- Never check out, stash, reset, or clean the person's working tree. Read or change a pull request's code in a worktree from `checkout.py`.
- `checkout.py` reports `created`. When it is true, this run made the worktree. When `checkout.py` fails and its error says that this run created a worktree or a branch, those are this run's too.
- Once nothing in a worktree this run made is needed, run `git -C "<path>" status --porcelain --ignored`. If it lists a file this run did not make, such as an ignored `.env`, leave the worktree and report its path: removal deletes ignored files without a warning. Otherwise run `git worktree remove "<path>"`, without `--force`. If Git refuses, leave the worktree and report its path.
- `checkout.py change` also reports `branchCreated`. When it is true, this run made the local branch. After you remove the worktree, delete that branch, or a later `change` stops on its old commits once the author rewrites the pull request. This deletes it only when the remote branch has all its commits:

  ```bash
  git fetch --quiet --no-tags "<pushRemote>" "refs/heads/<pushBranch>" &&
    git merge-base --is-ancestor "refs/heads/<branch>" FETCH_HEAD &&
    git branch -D "<branch>"
  ```

  If it fails, leave the branch and report its name.
- When `created` is false, the worktree was there before. Leave it as you found it, unless the calling skill says that it is this run's to use.
- When `checkout.py` stops because another worktree has the branch, report that worktree's path. Never get past it with another clone.

## Signatures

Every commit a skill pushes is signed. Before each push, read `git log --format='%h %G? %an %s' <merge base>..HEAD`:

- `N` is unsigned. Sign it when it is your own new commit. Stop when it is someone else's.
- `U` and `E` are signed with a key this machine cannot verify. Leave them alone.
- `B`, `X`, `Y`, and `R` go in the report.

When signing fails, stop and report the error. Never push unsigned commits, and never turn signing off.

## Pushes

Push new commits to a branch with a plain `git push <remote> HEAD:refs/heads/<branch>`. Force-push only when the calling skill rewrites a branch, and always over a recorded commit:

1. Before the first edit or rewrite, record the branch's commit on the remote: `python3 "<skill dir>/scripts/guard_push.py" record <branch> > "<lease file>"`. It stops when the local branch lacks that commit.
2. Rewrite the branch.
3. Push with `python3 "<skill dir>/scripts/guard_push.py" push-branch "<lease file>"`. For a fork, pass `--remote` and `--source` to both commands, with `pushRemote` and `branch` from `checkout.py change`, and `pushBranch` as `<branch>`.

A refused push means the remote branch no longer has the recorded commit. Stop, and report the recorded commit and the branch's commit now. Never record again to get past it. Never use a bare `--force` or a bare `--force-with-lease`: a fetch in between makes the bare lease accept someone else's commit.

stacking-pull-requests gives the steps for a stack.
