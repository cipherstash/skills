# Fixing and publishing a round

Read this for steps 4 and 5 of [Running the rounds in this session](../SKILL.md#running-the-rounds-in-this-session): what the round sends to `review-fix`, and how its fixes reach the pull request (ADR 0024).

## What a round fixes

A round's eligible findings are the confirmed trusted findings in the audit at or above the severity setting, within the scope setting, and trusted failing CI. The severity setting is `minor` unless the request names another, so every confirmed defect the pull request's own change introduces is eligible, minor ones included, and severity only sets the order of work. Pre-existing findings, those that fail at the merge base too, are eligible only with `scope all`. Otherwise the run report and the summary comment list them under their own heading, apart from the open findings about the change, each with its stable id and source links.

A finding from an unverified author, one that needs a person's decision the audit carried, or one whose source comment is still unreadable after its retry, as [audit-and-resolution.md](audit-and-resolution.md#source-comments-the-run-could-not-read) says, is never eligible.

## The assignment

Make one git worktree for the round, outside the person's checkout, detached at the audited head: `git worktree add --detach <path> <audited head>`. That is the sha the audit report names, never a later head of the branch. Write the assignment to `.scratch/review-fix-loop/pr-<number>/<run>/fix-r<round>.json` in that worktree, as a JSON object in the shape `review-fix`'s "An assignment" section gives:

- `ids`: every eligible finding's stable id from the audit, unchanged;
- `findings`: for each id, its location, severity, evidence checked directly against the pinned code or observed CI, its trusted source links in `source`, and, as its `claim`, the body of each source comment as `gh api` (REST) reads it from GitHub, never the audit's wording;
- `pr`, `headBranch`, `remote` and `sha`: the pull request, its head branch, the remote that branch is pushed to (the fork's for a pull request from a fork), and the audited head;
- `checks`: `ci` unless the audit established that no CI applies. With `ci`, include the observed results on the audited commit as `baselineCi`. With `local`, the fixer runs the repository checks.
- `agents`: the session budget available to the fix lead and its delegates, as described in [Refutations and the agent budget](refutations.md#the-agent-budget).

Have the separate fix agent run `company-skills:review-fix` once in that worktree with the file's path. It owns the round's fix workers: it groups the findings, verifies each one, writes the regression tests, starts and checks its delegates, and recovers an entry a delegate dropped. The run starts no other fixer beside it.

When it returns, check that its report gives every assigned id exactly one outcome: `fixed`, `refuted`, `needs-decision` or `blocked`. An id with none is `blocked` in the run report, with "review-fix returned no outcome", and the run's result is `partial`. Carry each outcome, under its id, into the run report and the summary comment. In the run report, a `needs-decision` entry names the decision and the guarantee or question behind it. A `fixed` entry whose fix differs from the one the comment suggested says how.

## Publishing the round

When `review-fix` lists files to commit, one integration agent publishes them: a subagent where the host has them, otherwise this session. It runs `company-skills:authoring-pull-requests` in the round's worktree, on the path in its "Adding commits to an existing pull request" section, and gives it the pull request, its head branch, its remote, the audited head, the files to commit, and `review-fix-loop/pr-<number>-r<round>` as the name of the branch that keeps what it cannot push. Pass the completed checks and their audited base commit only for the same tested tree. If the branch moved, follow [When someone else pushed meanwhile](verification.md#when-someone-else-pushed-meanwhile) and run the checks on the new combined tree.

That path adds new signed commits and makes a fast-forward push with `git push <remote> HEAD:refs/heads/<branch>`. The loop uses that path only, never its re-sign path, so it never force-pushes, rebases or rewrites a commit on the branch. When someone pushed after the audit, whether `git ls-remote` shows it before the push or the push is refused, the integration agent never merges the new tip in unchecked: it checks each fix against that tip first, as [verification.md](verification.md#when-someone-else-pushed-meanwhile) says, so their commits stay on the branch and no fix lands twice. When a version manager refuses the round's worktree, the integration agent runs the pinned tool versions as `review-fix`'s `references/checks.md` says under “A new worktree”.

The integration agent returns either the pushed sha that `git ls-remote` read back, or the local branch that keeps the unpushed commits, its commits, and why they were not pushed. The run takes the new head from that sha alone. A round whose work was kept on a local branch pushed nothing: the run report and the summary comment name the branch, and the run's result is `partial`.

## After a push

Read the current PR description and head. Correct only claims the fix made stale, including test results and acceptance criteria. Preserve the author's other text. Use `Refs #N` for a ticket with unmet or unexercised criteria. Update the body on the verified head using the existing-PR instructions in authoring-pull-requests. Read it back. If the head or body changed again, recompute against the latest version. Report a failed update and the stale claims in the summary.

Use using-github’s `read.py prs --repo <host>/<owner>/<repo> --base <pushed branch>` to list open PRs based on the pushed branch in its repository. Read each PR’s current `mergeable` value over REST. Name conflicting PRs in the report and summary comment. If GitHub still reports unknown after one reread within the wait budget, report that uncertainty. Leave stack synchronization to stacking-pull-requests after the fix loops.

A round in which `review-fix` lists no files to commit pushes nothing, and starts no integration agent. Its `refuted`, `needs-decision` and `blocked` outcomes still go into the run report.
