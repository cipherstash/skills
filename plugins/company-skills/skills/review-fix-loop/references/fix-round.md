<!-- Generated from templates/skills/review-fix-loop/references/fix-round.md in cipherstash/skills by scripts/build_guides.py. Edit the template, then run python3 scripts/build_guides.py. -->

# Fixing and publishing a round

Read this for steps 4 and 5 of [Running the rounds in this session](../SKILL.md#running-the-rounds-in-this-session): what the round sends to `review-fix`, and how its fixes reach the pull request (ADR 0024).

## What a round fixes

Fix every confirmed trusted finding about the pull request's own change and trusted CI failures caused by that change. Severity determines only the order of work. Never send pre-existing findings to `review-fix`. List findings that fail at the merge base too under their own heading in the report and summary comment, each with its stable id and source links.

A finding from an unverified author, one that needs a person's decision the audit carried, or one whose source comment is still unreadable after its retry, as [audit-and-resolution.md](audit-and-resolution.md#source-comments-the-run-could-not-read) says, is never eligible.

## The assignment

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

When `review-fix` lists files to commit, one integration agent publishes them: a subagent where the host has them, otherwise this session. It runs `company-skills:authoring-pull-requests` in the round's worktree, on the path in its "Adding commits to an existing pull request" section, and gives it the pull request, its head branch, its remote, the audited head, the files to commit, and `review-fix-loop/pr-<number>-r<round>-<run>` as the name of the branch that keeps what it cannot push. Pass the completed checks and their audited base commit only for the same tested tree. If the branch moved, follow [When someone else pushed meanwhile](verification.md#when-someone-else-pushed-meanwhile) and run the checks on the new combined tree.

That path adds new signed commits and makes a fast-forward push with `git push <remote> HEAD:refs/heads/<branch>`. The loop uses that path only, never its re-sign path, so it never force-pushes, rebases or rewrites a commit on the branch. When someone pushed after the audit, whether `git ls-remote` shows it before the push or the push is refused, the integration agent never merges the new tip in unchecked: it checks each fix against that tip first, as [verification.md](verification.md#when-someone-else-pushed-meanwhile) says, so their commits stay on the branch and no fix lands twice. When a version manager refuses the round's worktree, the integration agent runs the pinned tool versions as `review-fix`'s `references/checks.md` says under “A new worktree”.

The integration agent returns either the pushed sha that `git ls-remote` read back, or the local branch that keeps the unpushed commits, its commits, and why they were not pushed. The run takes the new head from that sha alone. A round whose work was kept on a local branch pushed nothing: the run report and the summary comment name the branch, and the run's result is `partial`.

## After a push

Read the current PR description and head.
Compare the description fetch’s PR head with the verified pushed SHA. If it moved, recompute against the latest description and head before editing.
Correct only claims the fix made stale, including test results and acceptance criteria. Preserve the author's other text. Use `Refs #N` for a ticket with unmet or unexercised criteria. Update the body on the verified head using the existing-PR instructions in authoring-pull-requests. Read it back. If the head or body changed again, recompute against the latest version. Report a failed update and the stale claims in the summary.

Use using-github’s `read.py prs --repo <host>/<owner>/<repo> --base <pushed branch>` to list open PRs based on the pushed branch in its repository. Read each PR’s current `mergeable` value over REST. Name conflicting PRs in the report and summary comment. If GitHub still reports unknown after one reread within the wait budget, report that uncertainty. Leave stack synchronization to authoring-pull-requests after the fix loops.

A round in which `review-fix` lists no files to commit pushes nothing, and starts no integration agent. Its `refuted`, `needs-decision` and `blocked` outcomes still go into the run report.

For comment findings, run `python3 <skill dir>/../using-github/scripts/audit_snapshot.py assignments` with JSON on stdin. Supply `findings` mapping eligible IDs to all their source URLs across rounds, `sources` mapping URLs to {url, body} from successful direct REST reads for this round, and `trusted` listing only URLs whose PR membership and author passed this round's checks. Read a shared source once per round and keep the direct retry on failure. Use only returned IDs and their exact bodies and links for comment assignments. Report omitted IDs under their source or trust outcome, including partial for unverified or unreadable sources. On invalid input or failure rebuild from verified direct reads.
