---
name: using-github
description: "Supports other company skills with the one copy of their GitHub rules and scripts: how to reach GitHub, what to do when a call fails, how to check signatures and push, and the scripts that read pull requests, check out their code, resolve threads, and guard force-pushes. Load it only when another skill or the request names it. Not for a request about GitHub itself, such as opening a pull request (authoring-pull-requests), filing an issue (filing-github-issues), reviewing (review-pr), or stacking (authoring-pull-requests)."
user-invocable: false
---

<!-- Generated from templates/skills/using-github/SKILL.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# using-github

Use this skill for the calling skill’s GitHub operations. A direct request must name an operation. Run the scripts with Python 3.9+ from the target clone. Use `<skill dir>/scripts/` here and `<calling skill dir>/../using-github/scripts/` in a caller.

## Reach GitHub

Use authenticated `gh api` over REST with `--hostname <host>` after the endpoint. Run each write as one plain command for the resolved repository. Preserve the documented endpoint spelling, including literal `{owner}/{repo}` where permission rules require it, and pass the resolved hostname literally. On access refusal or a denied action, stop and report it. Retry a temporary read failure once (the shared scripts already do). After a temporary write failure, read back the result before retrying.

- Use no GitHub MCP server. Only the shared review-thread scripts handle thread resolution through other endpoints.
- A full PR URL selects its host and repository. For a named repository and PR number, construct the full PR URL using the supplied host (default `github.com`). For a bare number alone, the shared PR scripts resolve `origin` from the person's clone, never from a skill's directory. Outside that clone, supply the full PR URL.
  Stop on a missing target and report the resolved URL when available.
- Run no `gh auth status`. Use the first real call to check access. On a missing `gh`, stop and report it. Keep the same route and credentials. For an unsupported operation such as marking a draft ready, report where the person can finish it.
- Never wait for a person. On a stop, report completed work and what would let the run resume.

## Write GitHub Markdown

Write a literal Markdown body with a file editor or a quoted shell here-document. Set `body_file` to the scratch file path and choose a delimiter that does not occur on a line of its own in the body.

```sh
cat > "$body_file" <<'MARKDOWN'
The audit checked `src/price table.py:42`.
MARKDOWN
```

For dynamic Markdown, give the rendered text to a file writer as data. Keep the body out of shell command strings and unquoted here-documents. Quoting the output path alone leaves shell expansion enabled in the body.

Before posting, read the file and compare it with the intended body, including the exact markers, commit hashes and verified citations it should carry. Use the intended text from before the file write for this check. If the file differs, correct it and check it again before sending. Send the checked file with `-F body=@<file>` on the calling skill's endpoint, then read back the posted body and compare it with the checked file.

## Scripts

Use `--help` for arguments, output fields and exit status. Report a non-zero exit.

| Script | What it does | Writes to GitHub |
| --- | --- | --- |
| `read.py` | Reads a pull request (`pr`, optionally with its live base via `--fresh-base`), a repository's pull requests (`prs`), review feedback (`feedback`), reviews (`reviews`), comments (`comments`), and check runs (`checks`), to the last page. Needs `gh` 2.48 or later | No |
| `audit_snapshot.py` | Reads JSON from stdin and prints finding IDs to investigate (`plan`), verified comment sources by ID (`assignments`), reply provenance for resolved threads (`resolved-reply-sources`), or trusted answers from the saved feedback (`question-answers`) | No |
| `find_attestation.py` | Finds a matching posted review and missing replies for a pinned base and head using `--pr <PR URL>` with gh 2.48+ or saved responses with `--login` | No |
| `publish_attestation.py` | Stages and submits one guarded review-pr attestation from a prepared payload | Yes |
| `checkout.py` | Resolves the remote repository (`origin`), finds the default branch (`default-branch`) and the merge base (`merge-base`), and makes a worktree for reading a pull request's code (`read`) or changing it (`change`). Removes a clean worktree (`remove-clean`), and a local branch whose head branch has its commit (`delete-branch`). Each fetch uses a temporary ref under `refs/company-skills/fetch/`, deleted when the script exits; a leftover one is safe to delete with `git update-ref -d <ref>` | No |
| `resolve_threads.py` | Resolves review threads, after checking the pull request's head and any new replies. Needs `gh` 2.48 or later | Yes |
| `signatures.py` | Checks the outgoing commit range locally | No |
| `guard_push.py` | Pushes one branch (`push-branch`) or an atomic stack (`push-stack`) with the recorded leases | Yes |

## Worktrees

- Use `checkout.py read` or `change` for PR work. Leave the person’s checkout and pre-existing worktrees alone unless explicitly assigned. If another worktree holds the branch, report its path.
- Track `created` and `branchCreated`, including resources named in an error. Once finished with a worktree this run created, remove its own temporary files by name and run `checkout.py remove-clean <path>`. Report any remaining files, including ignored files.
- After removing the worktree, run `checkout.py delete-branch <PR>` for a branch this run created. It deletes the local branch only when the pull request's head branch contains its commit. It takes the branch names from GitHub and passes them to git as arguments, so never paste a branch name into a shell command: a fork's author chooses its head branch's name. When it stops, the branch is kept: report its name and the reason.

## Signatures

Before pushing, run `python3 "<skill dir>/scripts/signatures.py" <base> <head>` in the worktree. Stop on failure. Preserve `U` and `E` signatures and report `B`, `X`, `Y` or `R`.
Sign your own unsigned commits and check again. Stop on another author’s unsigned commit or a signing failure.

## Pushes

From the worktree, push with `git push <remote> HEAD:refs/heads/<branch>`.
Compare the SHA from `git ls-remote <remote> refs/heads/<branch>` with the local `HEAD`. Report publication only on a match. On refusal or an unverified tip, preserve the local commits and report the error and observed tip.

For an authorised rewrite, choose the branch to publish and its source. For a fork, pass `--remote <pushRemote> --source <local branch>` to both guard commands.

Before the first edit or rewrite, record the remote tips with `python3 "<skill dir>/scripts/guard_push.py" record <branch> > "<lease file>"`. Keep these original leases through publication.

After the rewrite, verify the signatures.

Publish with `python3 "<skill dir>/scripts/guard_push.py" push-branch "<lease file>"`. Use the verified tips it returns. On refusal, stop and compare the recorded and current remote tips.

If a push fails, report Git’s error and compare the recorded and current tips. Keep the original lease. If Git refuses a lease, stop. Never record a new lease to retry. For a stack, follow the atomic publication procedure in authoring-pull-requests.
