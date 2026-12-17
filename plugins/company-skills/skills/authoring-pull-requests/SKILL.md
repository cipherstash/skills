---
name: authoring-pull-requests
description: "Publishes signed work as draft pull requests and builds and maintains GitHub stacks. Use when opening or updating a PR, publishing fix-round commits, re-signing a branch, or creating, extending, syncing, restructuring or merging a stack. For fixing review findings use review-fix."
---

<!-- Generated from templates/skills/authoring-pull-requests/SKILL.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# authoring-pull-requests

Use the operation the request names. Follow the repository’s PR checklist for its checks, conventions and template.

## Choose the operation

- **Publish one branch:** follow the steps below. Preserve its existing PR base and stack membership. A push to one member authorizes changes to that branch alone. Report dependent PR conflicts and leave sibling refs in place.
- **Publish a fix round:** go directly to [Adding commits to an existing pull request](#adding-commits-to-an-existing-pull-request).
- **Work on the stack:** for a requested stack creation, extension, sync, re-signing of the line, restructure or merge, follow [Stack operations](references/stack.md). Use the [stack REST commands](references/rest.md) for publication and membership, [restructuring](references/restructuring.md) for reordered or re-signed branches, and [GitHub stack behavior](references/github-behavior.md) for merge or queue questions.

## Inputs

- **The work**: uncommitted changes or local commits in the user's repository.
- **Repository**: Use the repository named in the request. A URL or `host/owner/repo` supplies its host; a plain `owner/repo` uses the requested host, defaulting to `github.com`.
  Otherwise resolve the clone’s default target:
  From the target clone, run `python3 "<skill dir>/../using-github/scripts/checkout.py" origin`. Use the returned `host`, `owner` and `name` for that clone.
- **The issue** it serves, if any: a GitHub issue number or URL, from the request or the conversation. When an issue is mentioned but not named, proceed without one, and say in the report that no issue was linked and why.
- **Ready or draft**, for a PR this run opens: draft unless the request explicitly says "open it ready" or "mark it ready".
- **An existing PR** for the branch, if one is open: update it rather than opening a second.

If there is nothing to commit and no unpushed commits, and the request asks for nothing else, such as marking a PR ready, stop and say so.

For a title, body or read-only request, return the requested result. For publication, commit and push the named work and open or update the PR. On a stop, report what happened and what would let the run resume.

Read [PR writes and wording](references/pr-body.md) when finding, opening or editing an individual PR. Run shared scripts with Python 3 from the target clone. Resolve abbreviated script names under `<skill dir>/../using-github/scripts/`.

## GitHub wording

These rules apply to everything written on GitHub for a CipherStash repository: issues, pull requests, comments, commit messages, and closing and reference lines.

- Write `#N` **only** for a real GitHub issue or pull request. GitHub autolinks every `#N`, so "step #2 of the plan" links to issue 2. Write "step 2" or "item 3" instead.
- **Never** reference internal Linear issues (`CIP-…` numbers) anywhere on GitHub. Linear is private and some repositories are public. GitHub references are fine.
- **Never** name a private repository anywhere on GitHub, including in an `owner/repo#N` reference or a `Closes owner/repo#N` line. The name alone can reveal unreleased work. A reference within the same repository, such as `#N`, names no other repository and needs no check. Before naming any other repository, check its visibility with `gh api repos/<owner>/<repo> --hostname <host> --jq .private`:
  - `false`: the repository is public. Name it, and use `owner/repo#N` for its issues and pull requests.
  - `true`: the repository is private. Leave its name out.
  - A 404 or any other error: you cannot check, so the visibility is unknown. Leave the name out.

  When a name is left out, go on with the rest of the text. In your report, outside GitHub, name each reference or link you did not write and why.

## 1. Branch

A full PR URL selects its host and repository. For a named repository and PR number, construct the full PR URL using the supplied host (default `github.com`). For a bare number alone, the shared PR scripts resolve `origin` from the person's clone, never from a skill's directory. Outside that clone, supply the full PR URL.

1. For a named PR, resolve `read.py pr <PR>` before editing. Record its current base, head SHA, head repository and branch. Verify this worktree is on the local branch for that head and contains the published tip (`git merge-base --is-ancestor <PR head SHA> HEAD`). Confirm the push destination is that head repository, including for a fork. On mismatch, stop and report the worktree and both heads.
2. For a new PR, use the requested base, stack parent or trunk. With none supplied, use the branch from `python3 "<skill dir>/../using-github/scripts/checkout.py" default-branch`. Reuse the current feature branch for this work or create a type-prefixed branch, such as `fix/prisma-null-ciphertext`. Keep commits off the default and base branches.

## 2. Commits

- Subject: `type(scope): imperative summary`, conventional-commit style — `fix(prisma): reject null ciphertext before insert`. Use the scope names the repository's history already uses (`git log --oneline -20`).
- Body: explain **why** the change is needed and the **mechanism** of the fix. Do not list what changed; the diff shows that.
- Reference the GitHub issue the commit serves (`Refs #123`, or `owner/repo#123` across repositories).
- Follow [GitHub wording](#github-wording) in commit messages as in pull requests.

### Signed commits

Create signed commits with `git commit -S`. For an existing PR use `checkout.py merge-base <PR>` so the base comes from the PR’s repository. Otherwise get the merge base with `python3 "<skill dir>/../using-github/scripts/checkout.py" merge-base --base <base>`.

Only for a requested single-branch rewrite, verify that the commits to rewrite are yours. Then capture the lease:

Before the first edit or rewrite, record the remote tips with `python3 "<skill dir>/../using-github/scripts/guard_push.py" record <branch> > '<lease file>'`. Keep these original leases through publication.

For a fork, pass the same `--remote <push remote> --source <local branch>` to both guard commands. To re-sign your own range use `git rebase --force-rebase --gpg-sign <merge base>`. Check the rewritten range before publication.

Before pushing, run `python3 "<skill dir>/../using-github/scripts/signatures.py" <merge base> HEAD` in the worktree. Stop on failure. Preserve `U` and `E` signatures and report `B`, `X`, `Y` or `R`.

## 3. Before opening the PR

1. If the repository has its own PR checklist (CONTRIBUTING.md, AGENTS.md, a repo-local skill), follow it — it adds to these rules. Read it from the file each time; do not work from memory.
2. Check the change, as [Checks](#checks) says. Find the test command in that checklist, the README, the package manifest, `Makefile`, or `justfile`. Do not assume a toolchain (`pnpm`, `cargo`, `mise`, …) the repository does not use.
3. If a test fails, fix it, or record the failure for the Verification section. Never omit it.
4. Look for a PR template (`.github/pull_request_template.md` or `.github/PULL_REQUEST_TEMPLATE/`). If one exists, fill it in, mapping the sections below onto its headings.

### Checks

- Local checks cover the changed code and any commands the repository's checklist requires before a push.
- CI verifies the full suite on the pushed commit. A local full-suite run is needed only when the repository explicitly requires one.
- Report failing checks that remain open and name what CI left unverified when it ran only part of the suite or did not run.

## 4. Publish or update

For a requested rewrite, use the recorded lease:

Publish with `python3 "<skill dir>/../using-github/scripts/guard_push.py" push-branch '<lease file>'`. Use the verified tips it returns. On refusal, stop and compare the recorded and current remote tips.

For an ordinary publish:

From the worktree, push with `git push <remote> HEAD:refs/heads/<branch>`.
Compare the SHA from `git ls-remote <remote> refs/heads/<branch>` with the local `HEAD`. Report publication only on a match. On refusal or an unverified tip, preserve the local commits and report the error and observed tip.

1. Find the branch's open PR.
2. No PR: open one with `draft=true`. Use `draft=false` only when the request explicitly said to open it ready.
3. An open PR: edit its title and body when the change alters what they describe.
4. Use a guarded rewrite only when the request covers rebasing or re-signing, except on the path in [Adding commits to an existing pull request](#adding-commits-to-an-existing-pull-request), which never rewrites a branch. When the rewrite changes more than commit hashes, say what changed in a PR comment.
5. This skill cannot mark an open draft ready. When the request asks for that, do every other step, then read the draft state. If the PR is still a draft, report that, with its link, and say that a person marks it ready on the pull request page. Try no call that would change it.
6. After opening or updating the PR, read CI once for the pushed commit. Report failing, pending and passed checks using the latest result for each check or status context. Name any expected checks that are missing or skipped. If none have reported, say the suite is unverified. Return the PR URL, pushed SHA and observed check results immediately. A calling fix loop owns the wait and final verdict.

Read all pages of check runs and commit statuses for the pushed SHA with `gh api --paginate repos/<owner>/<repo>/commits/<sha>/check-runs --hostname <host>` and `gh api --paginate repos/<owner>/<repo>/commits/<sha>/statuses --hostname <host>`. If CI is unreadable, return the verified push and report CI as unverified.

## Adding commits to an existing pull request

Start in the supplied worktree, detached at the named PR head. Take the remote, head branch, file list and local recovery branch name from the caller.

1. Compare `git rev-parse --verify HEAD` in the target worktree with the supplied audited commit. On mismatch stop before committing or pushing and report both commits.
   Run the local tests for the changed code and required pre-push checks. Reuse results only for the exact combined tree. Stop on a new failure and report any pre-existing failure.
2. Stage the listed paths by name. Use `git commit -S --only -- <paths>` so unrelated staged files stay out of the commit.
   Before pushing, run `python3 "<skill dir>/../using-github/scripts/signatures.py" <starting head> HEAD` in the worktree. Stop on failure. Preserve `U` and `E` signatures and report `B`, `X`, `Y` or `R`.
3. From the worktree, push with `git push <remote> HEAD:refs/heads/<branch>`.
   Compare the SHA from `git ls-remote <remote> refs/heads/<branch>` with the local `HEAD`. Report publication only on a match. On refusal or an unverified tip, preserve the local commits and report the error and observed tip.
4. Never force-push, rebase or re-sign on this path. On an unverified push, preserve the commits with `git branch <recovery branch> HEAD`. On a non-fast-forward refusal, fetch the new tip. Report the branch, commits, observed tip and error so the caller can retry from the new head.
5. Read CI once for the verified head. Return the PR URL, pushed SHA and observed status to the caller and release the publishing slot while the caller verifies CI and checks the PR description.

## Boundaries

- Do not merge or close a PR unless the request asks.
- Do not mark an open draft ready for review, even when the request asks. Report its draft state and URL.
- Do not fix review findings or reply to review comments here; fixing them is review-fix, and auditing them is review-audit.
- Do not file issues here; that is filing-github-issues.

## Report

Give the branch, the commit subjects with their signature status, the pushed commit read back or the local branch that keeps unpushed commits, the checks run and their results, and the PR link with its draft state. Name anything skipped, failed, or left for the user, and any issue mentioned but not linked. After a stop, give the reason and what would let the skill go on.
