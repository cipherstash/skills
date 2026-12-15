---
name: authoring-pull-requests
description: "Takes finished work from the working tree to a draft pull request on a CipherStash GitHub repository: branch, signed commits, tests for the changed code, and a plain-language PR body. Use when committing work, opening or updating a pull request, adding a fix loop's commits to an open pull request's branch, writing a PR title or body, re-signing or rebasing a branch with an open PR, or asked to ship work or push it up for review. Not for fixing or auditing review findings (review-fix, review-audit), filing GitHub issues (filing-github-issues), or a stack of pull requests that each need the one below (stacking-pull-requests)."
---

<!-- Generated from templates/skills/authoring-pull-requests/SKILL.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# authoring-pull-requests

Turn finished work into a branch, signed commits, and a draft pull request a reviewer new to CipherStash can follow. These are company-wide rules. A repository's own checklist adds to them; it never loosens them.

## Inputs

- **The work**: uncommitted changes or local commits in the user's repository.
- **The target repository**: the one `origin` points at, unless the request names another. It is `<owner>/<repo>` in every command below.
- **The issue** it serves, if any: a GitHub issue number or URL, from the request or the conversation. When an issue is mentioned but not named, proceed without one, and say in the report that no issue was linked and why.
- **Ready or draft**, for a PR this run opens: draft unless the request explicitly says "open it ready" or "mark it ready".
- **An existing PR** for the branch, if one is open: update it rather than opening a second.

If there is nothing to commit and no unpushed commits, and the request asks for nothing else, such as marking a PR ready, stop and say so.

Invoking this skill is the request to commit, push, and open or update the pull request. The skill never waits for a person. Some steps would lose work or push unsigned commits. Instead of those, the skill stops. It takes no further action, and reports what it found, what it did, and what would let it go on.

## Tools

For a pull request in a stack, follow stacking-pull-requests' own GitHub setup wherever it differs from this section.

Load using-github. Run each GitHub write as one plain command with the literal target repository and host. Write the body to `<run directory>/body.md` and the title to `<run directory>/title.txt` without a trailing newline in the title. Use absolute paths in the commands.

Create a private run directory under `.scratch/authoring-pull-requests/` with `*` in its own `.gitignore`, or use `mktemp -d` outside a working tree. Remove it on every exit.

Use these commands for PR writes and fork lookup:

- Find a same-repository PR with using-github’s `read.py prs --repo <host>/<owner>/<repo> --head <branch>`. For a fork use `gh api --method GET repos/<owner>/<repo>/pulls --hostname <host> -f state=open -f 'head=<fork owner>:<branch>'`
- Open a PR: `gh api --method POST repos/<owner>/<repo>/pulls --hostname <host> -F title=@<run directory>/title.txt -f 'head=<branch>' -f 'base=<base>' -F draft=true -F body=@<run directory>/body.md`
- Edit a PR: `gh api --method PATCH repos/<owner>/<repo>/pulls/<number> --hostname <host> -F title=@<run directory>/title.txt -F body=@<run directory>/body.md`
- Close a PR, only when the request asks: `gh api --method PATCH repos/<owner>/<repo>/pulls/<number> --hostname <host> -f state=closed`
- Comment: `gh api --method POST repos/<owner>/<repo>/issues/<number>/comments --hostname <host> -F body=@<run directory>/body.md`
- Read all pages of check runs and commit statuses for the pushed SHA with `gh api --paginate repos/<owner>/<repo>/commits/<sha>/check-runs --hostname <host>` and `gh api --paginate repos/<owner>/<repo>/commits/<sha>/statuses --hostname <host>`. If CI is unreadable, return the verified push and report CI as unverified.
- Read comments with `read.py comments <PR URL>`.
- Read draft state from `read.py pr <PR URL>` (`pr.isDraft`).

When opening a PR from a fork, use `head=<fork owner>:<branch>`.

To check whether a write landed after a temporary failure, find the open PR again for one you opened or edited, and read the comments for one you posted.

## 1. Branch

1. Run `python3 <skill dir>/../using-github/scripts/checkout.py default-branch` from the clone. Use its `branch` as `<base>`.
2. Never commit to `<base>`. If you are on it, create a branch first.
3. Name the branch as a type-prefixed slug: `feat/…`, `fix/…`, `docs/…`, `chore/…`, `refactor/…`, `test/…` — for example `fix/prisma-null-ciphertext`. Reuse the current branch when it is already a feature branch for this work.

## 2. Commits

- Subject: `type(scope): imperative summary`, conventional-commit style — `fix(prisma): reject null ciphertext before insert`. Use the scope names the repository's history already uses (`git log --oneline -20`).
- Body: explain **why** the change is needed and the **mechanism** of the fix. Do not list what changed; the diff shows that.
- Reference the GitHub issue the commit serves (`Refs #123`, or `owner/repo#123` across repositories).
- Three wording traps apply to commits as much as to PRs: write `#N` only for a real GitHub issue or PR (GitHub autolinks it, so write "step 2", not "step #2"); never mention internal Linear issue numbers (`CIP-…`), because GitHub is public; and never name a private repository anywhere on GitHub. The full wording rules are the Wording rules in the filing-github-issues skill.

### Signed commits

Create signed commits with `git commit -S`. Apply the signature check in using-github before each push, using the merge base from `checkout.py merge-base --base <base>`. The addition-only path checks its range from the starting head. For a stack, use stacking-pull-requests.

To re-sign a branch's own unsigned commits, first record its remote tip with `guard_push.py record <branch>` as using-github says. Re-sign them with `git rebase --force-rebase --gpg-sign <merge base>`. After the signature check passes, use `guard_push.py push-branch <lease file>`. The addition-only path never rewrites. Stop if signing fails or the range to rewrite contains someone else’s commits.

## 3. Before opening the PR

1. If the repository has its own PR checklist (CONTRIBUTING.md, AGENTS.md, a repo-local skill), follow it — it adds to these rules. Read it from the file each time; do not work from memory.
2. Check the change, as [Checks](#checks) says. Find the test command in that checklist, the README, the package manifest, `Makefile`, or `justfile`. Do not assume a toolchain (`pnpm`, `cargo`, `mise`, …) the repository does not use.
3. If a test fails, fix it, or record the failure for the Verification section. Never omit it.
4. Look for a PR template (`.github/pull_request_template.md` or `.github/PULL_REQUEST_TEMPLATE/`). If one exists, fill it in, mapping the sections below onto its headings.

### Checks

- Local checks cover the changed code and any commands the repository's checklist requires before a push.
- CI verifies the full suite on the pushed commit. A local full-suite run is needed only when the repository explicitly requires one.
- Report failing checks that remain open and name what CI left unverified when it ran only part of the suite or did not run.

## 4. PR body

Write for a reviewer who is new to CipherStash and the repository: plain wording, product terms and acronyms explained at first use, effects stated in the user's world and not only the code's. Apply the Wording rules in the filing-github-issues skill.

Sections, in order:

- **Summary** — what and why, in two or three plain sentences. Lead with the user-visible effect.
- **Changes** — grouped by area, one line each.
- **Verification** — exactly what was run and what it showed. Be honest: state a failing, skipped, or unrun check rather than omitting it. "Ran `cargo test -p stack-core`: 214 passed" beats "should work".
- **Related** — `Closes #N` or `Refs #N` for the GitHub issues this serves; cross-repository refs in full `owner/repo#N` form. No Linear refs. `Closes #N` links the pull request to the issue only when its base is the default branch. When the base is another open pull request's branch, in a stack into the default branch, keep the line: it links the pull request once it is retargeted to the default branch. For a long-lived base, such as `next`, or when the link is needed sooner, link it with the linking-github-issues skill after you open the pull request.
- **Review notes** *(optional)* — where to look first, and anything deliberately deferred with the reason.

The PR title follows the commit-subject convention.

## 5. Open or update

1. Push the signed branch to its intended remote and ref using the using-github push convention.
2. Find the branch's open PR.
3. No PR: open one with `draft=true`. Use `draft=false` only when the request explicitly said to open it ready.
4. An open PR: edit its title and body when the change alters what they describe.
5. Force-pushing a branch with an open PR is fine (rebases, re-signing), except on the path in [Adding commits to an existing pull request](#adding-commits-to-an-existing-pull-request), which never rewrites a branch. When the rewrite changes more than commit hashes, say what changed in a PR comment.
6. After opening or updating the PR, read CI once for the pushed commit. Report failing, pending and passed checks using the latest result for each check or status context. Name any expected checks that are missing or skipped. If none have reported, say the suite is unverified. Return the PR URL, pushed SHA and observed check results immediately. A calling fix loop owns the wait and final verdict.
7. This skill cannot mark an open draft ready. When the request asks for that, do every other step, then read the draft state. If the PR is still a draft, report that, with its link, and say that a person marks it ready on the pull request page. Try no call that would change it.

## Adding commits to an existing pull request

Start in the supplied worktree, detached at the named PR head. Take the remote, head branch, file list and local recovery branch name from the caller.

1. Verify `HEAD` equals the supplied commit. Run the local tests for the changed code and required pre-push checks. Reuse results only for the exact combined tree. Stop on a new failure and report any pre-existing failure.
2. Stage the listed paths by name. Use `git commit -S --only -- <paths>` so unrelated staged files stay out of the commit. Check signatures from the starting head through `HEAD` using using-github.
3. Push with `git push <remote> HEAD:refs/heads/<branch>`. Never force-push, rebase or re-sign on this path.
4. Read back `git ls-remote <remote> refs/heads/<branch>`. Report the commit as published only if the remote tip equals `HEAD`. Otherwise preserve the commits with `git branch <recovery branch> HEAD`. On a non-fast-forward refusal, fetch the new tip. Report the branch, commits, observed tip and error so the caller can retry from the new head.
5. Read CI once for the verified head. Return the PR URL, pushed SHA and observed status to the caller and release the publishing slot while the caller verifies CI and checks the PR description.

## Boundaries

- Do not merge or close a PR unless the request asks.
- Do not mark an open draft ready for review, even when the request asks. Report it as section 5 says.
- Do not fix review findings or reply to review comments here; fixing them is review-fix, and auditing them is review-audit.
- Do not file issues here; that is filing-github-issues.
- Pull requests that build on each other go in a GitHub stack. Follow stacking-pull-requests for those. It uses these rules for each pull request.

## Report

Give the branch, the commit subjects with their signature status, the pushed commit read back or the local branch that keeps unpushed commits, the checks run and their results, and the PR link with its draft state. Name anything skipped, failed, or left for the user, and any issue mentioned but not linked. After a stop, give the reason and what would let the skill go on.
