<!-- Generated from templates/skills/review-fix-loop/references/fix-round.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# Fixing and publishing a round

Read this for steps 4 and 5 of [Running the rounds in this session](../SKILL.md#running-the-rounds-in-this-session): what the round sends to `review-fix`, and how its fixes reach the pull request (ADR 0024).

## What a round fixes

Fix every confirmed trusted finding about the pull request's own change and trusted CI failures caused by that change. Severity determines only the order of work. Never send pre-existing findings to `review-fix`. List findings that fail at the merge base too under their own heading in the report and summary comment, each with its stable id and source links.

A finding from an unverified author, one that needs a person's decision the audit carried, or one whose source comment is still unreadable after its retry, as [audit-and-resolution.md](audit-and-resolution.md#source-comments-the-run-could-not-read) says, is never eligible.

## The assignment

For comment findings, run `python3 <skill dir>/../using-github/scripts/audit_snapshot.py assignments` with JSON on stdin. Supply `findings` mapping eligible IDs to all their source URLs across rounds, `sources` mapping URLs to the unmodified JSON objects from successful direct REST reads for this round, and `pr` set to the canonical web URL GitHub returned for the pull request. Supply `permissions` mapping the direct sources' author logins to GitHub's collaborator permission strings, including any successful direct retries, and `automated_reviewers` listing only the review workflow accounts identified at the base commit. Use null or omit the login when its permission is unverified. The helper checks each record's GitHub URL against the requested source and pull request, then checks its REST author against the supplied permissions and reviewer accounts. Read a shared source once per round and keep the direct retry on failure. Use only returned IDs and their exact bodies and links for comment assignments. Report omitted IDs under their source or trust outcome, including partial for unverified or unreadable sources. On invalid input or failure rebuild from verified direct reads.

Select the detached checkout using [the worktree handoff](worktree-handoff.md). When it calls for a fresh checkout, use `git worktree add --detach <path> <audited head>`. That is the sha the audit report names, never a later head of the branch. Before the first scratch write in that worktree, create `.scratch/review-fix-loop/` if needed and write `*` to its `.gitignore`. Write scratch files only inside that skill directory. Write the assignment to `.scratch/review-fix-loop/pr-<number>/<run>/fix-r<round>.json` in that worktree.

The assignment is a JSON object with these fields:

- `pr`, `headBranch`, `remote`, `sha` identify the PR, its head branch, the remote that owns that branch (including a fork), and the full audited commit.
- `ids` lists the eligible stable finding IDs. `findings` gives one entry per ID with `id`, `severity`, `location`, `claim`, `evidence` and `source`. For a comment, use the original trusted comment text and links. For a CI finding, cite the failing check on the audited commit.
- `checks` selects `ci` or `local`. The loop sends `ci` unless it established that no CI applies. With `ci`, `baselineCi` records observed results for `sha`, including pending or missing results. Older assignments without `checks` use `local`.
- `agents`, when supplied, is a positive whole number covering the fix lead and its delegates. Stop and name an invalid budget. The lead may start at most `agents` minus one delegates, up to three.

The result identifies the assigned PR, head branch, remote and audited SHA. Give every assigned id exactly one outcome with its evidence: `fixed`, `refuted`, `needs-decision` or `blocked`. For a decision, state the guarantee or question to settle. For a fix that differs from the suggestion, explain why. Mark a refutation checked only by its author `provisional`. List the changed paths to commit and the check results for this tree. Leave the fixes in the worktree for the publisher.

Use the [round’s agent budget](refutations.md#the-agent-budget). Have the separate fix agent run `company-skills:review-fix` once in that worktree with the file's path. It owns the round's fix workers: it groups the findings, verifies each one, writes the regression tests, starts and checks its delegates, and recovers an entry a delegate dropped. The run starts no other fixer beside it.

Check the returned IDs against the assignment. Record a missing outcome as `blocked` with “review-fix returned no outcome” and mark the run `partial`. Carry the outcomes into the run report and summary comment under their original IDs.

## Publishing the round

When `review-fix` lists files to commit, this session publishes them itself with one command, in the round's worktree:

```sh
python3 "<skill dir>/scripts/publish_round.py" publish --worktree <round worktree> --audited-head <audited head> --remote <remote> --branch <head branch> --file <path> [--file <path> ...] --message-file <message file> --recovery-branch review-fix-loop/pr-<number>-r<round>-<run> [--check <command> ...] [--passed-tree <tree>]
```

For a fork, `<remote>` is the fork's URL, or `origin` only when its push URL identifies the head repository. The command reads and pushes a named remote through its push URL. Write the commit message to `.scratch/review-fix-loop/pr-<number>/<run>/commit-r<round>.txt` in the round's worktree. Name as `--check` the local tests for the changed code and the required pre-push checks that passed at the audited head, so a failure is new. The command runs each one with `sh -c`, in the round's worktree, so shell syntax such as `cd pkg && go test ./...` works. With any check named, it stops with `unlisted-changes` when the worktree holds a changed or untracked file that is neither listed nor ignored, because the checks would see files the commit leaves out. When `review-fix` ran them, record `python3 "<skill dir>/scripts/publish_round.py" tree --worktree <round worktree> --file <path> ...` as soon as it returns and pass it as `--passed-tree`: the command accepts those results only for that same tree and runs the checks again for any other.

The command stops unless the worktree is at the audited head, makes one signed commit of only the listed files with `git commit -S --only`, checks the signatures with using-github's `signatures.py`, runs the checks, reads the branch tip, pushes with `git push <remote> HEAD:refs/heads/<branch>`, and reads the tip back. It never force-pushes, rebases or rewrites a commit. It prints one JSON object, and its `--help` gives every field and exit status. Act on its `result`:

- `pushed` (exit 0): `pushed` is the sha `git ls-remote` read back. The run takes that sha as its new head, including when another push advanced the branch to a verified descendant of the round’s commit.
- `branch-moved` or `push-refused` (exit 3): nothing was pushed, and the round's commits are on the recovery branch. Start one integration agent, a subagent where the host has them, otherwise this session. It runs `company-skills:authoring-pull-requests` on the path in its "Adding commits to an existing pull request" section, and follows [When someone else pushed meanwhile](verification.md#when-someone-else-pushed-meanwhile) from the tip the command observed, with the recovery branch as the commits to check.
- Any other result (exit 1 or 2), such as `wrong-head`, `signature-failed`, `unlisted-changes`, `check-failed`, `branch-missing` or `unverified`: the round pushed nothing the run can rely on. Report the result, its `error`, `observedTip` and the recovery branch, if one was made.

When the integration agent publishes, it gives `authoring-pull-requests` the pull request, its head branch, its remote, the new tip as the head commit, the files to commit, and `review-fix-loop/pr-<number>-r<round>-<run>-retry` as the name of the branch that keeps what it cannot push. That path, too, adds new signed commits and makes a fast-forward push, and the loop never uses its re-sign path. When a version manager refuses the round's worktree, the session or the integration agent runs the pinned tool versions as `review-fix`'s `references/checks.md` says under “A new worktree”.

The integration agent returns either the pushed sha that `git ls-remote` read back, or the local branch that keeps the unpushed commits, its commits, and why they were not pushed. A round whose work was kept on a local branch pushed nothing: the run report and the summary comment name the branch, and the run's result is `partial`.

## After a push

Read the current PR description and head.
Compare the description fetch’s PR head with the verified pushed SHA. If it moved, recompute against the latest description and head before editing.
Correct only claims the fix made stale, including test results and acceptance criteria. Preserve the author's other text. Use `Refs #N` for a ticket with unmet or unexercised criteria. Update the body on the verified head using the existing-PR instructions in authoring-pull-requests. Read it back. If the head or body changed again, recompute against the latest version. Report a failed update and the stale claims in the summary.

Use using-github’s `read.py prs --repo <host>/<owner>/<repo> --base <pushed branch>` to list open PRs based on the pushed branch in its repository. Read each PR’s current `mergeable` value over REST. Name conflicting PRs in the report and summary comment. If GitHub still reports unknown after one reread within the wait budget, report that uncertainty. Leave stack synchronization to authoring-pull-requests after the fix loops.

A round in which `review-fix` lists no files to commit pushes nothing, and runs no publish command. Its `refuted`, `needs-decision` and `blocked` outcomes still go into the run report.
