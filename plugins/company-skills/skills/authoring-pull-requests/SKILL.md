---
name: authoring-pull-requests
description: "Takes finished work from the working tree to a draft pull request on a CipherStash GitHub repository: branch, signed commits, the repository's own checks, and a plain-language PR body. Use when committing work, opening or updating a pull request, adding a fix loop's commits to an open pull request's branch, writing a PR title or body, re-signing or rebasing a branch with an open PR, or asked to ship work or push it up for review. Not for fixing or auditing review findings (review-fix, review-audit), filing GitHub issues (filing-github-issues), or a stack of pull requests that each need the one below (stacking-pull-requests)."
---

<!-- Generated from templates/skills/authoring-pull-requests/SKILL.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# authoring-pull-requests

Turn finished work into a branch, signed commits, and a draft pull request a reviewer new to CipherStash can follow. These are company-wide rules. A repository's own checklist adds to them; it never loosens them.

## Inputs

- **The work**: uncommitted changes or local commits in the user's repository.
- **The issue** it serves, if any: a GitHub issue number or URL, from the request or the conversation. When an issue is mentioned but not named, proceed without one, and say in the report that no issue was linked and why.
- **Ready or draft**: draft unless the request explicitly says "open it ready" or "mark it ready".
- **An existing PR** for the branch, if one is open: update it rather than opening a second.

If there is nothing to commit and no unpushed commits, and the request asks for nothing else, such as marking a PR ready, stop and say so.

Invoking this skill is the request to commit, push, and open or update the pull request. The skill never waits for a person. Some steps would lose work or push unsigned commits. Instead of those, the skill stops. It takes no further action, and reports what it found, what it did, and what would let it go on.

## Tools

Reach GitHub only with `gh api`, GitHub's REST API through the `gh` command line tool (ADR 0026). `gh`, authenticated for the target repository, is a prerequisite. Use no other GitHub tool or connector, even when the host offers one, and no other `gh` command. Make no GraphQL call, unless this skill gives its command. Run no `gh auth status` check first: it can fail where `gh` works, so the first real call is the test.

Run each write as one plain command, with no heredoc, redirection, variable, or other command joined to it. A host's permission rules can then match it.

Some calls do not go through. The first three cases below are stops: make no more GitHub calls, and report what was done and what was not. They stop only a step that calls GitHub, so a request that needs Git alone still finishes:

- **`gh` is missing.** Stop and name `gh` as the missing tool.
- **Access refusal.** GitHub turns the call down because the login lacks the access: a 401, a 403, or a 404 for the target repository itself. A 404 for something else is an answer, such as a label that does not exist. On a refusal, stop and report GitHub's error as it stands. Never try another route, account, or token.
- **Denied action.** A person, or a permission rule on the host, says no to the command. Stop, and never reach the same result another way, such as with another tool, another spelling of the command, a script, or another agent.
- **Temporary failure.** The call meets a 5xx or a network error. Retry a read once, then stop. Never repeat a write before you check whether the first one landed, with the read named below for that write.

Use `git` for branches, commits, and pushes, and these commands for GitHub:

- Find the branch's open PR: `gh api --method GET repos/<owner>/<repo>/pulls -f state=open -f 'head=<owner>:<branch>'`
- Check which repository `{owner}` and `{repo}` stand for: `gh api repos/{owner}/{repo} --jq .full_name`
- Open a PR: `gh api --method POST repos/{owner}/{repo}/pulls -f 'title=<title>' -f 'head=<branch>' -f 'base=<base>' -F draft=true -F body=@<run directory>/body.md`
- Edit a PR: `gh api --method PATCH repos/<owner>/<repo>/pulls/<number> -f 'title=<title>' -F body=@<run directory>/body.md`
- Close a PR, only when the request asks: `gh api --method PATCH repos/<owner>/<repo>/pulls/<number> -f state=closed`
- Comment: `gh api --method POST repos/<owner>/<repo>/issues/<number>/comments -F body=@<run directory>/body.md`
- Read the comments: `gh api --paginate 'repos/<owner>/<repo>/issues/<number>/comments?per_page=100'`
- Read a PR's draft state and node id: `gh api repos/<owner>/<repo>/pulls/<number> --jq '{draft, node_id}'`
- Mark a draft ready, only when the request asks: `gh api graphql -f 'query=mutation($id: ID!) { markPullRequestReadyForReview(input: {pullRequestId: $id}) { pullRequest { isDraft } } }' -f id=<node id>`

In the command that opens a PR, keep `{owner}` and `{repo}` as written, so that one host permission rule covers every repository. `gh` fills them in from the clone, so run the check above in it first. When the check prints another repository, or `gh` cannot fill them in, write the target's own names in the command that opens the PR: `repos/<owner>/<repo>/pulls`.

Write each body to `<run directory>/body.md` first. `<run directory>` is a new directory under `.scratch/authoring-pull-requests/` at the working tree root, with `*` in its `.gitignore`, or one from `mktemp -d` outside a working tree. Use its absolute path, and remove the directory when the run ends.

To check whether a write landed after a temporary failure, find the open PR again for one you opened or edited, read the comments for one you posted, and read the draft state for a PR you marked ready.

## 1. Branch

1. Find the default branch name: `git symbolic-ref --short refs/remotes/origin/HEAD` prints `origin/<name>`; strip the `origin/`. If `origin/HEAD` is not set, use `git remote show origin` (its `HEAD branch:` line) or the repository's settings. Call the bare name (for example `main`) `<base>` below, run `git fetch origin <base>`, and compare against `origin/<base>` so a stale local branch never widens the range.
2. Never commit to `<base>`. If you are on it, create a branch first.
3. Name the branch as a type-prefixed slug: `feat/…`, `fix/…`, `docs/…`, `chore/…`, `refactor/…`, `test/…` — for example `fix/prisma-null-ciphertext`. Reuse the current branch when it is already a feature branch for this work.

## 2. Commits

- Subject: `type(scope): imperative summary`, conventional-commit style — `fix(prisma): reject null ciphertext before insert`. Use the scope names the repository's history already uses (`git log --oneline -20`).
- Body: explain **why** the change is needed and the **mechanism** of the fix. Do not list what changed; the diff shows that.
- Reference the GitHub issue the commit serves (`Refs #123`, or `owner/repo#123` across repositories).
- Three wording traps apply to commits as much as to PRs: write `#N` only for a real GitHub issue or PR (GitHub autolinks it, so write "step 2", not "step #2"); never mention internal Linear issue numbers (`CIP-…`), because GitHub is public; and never name a private repository anywhere on GitHub. The full wording rules are the Wording rules in the filing-github-issues skill.

### Signed commits

Every commit must be signed. Before each push, check the range:

```bash
git log --format='%h %G? %an %s' origin/<base>..HEAD
```

On a branch above the bottom of a GitHub stack, this range also lists the commits of the branches below. Re-sign a stack with stacking-pull-requests instead. The rebase below would replay the lower branches' commits onto `<base>`.

- `N` means unsigned.
- `U` means signed with a key that is not trusted. `E` means signed with a key that is not in the local keyring. This machine cannot fully verify `U` or `E` commits. Leave them alone.
- Report any `B`, `X`, `Y`, or `R`.

Re-sign only when every commit in the range is yours, or the user's work on this branch, and never on the path in [Adding commits to an existing pull request](#adding-commits-to-an-existing-pull-request). If the range holds anyone else's commits, stop: rewrite and push nothing, and report each of those commits with its author. A request that explicitly says to re-sign them would let the skill go on. To re-sign, pass the signing flag explicitly, because `--force-rebase` alone keeps commits unsigned unless `commit.gpgsign` is set:

```bash
git rebase --force-rebase --gpg-sign origin/<base>
git log --format='%h %G? %s' origin/<base>..HEAD   # confirm no N remains
git push --force-with-lease
```

Always `--force-with-lease`, never bare `--force`. If signing itself fails (no key configured, agent locked), stop and report the error. Never push unsigned commits or disable signing.

## 3. Before opening the PR

1. If the repository has its own PR checklist (CONTRIBUTING.md, AGENTS.md, a repo-local skill), follow it — it adds to these rules. Read it from the file each time; do not work from memory.
2. Run the repository's own lint, build, and test commands, found in that checklist, the README, the package manifest, `Makefile`, or `justfile`. Do not assume a toolchain (`pnpm`, `cargo`, `mise`, …) the repository does not use. Scope them to the changed package when the repository supports it.
3. If a check fails, fix it, or record the failure for the Verification section. Never omit it.
4. Look for a PR template (`.github/pull_request_template.md` or `.github/PULL_REQUEST_TEMPLATE/`). If one exists, fill it in, mapping the sections below onto its headings.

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

1. Push the branch (`git push -u origin <branch>`) after the signature check passes.
2. Find the branch's open PR.
3. No PR: check the placeholders, then open one with `draft=true`. Use `draft=false` only when the request explicitly said to open it ready.
4. An open PR: edit its title and body when the change alters what they describe.
5. Force-pushing a branch with an open PR is fine (rebases, re-signing), except on the path in [Adding commits to an existing pull request](#adding-commits-to-an-existing-pull-request), which never rewrites a branch. When the rewrite changes more than commit hashes, say what changed in a PR comment.
6. Mark an open draft ready only when the request asks, after every other step. Read the draft state first: a PR that is not a draft needs nothing. REST cannot do this step, so it uses GraphQL. If the host refuses GraphQL, such as with "GitHub GraphQL is not available", stop and report that the PR is still a draft. Try no other route.

## Adding commits to an existing pull request

Another skill's run, such as `review-fix-loop`'s integration step, can hand over a worktree with fixes in it, detached at a pull request's head commit, and name the pull request, its head branch, the remote it pushes to, and the files to commit. The request is to add those fixes to that pull request as new commits. Sections 1, 4 and 5 do not apply: the branch exists, the pull request is open, and its title and body are not this path's to change.

1. Check that `HEAD` is the head commit the caller named. Run the repository's own checks on the combined tree, as section 3 says. A check that fails only with the fixes in place is a stop: commit and push nothing, and report the failing output. A check that fails the same way without them is reported and does not stop the push.
2. Commit the files the caller listed, by path, as signed commits under section 2's rules. Check that `git log --format='%h %G? %s' <head commit>..HEAD` shows no `N`. A signing failure is a stop: report the error and leave the changes in the worktree.
3. Push with `git push <remote> HEAD:refs/heads/<branch>`. Never force-push, rebase or re-sign: this path only adds commits on top of what the branch holds, so no one else's commit is rewritten. If the push is refused because the branch has commits the worktree lacks, push nothing more: run `git fetch <remote> <branch>`, keep the commits as step 4 says, and report the refusal with the branch's new tip. The caller checks its fixes against the commits it lacks, and runs this path again from a worktree at that tip.
4. Read back what the branch holds with `git ls-remote <remote> refs/heads/<branch>`. When it is `HEAD`, report that sha as the pushed commit. Otherwise, after a refused push, a failed check, or no reply, the skill keeps the commits on a local branch with `git branch <name> HEAD`, using the name the caller gave, and reports that branch, its commits, and why they were not pushed. It never reports a commit as pushed that it did not read back.

## Boundaries

- Do not merge or close a PR unless the request asks.
- Do not mark an open draft ready for review unless the request asks.
- Do not fix review findings or reply to review comments here; fixing them is review-fix, and auditing them is review-audit.
- Do not file issues here; that is filing-github-issues.
- Pull requests that build on each other go in a GitHub stack. Follow stacking-pull-requests for those. It uses these rules for each pull request.

## Report

Give the branch, the commit subjects with their signature status, the pushed commit read back or the local branch that keeps unpushed commits, the checks run and their results, and the PR link with its draft state. Name anything skipped, failed, or left for the user, and any issue mentioned but not linked. After a stop, give the reason and what would let the skill go on.
