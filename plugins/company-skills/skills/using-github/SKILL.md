---
name: using-github
description: "Supports other company skills with the one copy of their GitHub rules and scripts: how to reach GitHub, what to do when a call fails, how to check signatures and push, and the scripts that read pull requests, check out their code, resolve threads, and guard force-pushes. Load it only when another skill or the request names it. Not for a request about GitHub itself, such as opening a pull request (authoring-pull-requests), filing an issue (filing-github-issues), reviewing (review-pr), or stacking (stacking-pull-requests)."
user-invocable: false
---

# using-github

Use this skill for the calling skill’s GitHub operations. A direct request must name an operation. Run the scripts with Python 3.9+ from the target clone. Use `<skill dir>/scripts/` here and `<calling skill dir>/../using-github/scripts/` in a caller.

## Reach GitHub

- Use authenticated `gh api` over REST. Use no GitHub MCP server. Put `--hostname <host>` after the endpoint. Only the shared review-thread scripts handle thread resolution through other endpoints.
- A PR number selects the repository at the clone’s `origin`. A full URL selects its own host and repository. Stop on a missing target and report the resolved URL when available.
- Create or edit PRs, issues and comments with plain commands so host permission rules match the write.
- Run no `gh auth status`. Use the first real call to check access. On a missing `gh`, access refusal or denied action, stop and report it. Keep the same route and credentials. For an unsupported operation such as marking a draft ready, report where the person can finish it.
- Retry a temporary read failure once (the scripts already do). After a temporary write failure, read back the result before retrying. Never wait for a person. On a stop, report completed work and what would let the run resume.

## Scripts

Use `--help` for arguments, output fields and exit status. Report a non-zero exit.

| Script | What it does | Writes to GitHub |
| --- | --- | --- |
| `read.py` | Reads a pull request (`pr`), a repository's pull requests (`prs`), review feedback (`feedback`), reviews (`reviews`), comments (`comments`), and check runs (`checks`), to the last page. Needs `gh` 2.48 or later | No |
| `find_attestation.py` | Matches a posted review by login and reviewed head and lists missing replies from saved GitHub responses | No |
| `checkout.py` | Resolves the remote repository (`origin`), finds the default branch (`default-branch`) and the merge base (`merge-base`), and makes a worktree for reading a pull request's code (`read`) or changing it (`change`). Removes a clean worktree (`remove-clean`) | No |
| `resolve_threads.py` | Resolves review threads, after checking the pull request's head and any new replies. Needs `gh` 2.48 or later | Yes |
| `signatures.py` | Checks the outgoing commit range locally | No |
| `guard_push.py` | Pushes one branch (`push-branch`) or an atomic stack (`push-stack`) with the recorded leases | Yes |

## Worktrees

- Use `checkout.py read` or `change` for PR work. Leave the person’s checkout and pre-existing worktrees alone unless explicitly assigned. If another worktree holds the branch, report its path.
- Track `created` and `branchCreated`, including resources named in an error. Once finished with a worktree this run created, remove its own temporary files by name and run `checkout.py remove-clean <path>`. Report any remaining files, including ignored files.
- After removing the worktree, delete a branch this run created only when its published branch contains every local commit:

  ```bash
  git fetch --quiet --no-tags "<pushRemote>" "refs/heads/<pushBranch>" &&
    git merge-base --is-ancestor "refs/heads/<branch>" FETCH_HEAD &&
    git branch -D "<branch>"
  ```

  On failure, keep the branch and report its name.

## Signatures

Before each push, run `signatures.py <base> [<head>]` for the outgoing range. It reports each commit and fails on an unsigned commit. Sign your own new commits and check again. Stop on someone else’s unsigned commit or a signing failure. Leave `U` and `E` signatures in place and report `B`, `X`, `Y` or `R`.

## Pushes

Push new commits to a branch with a plain `git push <remote> HEAD:refs/heads/<branch>`. Force-push only when the calling skill rewrites a branch, and always over a recorded commit:

1. Before the first edit or rewrite, record the branch's commit on the remote: `python3 "<skill dir>/scripts/guard_push.py" record <branch> > "<lease file>"`. It stops when the local branch lacks that commit.
2. Rewrite the branch.
3. Push with `python3 "<skill dir>/scripts/guard_push.py" push-branch "<lease file>"`. For a fork, pass `--remote` and `--source` to both commands, with `pushRemote` and `branch` from `checkout.py change`, and `pushBranch` as `<branch>`.

If a push fails, report Git’s error and compare the recorded and current tips. Keep the original lease. If Git refuses a lease, stop. Never record a new lease to retry. For atomic stack publication, use `guard_push.py push-stack <lease file>` as stacking-pull-requests describes.
