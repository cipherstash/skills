# Running implement-tickets in this session

Read this before the first step. This session coordinates the run. It builds one GitHub stack of draft PRs, each reviewed independently and worked through with `review-fix-loop`, and a run report.

[agent-briefs.md](agent-briefs.md) holds what each step does. `scripts/ticket_line.py` in this skill's directory works out the line, the bases and the merge instruction from the progress file. Use its answer, and never work one out by hand.

The tickets are a task graph. A frontier of ready tickets builds at once, and agents get pointers, not pasted summaries. Builds can run without Matt Pocock's skills plugin. Each review needs it for `review-pr`'s `spec` reviewer: without it, no reviewer checks the change against its ticket, and the review is `partial`.

## Contents

- [Settings](#settings)
- [The progress file](#the-progress-file)
- [Harness and IDE notes](#harness-and-ide-notes)
- [Adopting a worktree](#adopting-a-worktree)
- [Run scratch](#run-scratch)
- [Worktree inventory](#worktree-inventory)
- [Steps](#steps)
  - [The agent budget](#the-agent-budget)
- [Final CI](#final-ci)
- [Agents](#agents)
- [Child run records](#child-run-records)
- [Report delivery](#report-delivery)
- [Resuming](#resuming)

## Settings

Take one or more issues by number or GitHub issue URL. Resolve bare numbers against the clone’s `origin`. All targets must belong to that repository. Use these settings for both typed commands and plain-language requests.

| Setting | Meaning | Default |
| --- | --- | --- |
| `rounds <n>` | Maximum rounds per pull request | 1 |
| `agents <n>` | Most delegates active at once across the run, including nested delegates and excluding the session | 4 |

Validate the entire typed command before any change, including a fetch, log or agent start. Accept only issues and the two settings above, in any order. Match keywords without regard to case. Stop and name the unknown word if any other word appears. Require at least one issue. If a keyword has no value, name it and stop. Issue numbers and setting values must be positive whole numbers. On an invalid number, such as `agents lots`, name the bad value and stop.

Read a plain-language request as prose. It may assign a worktree to a ticket, for example “build ticket 57 in the worktree at `/work/57`”. See [Adopting a worktree](#adopting-a-worktree).

For every valid request, first run `git fetch origin` to check that Git can write. If Git lacks permission to write metadata (for example, opening `FETCH_HEAD`), record the worktree root, absolute Git directory and common directory, failing path and exact error. Follow the exception below. For other fetch failures, go on and record the failure as a deviation once the log is open.

Then load `company-skills:run-report` now. If asked only for a plan in prose, use a separate progress file named `plan-<sorted issue numbers joined with hyphens>.json` in the same locations below. Read and write only that file, including for [Report delivery](#report-delivery). Use the usual log and report steps.

Before Plan, read the progress file. On a resume, follow [Report delivery](#report-delivery) before choosing a log, even when all tickets are finished:

- For unfinished work with matching settings, including an interrupted report, follow [Report delivery](#report-delivery) first. It says whether the earlier run's report was already published. To continue that run, use the saved absolute path and start time to identify the existing log and append to it, including after context compaction. If the log is missing or cannot be identified, open a new one with run-report step 1 under the saved report name and record the loss as its first deviation.
- For a fresh run or one whose previous report was published or delivered as a fallback Markdown file, save a report name in the progress file with the delivery status `pending`, and retain the earlier run’s link or fallback path as a separate predecessor field in that same progress-file write. In that write, clear the previous run’s log path, start time, active delivery link or path, earlier snapshot link, status, counts, completion and closure flags. For a fresh run only, also clear the scratch owner and run directory; a run that resumes unfinished steps keeps both. Then open a new log with step 1 under that name. Completed delivery needs no loss entry.

The report name is the run name given to run-report: `Implement tickets <sorted issue numbers> <id>`, where `<id>` is the output of `openssl rand -hex 4`. It identifies this run's report, because run-report puts the run name in the report's title. Choose it once for each run. Keep it for a retry or a resume of that run, even when the log is lost.

If interrupted before the new log opens, the pending ledger has no start time or log path. Open its first log under the saved report name without recording a loss. Immediately save the current log’s absolute path and start time in the progress file, before Plan starts. When the request or a host rule keeps the run's own files out of the main checkout and no adopted worktree or other owner can hold the progress file yet, state the report name, log path and start time in the session, and save them with the status `pending` as soon as the run adopts one or has another owner.

**Metadata permission failure.** Keep the log and progress file outside the checkout. After the usual lookup, copy the selected ledger or start a fresh one under a new private directory beside the log, using the usual filename. Do this before any ledger write. Save the original location. Run read-only Plan and layout, saving both there. Record each proposed assignment from the request or verified launch context separately from adopted worktrees, with its ticket, canonical path, branch and starting commit. Use GitHub for remote state. Do not change Git, the worktree or GitHub. A plan-only request ends with its report as usual.

Before worktree selection or any write to Git or GitHub, retry `git fetch origin` once through the host’s approval mechanism if available. Never ask or wait for a person or bypass a refusal.

- If unavailable, refused or unsuccessful, stop before writing to the repository. Keep the worktree and branch intact. Finish Report as stopped early, including the recorded paths, Git error, retry result and absolute progress file path. To resume, use plain language once access is available, for example “Resume ticket 57 with the progress file at /tmp/run/spec-57.json”. Keep the original settings.
- On success, repeat Plan and layout with fresh data, then apply all assignment and preflight checks below. Use the same host mechanism for subsequent required Git writes. A refusal stops the run.

On a repeat request naming that external progress file, include it in normal ledger discovery only for the same common directory and matching settings. Follow Report delivery before continuing. Reuse the proposed assignments even without the original launch context. Stop on a conflicting assignment or changed path, branch or tip. Run full preflight before adopting any proposal. After access returns, save the current ledger at its usual writable location before dispatch and use that path from then on. If still blocked, keep reporting the current external path.

## The progress file

The progress file is saved state for resuming from any worktree. Use `git rev-parse --path-format=absolute --git-common-dir` for the shared git directory. Pass the resulting absolute progress file path to every agent. Sort the unique issue numbers numerically before Plan. For one number use `<git common dir>/implement-tickets/spec-<number>.json`. For several, join them with hyphens in the same directory. For example, `13 12` uses `tickets-12-13.json` and `12 14` uses `tickets-12-14.json`. That directory is inside the main checkout. When the request or a host rule keeps the run's own files out of the main checkout, while Git can still write there, a run with an adopted worktree keeps the file at `<lowest-numbered adopted ticket’s worktree>/.scratch/implement-tickets/<the same file name>`. Choose this path once, at the first write, and keep it through later adoptions and resumes. [Run scratch](#run-scratch) says what a run that will adopt none does. Before writing it, prepare the skill-level ignore file there as that section describes. This is not a deviation.

To look for an earlier run, read `.scratch/implement-tickets/<the same file name>` under every path that `git worktree list` prints, and the file in the shared git directory where it can be read. For a single implementation issue, also look for `tickets-<number>.json` in each location. For this older format, compare the explicit ticket list as the requested numbers, along with the repository and effective `rounds` and `agents`. Keep using the selected file on resume. Ignore all other file names. If more than one place holds it, read the one written last. Resume from any worktree by updating the selected file at its existing absolute path.

Write the file after every step that changes GitHub or a branch. Keep these records alongside the checkpoints described in the workflow:

- the report name, the absolute log path, the start time, and the report’s [delivery status](#report-delivery) with its link or fallback path, any earlier snapshot link, and the predecessor link or path;
- the run status and problem counts, whether the run finished its steps or stopped early, and whether its closing reply was given (`closed`);
- the repository, sorted requested issue numbers and effective `rounds` and `agents`;
- `plan`, `layout`, `feature`, `tickets` and `stack`, the records of the request and the steps. The header of `ticket_line.py` describes the fields it reads;
- for each ticket, under `tickets`: its `branch`, `pr`, `base` and `status` (`building`, `open` or `not built`); the head each step saw (`built`, `reviewed`, `posted`, `ciRead`, `fixed`, and `verified` after a Stack push); the reviewed base commit; the review's URL, posting login, status, areas not covered in full and run report link; the build's acceptance criteria that are still open; whether Fix started, and the fix loop's result;
- top-level `capacityWaits`, keyed by ticket number, with what each ticket’s eligible work waited for when there was no free slot. Keep these records outside `tickets` so recording a wait leaves an unstarted ticket eligible;
- `finalCi`, keyed by PR number, with the description edit checkpoint, the last CI observation and the verified head and base it covers, and `finalCiDeadline`, the shared deadline for acceptance checks and final CI;
- the absolute scratch owner and run directory for [Run scratch](#run-scratch);
- `adoptedWorktrees`: the assignments saved after worktree preflight;
- `hostedBuilds`: the [hosted Build records](hosted-build.md) keyed by ticket;
- `worktreesLeft`: each agent worktree that may remain, with its path;
- child attempts keyed by ticket, step and unique run ID, with parent report name, PR URL, start time, absolute log path, covered commit, outcome and report link or absolute fallback path. Keep earlier attempts and their delivery evidence when a new attempt starts;
- the ledger: every decision and deviation, with its ticket and step.

The file is a working record for this session and for a resume. It never outranks GitHub: before acting on an entry, read the branch or PR it names.

{% include "includes/run-log.md" %}

Record deviations during read-only steps too.

## Harness and IDE notes

For an Orca-managed checkout, see [Orca worktree handoff](harnesses/orca.md).

## Adopting a worktree

Accept a ticket-to-path assignment in plain language. Also treat a trusted host launch context as an explicit assignment when all of these hold:

- The request and Plan identify one directly named ticket. The host explicitly links the same GitHub host, repository and issue number to a worktree path.
- The canonical absolute path the host supplies matches the canonical output of `git rev-parse --show-toplevel` in the starting checkout. Any branch supplied matches the checked-out branch.

Before recording proposals or running preflight, compare the verified launch link with any requested or saved assignment. If the link matches the request or a saved proposal on both ticket and canonical path, the link confirms the existing assignment. Record and check it once. Still reject repeated tickets or paths within the request.

Apply the same checks below, record the assignment for resume and create no second build worktree. The owner keeps the branch and worktree. If an explicit launch assignment conflicts with the request, saved assignment or checkout, stop and report both values. Without a unique link, report the ambiguity and use only request or saved assignments. In particular, never infer an assignment from a directory, a branch name or ticket text.

Create a worktree for every unassigned ticket, even when the session starts in a clean linked worktree. The owner keeps each adopted worktree ([ADR 0031](https://github.com/cipherstash/skills/blob/main/docs/adr/0031-adopt-assigned-ticket-worktrees.md)).

Choose the worktree after Plan and before any other step writes. Only the run log, its entry in the progress file, and [run scratch](#run-scratch) files with their ignore file come earlier. For a single assigned ticket use the checks below. For multiple tickets follow the preflight in Plan for every assignment and the Stack brief.

Run `git fetch origin` first, using the host’s approval mechanism if the initial fetch required it. Stop on refusal. `<base>` below is the base the Build step chooses for the ticket.

1. **Check the assigned worktree.** Use that one. Stop before writing, name the path, and say what is wrong when any of these is true:
   - It is not a linked worktree of this clone. `git worktree list` in the working directory does not show it, or `git rev-parse --path-format=absolute --git-dir --git-common-dir` prints the same path twice there. The same path twice means the main checkout, which a run never adopts.
   - `git status --porcelain` prints anything there.
   - It has no branch checked out, or has the default branch checked out.
   - The ticket already has an open PR, or a branch that an earlier try pushed, under another branch name.
   - Origin has a branch of the same name that is not the head of the ticket's open PR, and `git merge-base --is-ancestor origin/<branch> origin/<base>` fails. It holds commits the build would not include, so the push would be refused. Name the worktree's HEAD and the tip of `origin/<branch>`.
2. **Check the assigned branch.** Its branch is the head of the ticket's open PR, or has no commits of its own: `git rev-list HEAD --not --exclude=origin/<branch> --remotes=origin` prints nothing. Otherwise stop and report the commits.
3. **Check the base.** The branch starts from the right base when `git merge-base --is-ancestor HEAD origin/<base>` succeeds. For a build, then run `git merge --ff-only --no-overwrite-ignore origin/<base>`, which keeps an ignored file such as `.env` that an incoming commit would replace. If the check fails or the merge is refused, stop before writing. Report both commits, the worktree's HEAD and the tip of `origin/<base>`, and any file Git names. When the branch is the head of the ticket's own open PR, use `origin/<branch>` in place of `origin/<base>` in this item.
4. **Record it.** Save the worktree's path, its branch and the commit it started from in the progress file, marked as adopted.

In an adopted worktree:

- Run the review, CI and Fix steps from its root. The `.scratch/` files of `review-pr` and `review-fix-loop` go there. Use [Run scratch](#run-scratch) for coordinator files such as exploration notes.
- Give a build agent the worktree's path, and start it without worktree isolation. Keep the adopted branch checked out. The branch keeps its name and stays checked out when the work ends. Push it with `git push origin HEAD:refs/heads/<branch>`, because it may track the base branch.
- Never remove, reset, clean or stash the worktree. Never detach it or switch its branch. Keep it out of `worktreesLeft`, and never advise anyone to remove it.
- When the fix loop returns, for whatever reason, or a resume keeps its completed Fix, bring the worktree up to the published head. Run `git fetch origin`. When `git status --porcelain` prints nothing and the recorded branch is checked out, run `git merge --ff-only --no-overwrite-ignore origin/<branch>`. Then check that its HEAD is the PR's head on GitHub. When the worktree is not clean, is on another branch, or the merge is refused, change nothing there. Report its path, its HEAD and the published head, and say that it is behind.
- When the line has other PRs, use the [Stack brief](agent-briefs.md#stack) to check ownership, synchronize the adopted branches and restore their verified tips.

## Run scratch

The coordinator owns one scratch directory per run. Before the first temporary write, save the absolute owning worktree path and run directory in the progress file. If worktrees have passed adoption preflight, choose the path for the lowest-numbered adopted ticket. Otherwise use the coordinator's starting checkout if the run can write its files there and can save the progress file. When the request or a host rule keeps the run's own files out of the main checkout and there is no adopted worktree, keep exploration notes in the session until adoption. Defer scratch writes until both the owner and progress file are writable. Record the owner and directory in the progress file before writing any notes or handoff files there. Reuse the saved directory through later adoptions and resumes, even if the session starts somewhere else. Give each writer and reader its absolute path.

A run that keeps its own files out of the main checkout and has no assigned or host-prepared worktree adopts none. If its starting checkout is a linked worktree where it can write its files, that checkout owns the run directory and holds the progress file. Otherwise stop after Plan, before any build: keep the progress file in a new private directory beside the log, finish Report as stopped early, and say to repeat the request from a linked worktree or with a worktree assigned to a ticket.

If an unfinished run's saved directory is unavailable, report the path before dispatch or publication. Then choose a new owner by the rules above, save it and a new run directory before writing there, and record the lost path as a deviation. Write any notes or brief that a later step needs again. Stack recovers from the tips saved in the progress file, as [Resuming](#resuming) says.

Use `.scratch/implement-tickets/<run>/` at the owning worktree's root, with a unique run directory for each run. Before the first scratch write in a worktree, create `.scratch/implement-tickets/` and ensure its `.gitignore` contains `*` on its own line. This also applies when the worktree only holds a fallback progress file. Keep the progress file outside the run directory.

- Keep exploration notes through the last Build that needs them, including interrupted builds. Remove them after recording the last result that uses them.
- Keep an Orca brief while dispatch or result collection is incomplete. Remove it after saving the terminal Build result.
- Keep Stack's original lease and prepared-tip files through interrupted publication. After reconciling the published heads and saving the terminal Stack outcome, remove both. If the run can resume Stack, retain them for recovery.
- In Report, once none of the run's steps need to resume, remove any remaining temporary files it owns and remove its run directory if empty. On an interruption or a resumable early stop, keep the run directory and any files still needed. Leave the skill-level ignore file, sibling runs and progress files in place.

## Worktree inventory

Before creating any checkout, run `python3 "<skill dir>/scripts/worktree_inventory.py" --baseline` in the target clone and save the returned paths as `initialWorktrees`. Keep that baseline on resume. From the target clone, run `python3 "<skill dir>/scripts/worktree_inventory.py" --record-worker "<path>"` for each run-created linked worktree as soon as Git creates it and before dispatch, editing or publication. Save the returned `{path, identity}` in `workerWorktrees`. Include build, fix and detached Stack publication checkouts. Keep the records through cleanup and interruption. Continue to save adopted assignments separately.

On resume and before writing or delivering the report, run `python3 "<skill dir>/scripts/worktree_inventory.py" "<progress file>"` from the target clone. Use its live inventory for the report's `worktreesLeft` and list adopted checkouts and uncertain ownership separately. Keep the saved assignments and worker records for further resumes. Each entry gives the absolute path, ownership, branch (null when detached), commit and retention reason. Add a known release failure or unpublished commit to the reason when the run recorded one. A worker record with missing or changed identity goes in the uncertain list when a checkout occupies its path. An entry with no path appears as an unidentified record. A hosted receipt missing from the target clone’s registrations appears as unverified, with its recorded path. If the command fails, report the error and keep the saved records as unverified.

Treat paths absent from both the baseline and the ownership records as uncertain. Keep them untouched. For older runs without a baseline, use saved path records and call out that ownership of unrecorded paths could not be established. Never infer ownership from a directory name, matching commit or detached HEAD. Reconciliation never removes or changes a checkout. Before any separately authorized cleanup, verify ownership, cleanliness and that no commit would be lost.

## Steps

Run the script as `python3 <skill dir>/scripts/ticket_line.py <command> <progress file>`. On exit 1, stop the run and give its reason. On exit 2, fix the progress file from the step's result and run it again. Save every `decision` it prints in the ledger.

1. **Plan.** With or without a progress file, run the [Plan brief](agent-briefs.md#plan) and save its return as `plan`. Check GitHub for an existing stack and preserve the trunk, PRs and bases. Report failed lookups and skipped issues. Run `ticket_line.py layout` and save its output as `layout`. It orders tickets by blockers, then number, and rejects cycles, a different repository or an unverified stack. For a plan alone, give the plan and go straight to the numbered report items in step 7. Use the plan as Outputs. Skip all PR updates, builds and merge instructions. With an empty `line`, build nothing and report why.
   Then choose the worktree. Follow [Adopting a worktree](#adopting-a-worktree) for explicit assignments only. Before the first build, preflight **all** adopted worktrees, including later frontiers. Resolve paths relative to the request's checkout and persist absolute paths. Save `adoptedWorktrees` separately from `worktreesLeft`, as a list of `{ticket, path, branch, expected}`. Take the branch from the adopted worktree. An existing ticket PR requires its own head branch and fetched commit. Otherwise check the starting commit against the planned base on origin. For a blocker branch still to be built, pin its nearest available planned ancestor now and fast-forward to the actual base when the ticket becomes ready. Refuse a default, feature, blocker or unrelated published branch as the ticket branch. A repeated ticket or path is an error, even if the two assignments agree.

   Run `python3 "<skill dir>/scripts/adopted_worktrees.py" check "<progress file>"` from the target clone. It checks each path against Git's registered linked worktrees, rejects the main checkout and checks every adopted branch, tip and working tree before any build starts. A failed check stops all builds and names the path. Save the canonical paths it returns.

2. **Feature PR.** Clear any stale `feature` entry. Only when `featurePr` is true, run the [Feature PR brief](agent-briefs.md#feature-pr) before any build and save the verified PR as `feature`. If the brief returns no PR, build nothing and report the phase that failed.
3. **Build the frontier.** Run `ticket_line.py frontier`. Never use GitHub's blocked-by counts, which drop only when a blocker closes. Before dispatch, save the build worktree’s absolute path, starting branch and commit for each session-created build outside its ticket status entry. Record its ticket branch and whether this run created that branch before editing or pushing. Start a build for each `ready` ticket, on the `base` it gives, with the [Build brief](agent-briefs.md#build), up to `agents` at once. Save its status as `building`. Record each `notBuilt` ticket with its reason. For an adopted worktree, save the returned pushed head as its new `expected` after readback. When a build returns `done` with a pushed `headSha`, run the [Pull request brief](agent-briefs.md#pull-request) on the same base, save the ticket as `open` with the acceptance criteria it has not met, and run `frontier` again. A build that is blocked, failed, or pushed nothing gets no PR. Save it as `not built` and run `frontier` again to record why each ticket that needs it cannot start.

   When the host prepares a checkout, follow [Tracking a hosted Build](hosted-build.md) from workspace selection through result collection. Pin the intended ticket branch and base commit before dispatch. Reuse an existing assigned checkout for a continued ticket when available. Compare the actual repository, canonical path, branch and HEAD with the assignment. On mismatch, preserve the checkout and report expected and observed values before launching Build. Check ticket, path and branch uniqueness across all assignments. Check registration, cleanliness, absence of an in-progress Git operation and the pinned tip only on the checkout awaiting dispatch. Record the verified assignment, give Build the brief and assignment intact, and leave the adopted branch attached.

4. **Review, check CI, fix.** For each PR, once it opens:
   1. **Review and post.** Read the PR with using-github's `read.py pr <PR URL> --fresh-base` and take `baseBranchOid` and `headRefOid` only when the result has state `OPEN` and both fields are full commit SHAs. On a read error, any other state, or a missing or invalid SHA, record the reason the PR was not reviewed and continue to CI and Fix. Save the child attempt before dispatch, including its pinned review head and base, as described in [Child run records](#child-run-records). Then run `company-skills:review-pr` in this session on the PR's URL with `base <baseBranchOid> head <headRefOid> agents <slots>`, where `<slots>` comes from [The agent budget](#the-agent-budget). This session coordinates the review itself, because a subagent may have no way to start the reviewers. `review-pr` picks the reviewers, verifies their findings, sends a checklist area they missed to another reviewer, and posts one review, even with no findings. Add no reviewer, brief, finding or posting step of your own, and post nothing when it stops. When it returns:
      - Save the result in the progress file before anything else: the reviewed base, the reviewed commit, the review's URL, the posting login, the status, each area not covered in full, and the link to its run report or its fallback file. Save any posting handoff path with the result. A later step that fails never removes it.
      - Log the outcome with that link in the ticket run's log. `review-pr` keeps its own entries in its own log.
      - The status is the one `review-pr` gives: `complete`, `partial`, or `not reviewed`, as its step 8 defines them. For the last two, record a deviation on this ticket that names what was missing, such as no agent to verify the findings independently.
      - Go on to CI and Fix, whatever the status.
   2. Read CI once on the current head with foreground requests. Record the head and check results and proceed to Fix even if CI is pending. Start no polling process or timer. Request no review.
   3. For a fresh attempt, mark Fix as started, save its child attempt before dispatch, and clear its previous stop reason and `fixed` head only after preserving both on the previous attempt. On continuation, retain the saved attempt and follow [Child run records](#child-run-records). Identify it to the loop as continuation of the same attempt using the saved child record. Do not express that continuation as an explicit resume. Run `company-skills:review-fix-loop` on the PR's URL, with `rounds` set to the run's round cap and `agents` to the number from [The agent budget](#the-agent-budget). It runs its rounds in this session and starts a fresh fixer for each, which gets only the audited findings the loop trusts. Hand it no review findings: it reads the posted review from GitHub and applies its own trust rules. Run one fix loop at a time in this ticket workflow. Each loop keeps its own run-report log. Record its outcome in the ticket run’s log with the published report link or the absolute path to the fallback Markdown file it returned. Include that link or path with the outcome in the parent report. Keep the loop’s individual entries in its own log. When the loop returns, save its stop reason, the head it finished on as `fixed`, the commits it audited and pushed, `complete` or `partial` with why, its feedback, CI and review outcomes apart, and the ids of its findings still open, needing a person, pre-existing, or from untrusted sources. When the review's posting account is not one the loop trusts, record a deviation: the loop did not act on that review's findings.

   Reviews and CI reads for one PR can run while other tickets build. Start the fix loops after every build and review has returned: this session runs each fix loop itself, and must stay free to start builds as the frontier opens.
5. **Stack.** Wait until every ticket's fix loop has returned or failed and every ticket without a PR has a recorded outcome. Run `ticket_line.py entries`.
   - When `holds` lists outside blockers, skip Stack and record each reason. Leave the PRs on their build bases. On resume, refresh Plan and the layout before retrying Stack.
   - Otherwise, when `complete` is false, skip Stack and record the deviation: “A planned ticket has no pull request. The Stack phase cannot publish the complete line.”
   - With one entry, skip the rebase and publication. Bring its adopted worktree forward as step 2 of the Stack brief says. Still do step 7 of the [Stack brief](agent-briefs.md#stack), and save its `bottomClosuresVerified`, `singleTicket` and any `separateFeature` under `stack`.
   - Otherwise run the [Stack brief](agent-briefs.md#stack) on `entries`: one atomic leased push, the bases, then one GitHub stack, read back. Save the old and prepared tips before the push. Check each published tip against GitHub, and save the brief's return as `stack`.
6. **Verify the changed heads.** A rebase after Fix leaves a commit that nobody has checked. Run `ticket_line.py changed`. For each PR it lists:
   1. Run `git range-diff <fork>..<oldSha> <ontoSha>..<headSha>` with the rebase's saved commits, to see whether the rebase changed the PR's own patch. When a commit is missing, as after a resume, record that the patch could not be compared and treat it as changed.
   2. Run `company-skills:review-audit` on the PR's URL against the new head, read-only, with the full `agents` limit. Keep the findings it reports open. If it cannot run, leave `verified` unset, record the deviation and report the PR as not verified.
   3. Read CI once on the new head for the closing-line decision. Save this as preliminary evidence. The shared deadline covers [Final CI](#final-ci) and the acceptance checks that come before the issue-line decision.
{% with observed='remote-pr', expected='the published `headSha` that the audit and CI covered', mismatch='If the PR moved or either result covers a different head, leave `verified` unset and report the discrepancy.', prefix='   4. ' %}
{% include "includes/verify-head.md" %}
{% endwith %}
      Save the matching head as the ticket's `verified`, or under `stack.verified` for a PR that belongs to no ticket of the run. Record the head, the commit the review covered, whether the patch changed, the open findings, and CI.

   Make no fix here: a fix would move the head again. A changed patch has no independent review, so say that and never call the PR clean.
7. **Report.** Before deciding issue lines, settle required acceptance checks within the [shared CI deadline](#final-ci). Re-read the final line from GitHub and compare its heads and bases to the published line and the acceptance evidence. Clear `stack.bottomClosuresVerified` and follow the issue line update in the [Pull request brief](agent-briefs.md#pull-request), including when Stack was skipped. Preserve unrelated entries. Read the final issue lines back from GitHub before saving `stack.bottomClosuresVerified: true`. Leave it false after any failed or unverified update. Record unmet or unexercised criteria and failed updates. For one ticket into a separate feature branch, clear `stack.singleTicket` and refresh it from GitHub as Stack step 7 directs. Read [post-edit CI](#final-ci), then run `ticket_line.py merge` and give the merge instruction it allows. When final CI has failed or is `pending`, `unknown` or `unverified`, hold the merge and give the reason. Finish run-report steps 2 through 6 from the current log, in this order:
   1. Apply the reconciliation rule in [Report delivery](#report-delivery).
   2. When no step needs to resume, first remove the run's remaining temporary files and its empty run directory, as [Run scratch](#run-scratch) says. Write the results into the report's Outputs section, before choosing a delivery method:
      - Apply [The result](../SKILL.md#the-result) to every PR in the run, including the feature PR and existing stack members. Use the recorded head and review evidence for each PR. Identify any missing evidence or phase that did not run.
      - Give each ticket's outcome: its PR, CI state, open findings and why its fix loop stopped, or why it has no PR.
      - Name each ticket whose eligible work waited for capacity, and what it waited for.
      - When review-pr returns a posting fallback, include the posting handoff path even when posting fails. Then give each ticket's review: its status, the reviewed base, the reviewed commit, the review's URL and posting login, each area not covered in full, and what was missing. Say plainly that a ticket was not reviewed or only partly reviewed.
      - Include the child attempt entries from [Report delivery](#report-delivery), with each verified report link or fallback report path, and the progress file's path. Name each directory under `.scratch/implement-tickets/` and each worktree that the run leaves. Name an adopted worktree apart from those, with its path, its branch, and whether it is at the published head.
      - Give the stack as GitHub reports it, and the merge instructions only when the read-back stack holds every planned PR, as `ticket_line.py merge` directs. When the complete line is one verified PR into the default branch, say to mark that PR Ready and merge it once it is reviewed and green. If the planned line is incomplete or unverified, name the gap and say to hold the merge.
   3. Save the run status, problem counts, and whether the run finished its steps or stopped early before choosing a delivery method. When the host's Artifact tool is unavailable, go straight to the fallback in item 5. Otherwise save the delivery status as `publishing` in the progress file.
   4. Publish the report. Make at most one publish call here. As soon as the call returns a link, save `published` with that link, before any other action. A call that fails or times out can still have created the report, so apply the reconciliation rule and search for it once, as [Report delivery](#report-delivery) says. If the search finds the report, keep its link as an earlier snapshot: it predates the error. Identify it in the closing reply and deliver the current local report. If it finds no match or cannot settle the question, use the fallback without another publish call. In the second case say that a published copy may exist.
   5. When delivery needs a local file, save `fallback pending` with the intended absolute path before writing run-report step 5's complete Markdown report there with the Outputs from item 2. Give the person the fallback Markdown file’s absolute path, then save `fallback` with that path in the progress file once the path is handed over.
   6. Finish the reply with the supporting details first: what [The result](../SKILL.md#the-result) lists, with the same merge instructions as the report, the adopted worktree's details, and the progress file's path. Leave that file in place. Include the publish error if one occurred. For this skill, end with the status, the problem counts and the report link or the fallback file’s absolute path. This closing replaces run-report step 6. Write nothing after it in the reply. When the host can write after sending the visible closing reply, record `closed` before the turn ends. Otherwise establish closure from that reply on resume.

Give each ticket one status, from the first row that fits:

| Status | When |
| --- | --- |
| `not built` | It has no PR. Give the reason. |
| `not fixed` | Its fix loop did not start or did not return. |
| `stopped: <reason>` | The loop stopped for anything but `nothing open`. |
| `open findings` | The loop or the last step left a finding open, or the patch changed after the review. |
| `not verified` | The stack changed the head and the last step could not audit it. |
| `partial: <reason>` | The fix loop ended `partial` for another reason. |
| `ci <state>` | CI failed, is pending, is unknown or could not be verified on the PR's current head. |
| `not reviewed` or `partly reviewed` | Nothing is open, but the review did not run or was `partial`. Give what was missing. |
| `clean` | None of the above. |

### The agent budget

`agents` caps every agent active at once, over every phase of the run. The agents that a review or a fix loop starts count too. This session holds no slot while it coordinates.

- A Plan, Feature PR, Pull request or Stack agent takes one slot, as a build does. This session can run those steps itself instead.
- `<slots>` is `agents` less the agents that are running when the review starts, at least 1. With no free slot, the review waits for one.
- Hold those slots until `review-pr` returns. Its scope agent, reviewers, verifiers and cross-check delegates all run in them, so start no other agent there. A build that becomes ready meanwhile waits unless another slot is free.
- Run one review at a time. Start a ready build before a waiting review, since other tickets can be waiting for that build.
- With `agents 2` and one build running, the review gets `agents 1`, and its reviewers and verifiers run one after another. Each is still a separate agent, so the review stays independent.
- While A is under review, collect B immediately when its build returns. Save the result and release its slot, then follow the build-return rule in step 3 of [Steps](#steps). B’s Pull request brief and then its ready dependant C each run in a free slot. Keep A’s handoff and reserved slots throughout. If eligible work waits for capacity, save what the ticket waits for under `capacityWaits` outside `tickets`, and retry when a slot becomes free. Record the order of events and peak active delegates in the run log.
- Step 5 of `review-pr` sets the order of its reviewers and verifiers, even in one slot. If no reviewer fits a required area, record a deviation on this ticket that names the missing capability, save the uncovered area in the progress file and give it in the run report.
- A fix loop starts once every build and review has returned, so it gets the whole `agents` number. It runs alone until it returns.
- The audits of the last check run one at a time, after Stack returns, with the session outside the count.
- When an agent that a step must have cannot run, record a deviation that names the phase and the PR, or the ticket when it has no PR. Report the run as partial. Never do that agent's independent work in this session in its place.
- If a skill starts agents of its own, count them too. When the host cannot bound that delegation and the review cannot fit within the budget, leave that review area uncovered and report it as partial.

## Final CI

Use this pass for a single ticket and a stack, including an edited bottom or separate feature PR. Before deciding issue lines, save `finalCiDeadline` once and share that deadline, at most 15 minutes from the start, across all PRs and both CI reads below. Reuse it on resume. Only wait between foreground reads with a tool the host stops on interruption. Without one, or after the deadline, read once. Start no polling process or timer.

Start with the head and acceptance evidence from Steps 4 and 6. On the pinned final heads, read the checks needed to prove each acceptance criterion. Re-read any that are pending or expected but missing using the shared deadline. If the head or base moves, discard evidence for the previous head and base. Use the settled evidence to choose the issue lines. Keep `Refs` and report criteria that remain unproven when the wait ends. Finish any description writes and verify their read-back before reading post-edit CI. A preliminary success on the same commit cannot verify an edit.

1. **Before a write:** save the PR number, pinned head and base, original and intended body (or their exact content digests), expected edit-triggered workflows or checks, and their existing run IDs in `finalCi`. Use the repository's active CI configuration and filters for this PR and its base to determine the expected runs. Use an empty list only when configuration establishes that CI does not run on a body edit. Use unknown when the configuration or provider evidence is incomplete. Immediately before the write, read the PR using `gh api --include repos/<owner>/<repo>/pulls/<number> --hostname <host>`. Verify the original body, head and base and save GitHub's `Date` response header as `providerDate`. For other providers, take the checkpoint time from the same provider that supplies run creation times. Persist this checkpoint before making the request, then save the outcome, the edit response's `updated_at`, and verified read-back. A read-back must match the intended body, head and base. When the body already matches, skip the write and use the ordinary final-head CI read unless a saved edit checkpoint applies.
2. **On resume:** read the current PR before writing. If it matches the checkpoint's intended body, head and base, keep the original baseline and time and resume verification without another write. After an uncertain write, reconcile by reading GitHub before any retry. If the state cannot establish what happened, report the unresolved edit and hold the merge. If the head, base or body has changed since a verified read-back, invalidate the affected closure and CI evidence. Re-establish current head and acceptance evidence before any new issue-line update.
3. **After read-back:** read ordinary CI on the pinned final heads. For every edited PR, also read the edit-triggered runs. For GitHub Actions, page through `gh api --paginate 'repos/<owner>/<repo>/actions/runs?event=pull_request&head_sha=<sha>' --hostname <host>` in the baseline and the final pass for `pull_request` workflows. Match the workflow and PR using trigger configuration and run metadata. If the run omits the PR number, match its head repository, branch and SHA only when they identify one eligible PR, or use the PR identity from the triggering event. For `pull_request_target` workflows, list runs by workflow and event and require PR evidence that identifies the pinned head because those workflows run in the base context. Exclude baseline IDs and runs linked to another PR, activity or edit. A new job start on an older run does not count.

   Use evidence that ties each run to the particular description write. The Actions run list omits the activity subtype and changed fields. A workflow can publish this evidence from its triggering event. For example, this repository's `Validate skills` workflow uploads `pr-body-edit-<attempt>` artifacts only for body edits. List them with `gh api --paginate repos/<owner>/<repo>/actions/runs/<run-id>/artifacts --hostname <host>` and download the matching archive with `gh api repos/<owner>/<repo>/actions/artifacts/<artifact-id>/zip --hostname <host>`. Read `pr-body-edit.json` as data. Match `pr`, `head`, `base.ref`, `base.sha` and `updatedAt` against the saved PR, head, base and edit response. Match `beforeBodySha256` and `afterBodySha256` against SHA-256 of the original and intended UTF-8 bodies, preserving their exact text and treating a null body as empty. For an uncertain write use the reconciled read-back's `updated_at` if it agrees with the run's body-change evidence. For other configurations or providers, use equivalent run-specific evidence when available. If multiple distinct runs for the same workflow claim the same write, report them as competing runs and mark that workflow unverified.

   A candidate still waiting to publish evidence can remain pending within the shared deadline. When an expected workflow has no attributable run and ambiguous candidates remain at the deadline, list the competing runs and mark the edit's CI unverified. A run for a different event cannot replace a run attributed to the edit. Save the run IDs, creation times, conclusions and links used in the decision. Report the fresh outcomes for affected checks and ordinary CI for checks unaffected by the edit.
4. **Classify:** run `python3 <skill dir>/scripts/post_edit_ci.py < <evidence.json>` for each edited PR. It reads a JSON object with `head` (pinned SHA), `currentHead` (PR SHA re-read after the CI requests), `providerDate` (saved HTTP `Date` header) or `beforeWrite` (provider-sourced UTC ISO 8601 timestamp), `expected` (provider-qualified workflow or check names, or `null` for unknown), `baseline` (existing integer run IDs by name), and `runs`. Use `providerDate` when available. If a saved checkpoint lacks provider time, report that gap and mark edit-triggered CI unverified. Pass only observations attributed to this description write on the pinned PR and head. Each has `check` (the same qualified name), `id` (integer run ID), `createdAt` (the triggering run's UTC ISO 8601 creation time), `status` and `conclusion`. Keep the evidence with the progress record. The script excludes baseline IDs and compares each run's creation time to the checkpoint at the provider's timestamp precision. It prints JSON with `state` and `waitingFor`. An invalid input exits 2. Report read, attribution or classification errors as unverified. When the state is `not triggered`, report ordinary CI on the verified final head and say the edit triggers no CI there. When the state is `unknown`, report the missing configuration evidence. When it is `pending`, distinguish runs still missing from those still running. Report failed fresh runs even when others are pending.
5. **Bound the wait and verify:** use the remaining time on the saved shared deadline for ordinary final-head CI and edit-triggered checks. End with a GitHub read-back of head and base for every PR whose CI is reported and the final body for the PR carrying the issue lines. If any no longer matches, discard the affected final CI, clear its `verified` record and clear `stack.bottomClosuresVerified` when the discrepancy affects evidence used for its issue lines. Report the discrepancy. Keep earlier evidence labelled with the head or pre-edit read it covered. Apply the final CI decision to the report and merge guidance even when the earlier runs on that SHA passed.

## Agents

Start each agent with the brief for its step, as [agent-briefs.md](agent-briefs.md) says. When the host lets you choose the model, use the strongest for builds, reviews and Stack, a mid-size one for Plan, Feature PR and Pull request, and the smallest for status reads. When the tickets need exploring first, one exploration agent may prepare notes. Follow [Run scratch](#run-scratch) for when to write them. Give the build agents the absolute path once the notes are saved.

- **With subagents that run in the background**, start each build in the background in its own git worktree, so builds run at once.
- **With subagents that run one at a time**, run the frontier in line order, and give each review `agents 1`.
- **With one ticket to build**, this session may write the code itself, in the adopted worktree or in one it makes with `git worktree add`. It follows the same Build prompt. This is not a deviation: the agents that `review-pr` starts did not write the code, so the review is independent.
- **Without subagents**, this session runs each step itself, one ticket at a time in line order, each build in its own `git worktree add` worktree or the adopted one, never in the main checkout. No independent review is then possible. `review-pr` stops before it reviews or posts, and this session never reviews its own code in its place. Record each ticket as `not reviewed`, with a deviation that this host cannot start agents, and go on to CI and Fix.

For an assigned ticket, dispatch the builder into the adopted worktree with automatic worktree isolation disabled. For an unassigned ticket, create a build worktree before dispatch unless resuming a saved one. Give the builder that exact path with automatic isolation disabled. Record each session-created checkout in `workerWorktrees`. Use the live inventory to determine which paths survive even when a worker returned `worktreeLeft: false`.

The run starts no background process of its own. When it is interrupted, nothing keeps polling, and the progress file holds what was done.

## Child run records

For each fresh review or fix attempt, reserve a unique run ID (for example, `openssl rand -hex 8`) and pass it in plain language with the PR URL. Ask the child to use that ID for a fresh attempt. Send the attempt's identity back to the ticket run when its log opens, before further child work. Save the returned absolute log path and start time immediately, including stops before a child scratch directory exists. When the child returns, save its outcome, covered commit (the reviewed commit for Review and the finished head for Fix) and report location on this attempt before advancing. Reconcile against these saved fields even after a newer attempt replaces the active ticket result. For an older attempt lacking a covered commit, use independently attributable evidence from that attempt's log or record the missing commit as unverified. A stop before any log opens keeps its recorded reason and has no invented path.

After interruption or compaction, read the active attempt from progress and verify the saved log's header using run-report step 1. If the path is absent, search using the already reserved unique run ID and PR target and accept only a single attributable log. Save a recovered path and start time. Never select a candidate only because it is the newest log for the PR. If a recorded log cannot be identified or a dispatched child has no evidence about whether it logged, record that gap in the parent log and **Unverified**. A proven stop before log creation needs no lost-log claim.

For a continuing fix loop, pass the original run ID and saved log identity in plain language. Ask the loop to continue that same attempt. The typed `resume <run-id>` starts a new attempt with a fresh ID. Let its recovery rules decide what work can resume and finish any outstanding report from that attempt. If a new attempt is needed, keep the prior attempt and check its report separately. When only its log survives, use it to finish that run's report with its own events and any evidence gaps before accepting a successor as the sole evidence of the ticket's outcome. Report an otherwise unrecoverable prior attempt as unverified.

## Report delivery

Use the same child attempt inventory for reconciliation on first delivery and on resume. Include attempts made by this run, attempts from any unfinished predecessor it continues, and earlier attempts whose saved results this run reuses. Use the saved parent report name to identify each attempt's run. Keep other historical attempts in the progress file.

Write one Outputs entry for every in-scope child attempt, including earlier Review and Fix attempts and stops before a log opened. Give the ticket, phase, unique run ID and outcome, with the verified report link or absolute fallback path when available. If the outcome is still unknown, say so. A newer attempt cannot replace an earlier entry.

Read the contents of every linked child report (private artifact or local fallback) for the in-scope attempts. Verify its identity and target, then compare its status, unresolved problems and evidence gaps with the outcome and covered commit saved on that attempt. If the report disagrees with the saved outcome, record the conflict and qualify the affected claim. For each attempt, list each missing, unreadable or unattributable report separately in **Unverified**. Include the ticket, PR, phase, run ID, reason and any known link or path, even if unreadable. Treat each such report as an unresolved child problem.

For each in-scope partial or blocked attempt, record a parent deviation of at least `degraded` severity. For a partial or blocked PR, record the gap and its impact as a parent deviation. Record a parent deviation for each unresolved child problem. Record a deviation for a child evidence gap only if it leaves the child's outcome or a claim the parent relies on unverified. List other evidence gaps without changing the parent status, such as compaction with an intact log that verifies the outcome.

Keep an existing `FAILED` status. Otherwise set the parent to `DEGRADED` if any in-scope attempt or PR is partial or blocked, any child problem remains unresolved, or required evidence is missing or unverified. This applies even when a later attempt completes.

Name the affected PR, attempt and source report in each summary. Summarize related evidence once when the saved outcome already covers it. Leave the detailed problems and recovered deviations in the child report. Verify these conditions again when recovering report delivery, without appending duplicate deviations for the same attempt and gap. Attribute only the ticket run's own events to it in run-report step 3, including its own build returns, even when those returns occurred during a child's work.

The delivery status in the progress file is one of:

- `pending`: no attempt to publish has started;
- `publishing`: an attempt started, and its result is not recorded;
- `published`: the report's link is recorded;
- `fallback pending`: the local report path is reserved and handover is outstanding;
- `fallback`: the person has the fallback Markdown file's path.

Apply this reconciliation rule before interpreting a search result, writing or handing over a report, or giving its closing reply: record any new publication or recovery error or retry in the saved log once. Check the log against the progress ledger, per-ticket results and the child report evidence above. Reconcile the Outputs for every PR under Report item 2, including every in-scope child attempt, before accepting a recovered artifact or handing over a fallback file. Add any missing entries and save the resulting run status and problem counts.

When a run resumes, or its context was compacted during the Report step, act on the saved status before opening a log or starting Plan. If an older ledger lacks the completion flag, recover it from the saved log and planned steps. Save finished only with evidence that every step reached its recorded outcome. Save stopped early when unfinished work is identified. If the evidence cannot settle this, use the rows below only to recover delivery and stop before opening a successor log or scheduling work. Give its link or path, what was recovered, and the missing evidence needed to resume scheduling.

| Delivery status | Action |
| --- | --- |
| `pending` | Nothing was published. Continue the run with its saved log |
| `fallback pending` | Use the saved path. If the file is missing, incomplete or stale, regenerate the complete report from the reconciled log. Hand over its absolute path and record `fallback`. Publish nothing for that run. Continue with the delivered-state row below |
| `publishing` | Search for the report, as below, before anything else |
| `published` or `fallback` | Check `closed` and the conversation for this run’s closing reply. If the reply is visible, record `closed`. If neither establishes closure, give the missing closing reply with the saved link or path as Report item 6 directs. For a finished run, stop unless the person explicitly requested a new run after the earlier closing reply. Compaction alone never starts a successor. For that new request or to resume unfinished steps, follow Settings to open a new log and retain the predecessor |

A `pending` entry with no report name comes from an older version of this skill, which did not record attempts. If the saved log establishes that the run stopped before Report, or that the original host lacked an Artifact tool, publication was impossible. Recover any existing fallback through the local-file rows below without searching for an artifact or warning of a published copy. With no fallback, save the log’s run name with `pending` and continue on the saved log. If the previous host’s capability is unknown, the current host’s lack of an Artifact tool cannot rule out an earlier attempt. Treat any unresolved attempt as `publishing` and search using the run name and start date in its log, including when an early stop left tickets outstanding. A legacy title and calendar date can match another run. Count an artifact as this run’s only when its contents identify the saved run, for example by its exact log path and start time. If attribution is uncertain, leave the candidate unclaimed. Record the uncertainty, use the existing fallback at its saved path when present and rebuild it if incomplete or stale. With no fallback, use the incomplete-search row. After a complete search proves no delivery occurred, save the run name from the log as the stable report name before continuing unfinished work.

To search, list the person's own artifacts with the host's artifact tools, through every page, and find each title that contains the report name. Also look for the fallback file that run-report step 5 writes beside the log. Apply the reconciliation rule above. Before accepting a recovered artifact, compare its reported status, counts and outcomes with the reconciled log and check its Outputs against every reconciled child attempt entry in the scoped inventory. If the recovered artifact is stale or its contents cannot be verified, retain its link in the ledger as the earlier published snapshot. Follow Report item 5 to deliver the current complete local report and identify the earlier snapshot in the closing reply. Make no further publication attempt. Otherwise apply the matching row. In the Report step, after a failed publish call, item 4 of that step applies instead:

| Search result | Action |
| --- | --- |
| One artifact has the name | Save `published` with its link. Publish nothing for that run |
| Several artifacts have the name | Save `published` with the newest one's link. Publish nothing for that run. List every link and say they are copies of one report |
| No attributable artifact was found, and a partial fallback file exists beside the saved log | Save `fallback pending` with its path and rebuild the complete file from that log. Follow the handover for that state. Publish nothing |
| No artifact was found, and a complete fallback file exists | Say that a published copy may exist if the search was incomplete. Refresh that file at the same path if its contents changed, then deliver it as the Report step says. Publish nothing for that run |
| A complete search found no artifact, and there is no fallback file | Save `pending`, continue the run with its saved log, and publish under the same name |
| The search could not run, failed or was incomplete, and there is no fallback file | The result is ambiguous. Record why the search was incomplete and say that a published copy may exist. Deliver the complete local report as Report item 5 directs. Publish nothing for that run |

After recovering a link or handing over a fallback path, follow the delivered-state row above. Read the predecessor field into the new report and closing reply, including after an interruption before its log opens.

## Resuming

A run that stops partway, from an interruption, a context limit, or a session that ended, continues when the person repeats the request or command. Reuse the ledger only when the saved settings match the requested run, including its repository and sorted issue numbers. With missing or different settings, start a fresh ledger and use Plan to rediscover existing PRs and branches on GitHub. An unfinished run keeps its saved ticket-to-path assignments when the request omits them. An explicit conflicting assignment stops the resume and names both paths. Recheck the saved branch and expected head before dispatch. Never infer ownership from the current directory or discard the mapping when clearing a ticket's build status. After an interrupted publication, compare the complete set of old and prepared tips with GitHub. If all match the prepared tips, retry restoration from the saved pre-rebase heads; if all match the old tips, rerun preflight. Mixed or unrelated heads stop the run. For a matching run, check each entry against GitHub before using it. If the saved layout has `closes` instead of `issueNumbers`, rerun Plan and `ticket_line.py layout` before any write. Replace the old layout, clear `stack.bottomClosuresVerified`, and retain the ticket results and log. A saved closing line is never acceptance evidence.

- Before Plan, idle-worktree preflight or frontier recovery, reconcile every saved hosted Build as [Tracking a hosted Build](hosted-build.md) describes. Finish collecting active workers before resuming those steps. A preserved mismatch or uncertain launch stops that ticket before another workspace or worker is created.
- A ticket whose branch or PR exists on GitHub is continued, never rebuilt or opened again. The Plan step finds its open PR, and the Build and Pull request steps reuse it. A ticket saved as `building` with no agent running for it goes back on the frontier, and so does one saved as `not built`: remove its status entry but retain its worktree record. If a stopped worker still holds the pushed ticket branch, reuse that build worktree without isolation only after matching the registered path, branch, clean status and published tip against the saved path and branch and freshly fetched origin head. Use the original starting branch and commit for Release. Stop and report any mismatch or unknown ownership before dispatch. Never switch the occupied branch in a fresh worktree.
- Before Fix starts, reuse a saved review and post only when the current pinned base and head both match the recorded reviewed base and commit, and a posted review is recorded. Read that pair with using-github’s `read.py pr <PR URL> --fresh-base`. Require state `OPEN` and full commit SHAs in both `baseBranchOid` and `headRefOid`, as in Review and post. A read error, any other state, or a missing or invalid SHA stops this ticket with the reason. Reuse CI only on its recorded head.
{% with observed='remote-pr', expected='the head recorded for that step', mismatch='Repeat a missing or stale CI read on the current head.', prefix='  ' %}
{% include "includes/verify-head.md" %}
{% endwith %}
- Before repeating a review, check GitHub for this run's posted review of the current comparison first. Use the pair from that same read to run `python3 <skill dir>/../using-github/scripts/find_attestation.py --pr <PR URL> --reviewed <current head> --base <current base>`. On a non-zero exit, stop this ticket and report the error.
  - On `found: true`, save the review’s URL, login, reviewed base and reviewed commit. If reading comments fails (`review.comments_error`), keep the review and mark it `partial` with the error.
    Count only **Deviations** in the review body as coverage gaps. If the progress file has no status for this review’s URL and comparison, mark it `partial` when there are deviations, `unposted_replies` is nonempty or reading comments fails, with all applicable reasons, and `complete` otherwise. Before CI, reconcile the interrupted review attempt under [Child run records](#child-run-records). Use the verified GitHub post as evidence for the interrupted attempt only when that attempt's saved review head, base and posting evidence identify the post. Otherwise keep the post as a separate recovered review result and record the attempt's attribution gap. Verify an existing report or finish the outstanding report from that attempt's verified log using run-report. Save the attempt's own outcome, reviewed base, reviewed commit and delivery location on that attempt. If its report cannot be verified or recovered, record the reason under **Unverified** before continuing to CI. The recovered post satisfies Review and Post, so send no second review.
  - On `ambiguous`, record a `partial` outcome with every matching review URL and login. Post nothing and continue to CI.
  - On `unknown_coverage`, record a `partial` outcome, the earlier review’s URL and login, and that its base could not be verified. Post no duplicate and continue to CI.
  - The lookup skips reviews with unclear coverage or reviewers listed under **Left out by request**. Only when the script returns `found: false` without `unknown_coverage` or `ambiguous`, run `review-pr` on the current head with the same explicit base and head. Before dispatching that retry, reconcile the prior interrupted attempt under [Child run records](#child-run-records). A saved result without a posted review does not count.
- A recorded adopted worktree is used again, with its own commits, without repeating the initial selection checks in [Adopting a worktree](#adopting-a-worktree). If the request now assigns a different one, stop and name both. The worktree's owner may have added commits, so name its commits in the report. Until the ticket's build is recorded, continue from uncommitted changes there only when this session or its own build agent made them, or the request says to continue from them. A session that goes on after context compaction is the same session. Otherwise stop before writing, change nothing there and name the files. When a row above keeps the completed Fix, bring the worktree up to the published head, as that section says. If the worktree is gone or has another branch checked out, leave it alone, report it, and continue from GitHub as a run that adopted none.
- Once Fix has started, keep Review, Post and the CI read complete. Keep their original SHAs so the report shows which commits they cover. Apply the first matching row below. Use a Stack checkpoint only when its pre-rebase head equals this Fix run's `fixed` head. If interrupted between the atomic push and its readback, compare the saved old and prepared tips with GitHub before recording the published heads. Clear that ticket's Stack checkpoint before restarting Fix on an external push.

| State on resume | Action |
| --- | --- |
| Fix has no stop reason | Resume Fix |
| Current head equals `fixed` | Keep the completed Fix |
| Current head equals the verified head published by this run's Stack | Keep the completed Fix and report the rebase |
| Any other head | Run Fix on the current head |

- The Feature PR and Stack steps already preserve existing tickets, closing lines and stack membership, so they run again as written. When Stack runs again, carry over `stack.verified` and each earlier `rebased` entry whose `headSha` is still its branch's head. Verify the changed heads again for each PR `ticket_line.py changed` still lists.
