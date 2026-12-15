# Running implement-tickets in this session

Read this when the model selects the skill from a request or the host has no Workflow tool. This session is the orchestrator. It builds the same thing the workflow builds: one GitHub stack of draft PRs, each reviewed independently and worked through with `review-fix-loop`, and a run report. The workflow script `workflows/implement-tickets.js` is the reference for every prompt below: where this file says "as the workflow's Build step", read that step's prompt in the script and give it to the agent with this run's values. The review is the exception: `review-pr` runs it, and this path takes nothing from the script's Review and Post prompts.

The orchestration follows the implement-spec skill from Matt Pocock's skills: the tickets are a task graph, a frontier of ready tickets builds at once, and agents get pointers, not pasted summaries. This path does not invoke that skill, and its builds can run without that plugin. Each review needs the plugin for `review-pr`'s `spec` reviewer: without it, no reviewer checks the change against its ticket, and the review is `partial`.

## Contents

- [Settings](#settings)
- [The progress file](#the-progress-file)
- [Adopting a worktree](#adopting-a-worktree)
- [Steps](#steps)
- [Agents](#agents)
- [Report delivery](#report-delivery)
- [Resuming](#resuming)

## Settings

Accept a GitHub issue URL or a bare issue number. Use the URL’s repository when given, and the clone’s origin remote for a bare number. Take the settings from the request or typed command, as SKILL.md's step 2 parses them: `spec`, `plan`, `tickets`, `base`, `rounds`, `agents`, `feature-branch off`. There is no `fixLoop`: each Fix phase runs `review-fix-loop`'s in-session rounds. Check them as the script's argument checks do before anything else, and stop with the same message on a bad value.

The request may also assign a worktree to the run in its own words, such as “build ticket 57 in the worktree at `/work/57`”. [Adopting a worktree](#adopting-a-worktree) says how the run uses it.

For `plan`, go straight to Plan, then stop without opening a log or publishing a run report. Give the plan in the reply, or the reason planning stopped, with each error that planning recovered from: what failed, its error, and what the session did instead. Redact tokens, secrets and credentials, and summarise file contents, customer data and internal hostnames instead of quoting them. If there were none, say so.

For every other valid request, first run `git fetch origin` to check that Git can write. When it fails because Git cannot write the shared git directory, as under some sandboxes, stop before writing anything. Name the directory and give Git's error. A linked worktree keeps its index, refs and objects there, so no commit could succeed. If the fetch fails for another reason, go on, and record the failure as a deviation once the log is open.

Then load `company-skills:run-report` now. Before Plan, read the progress file. On a resume, follow [Report delivery](#report-delivery) before choosing a log, even when all tickets are finished:

- For unfinished work with matching settings, including an interrupted report, follow [Report delivery](#report-delivery) first. It says whether the earlier run's report was already published. To continue that run, use the saved absolute path and start time to identify the existing log and append to it, including after context compaction. If the log is missing or cannot be identified, open a new one with run-report step 1 under the saved report name and record the loss as its first deviation.
- For a fresh run or one whose previous report was published or delivered as a fallback Markdown file, save a report name in the progress file with the delivery status `pending`, and retain the earlier run’s link or fallback path as a separate predecessor field in that same progress-file write. In that write, clear the previous run’s log path, start time, active delivery link or path, earlier snapshot link, status, counts, completion and closure flags. Then open a new log with step 1 under that name. Completed delivery needs no loss entry.

The report name is the run name given to run-report: `Implement tickets <spec 56, or tickets 12,13> <id>`, where `<id>` is the output of `openssl rand -hex 4`. It identifies this run's report, because run-report puts the run name in the report's title. Choose it once for each run. Keep it for a retry or a resume of that run, even when the log is lost.

If interrupted before the new log opens, the pending ledger has no start time or log path. Open its first log under the saved report name without recording a loss. Immediately save the current log’s absolute path and start time in the progress file, before Plan starts. When the request or a host rule keeps the run's own files out of the main checkout and no worktree is adopted yet, state the report name, log path and start time in the session, and save them with the status `pending` as soon as the run adopts one.

## The progress file

The progress file is saved state for resuming from any worktree. Use `git rev-parse --path-format=absolute --git-common-dir` for the shared git directory. Pass the resulting absolute progress file path to every agent. Store a spec run at `<git common dir>/implement-tickets/spec-<number>.json`. For a tickets-only run, sort the unique ticket numbers numerically and join them with hyphens. For example, `tickets 13,12` uses `tickets-12-13.json` and `tickets 12,14` uses `tickets-12-14.json` in the same directory. That directory is inside the main checkout. When the request or a host rule keeps the run's own files out of the main checkout, while Git can still write there, a run with an adopted worktree keeps the file at `<adopted worktree>/.scratch/implement-tickets/<the same file name>`. Put `*` in `.scratch/implement-tickets/.gitignore` there, so the worktree stays clean. This is not a deviation.

To look for an earlier run, read `.scratch/implement-tickets/<the same file name>` under every path that `git worktree list` prints, and the file in the shared git directory where it can be read. Read only this run's file name: the others belong to other runs. If more than one place holds it, read the one written last. A run resumed from another directory then uses the adopted worktree that the file records. When the adopted worktree holds one, keep writing there.

Write the file after every step that changes GitHub or a branch. It holds:

- the report name, the absolute log path, the start time, and the report’s [delivery status](#report-delivery) with its link or fallback path, any earlier snapshot link, and the predecessor link or path;
- the run status and problem counts, whether the run finished its steps or stopped early, and whether its closing reply was given (`closed`);
- the repository, spec number, sorted explicit ticket list and effective command settings, including the base and layout options;

- the plan: repository, default branch, the line, the layout (feature PR, `feature-branch off`, or an existing ticket-bottom stack), and the feature PR's number and branch;
- the adopted worktree, if any: its path, branch and starting commit;
- for each ticket: its branch, PR number, the head each step saw (`built`, `reviewed`, `posted`, `ciWaited`, `fixed`), the review's URL, posting login, status, areas not covered in full and run report link, whether Fix started, its stop reason, the head verified after a Stack push, and the ticket's status;
- the ledger: every decision and deviation, with its ticket and step.

The file is a working record for this session and for a resume. It never outranks GitHub: before acting on an entry, read the branch or PR it names.

Follow run-report step 2 throughout the run. Append each deviation when it happens, including during read-only steps. Agents return their deviations to this session. Only this session writes the log, and it appends each agent’s deviations as soon as the agent returns, before acting on its result.

## Adopting a worktree

A tool such as Orca can make a worktree for a ticket before the run starts. A run that builds one ticket can adopt it: build in it, on the branch already checked out there. Whoever made an adopted worktree still owns it ([ADR 0028](https://github.com/cipherstash/skills/blob/main/docs/adr/0028-a-single-ticket-run-may-adopt-a-worktree.md)).

Choose the worktree after Plan and before any other step writes. Only the run log and its entry in the progress file come earlier. A run with more than one ticket to build adopts none. If the request assigned it a worktree, say in the report that the run did not use it.

Run `git fetch origin` first. `<base>` below is the base the Build step chooses for the ticket.

1. **The request assigns a worktree.** Use that one. Stop before writing, name the path, and say what is wrong when any of these is true:
   - It is not a linked worktree of this clone. `git worktree list` in the working directory does not show it, or `git rev-parse --path-format=absolute --git-dir --git-common-dir` prints the same path twice there. The same path twice means the main checkout, which a run never adopts.
   - `git status --porcelain` prints anything there.
   - It has no branch checked out, or has the default branch checked out.
   - The ticket already has an open PR, or a branch that an earlier try pushed, under another branch name.
   - Origin has a branch of the same name that is not the head of the ticket's open PR, and `git merge-base --is-ancestor origin/<branch> origin/<base>` fails. It holds commits the build would not include, so the push would be refused. Name the worktree's HEAD and the tip of `origin/<branch>`.
2. **The request assigns none.** Adopt the working directory's worktree when all of these are true. Otherwise create a worktree as [Agents](#agents) says, and record as a decision which condition failed.
   - The run's complete line is one PR.
   - None of the problems in item 1 applies to it.
   - Its branch is the head of the ticket's open PR, or has no commits of its own: `git rev-list HEAD --not --exclude=origin/<branch> --remotes=origin` prints nothing.
3. **Check the base.** The branch starts from the right base when `git merge-base --is-ancestor HEAD origin/<base>` succeeds. Then run `git merge --ff-only --no-overwrite-ignore origin/<base>`, which keeps an ignored file such as `.env` that an incoming commit would replace. If the check fails or the merge is refused, stop before writing. Report both commits, the worktree's HEAD and the tip of `origin/<base>`, and any file Git names. When the branch is the head of the ticket's own open PR, use `origin/<branch>` in place of `origin/<base>` in this item.
4. **Record it.** Save the worktree's path, its branch and the commit it started from in the progress file, marked as adopted.

In an adopted worktree:

- Run the review, CI and Fix steps from its root. The `.scratch/` files of `review-pr` and `review-fix-loop`, and any exploration notes, then go there, not in the directory the session started in.
- Give a build agent the worktree's path, and start it without worktree isolation. Leave out the script's `START` and `RELEASE` rules and its instructions to create or switch branches. The branch keeps its name and stays checked out when the work ends. Push it with `git push origin HEAD:refs/heads/<branch>`, because it may track the base branch.
- Never remove, reset, clean or stash the worktree. Never detach it or switch its branch. Keep it out of `worktreesLeft`, and never advise anyone to remove it.
- When the fix loop returns, for whatever reason, or a resume keeps its completed Fix, bring the worktree up to the published head. Run `git fetch origin`. When `git status --porcelain` prints nothing and the recorded branch is checked out, run `git merge --ff-only --no-overwrite-ignore origin/<branch>`. Then check that its HEAD is the PR's head on GitHub. When the worktree is not clean, is on another branch, or the merge is refused, change nothing there. Report its path, its HEAD and the published head, and say that it is behind.
- When the run's complete line has other PRs, stacking-pull-requests treats the adopted worktree as someone else's and stops the Stack step. Report that stop.

## Steps

1. **Plan.** Run the workflow's Plan step: read-only, REST through `gh api`, existing-stack discovery included. Without an explicit ticket list, use the complete sub-issue list when it has any entries. Only a successfully read empty list makes the named issue itself the candidate. For a direct ticket, use the original issue number for the progress filename and treat the issue as the ticket when planning the PR and its closing line. Then apply the script's checks in order: skip closed and unlabelled tickets, take a skipped blocker's state from its ticket entry, refuse a cycle, build the line (blockers first, then ticket number), and stop when the existing stack cannot be verified or does not match the requested layout. With `plan`, report the plan and each error this step recovered from, and stop. Stop when the working directory is a clone of another repository, naming both. Then choose the worktree, as [Adopting a worktree](#adopting-a-worktree) says.
2. **Feature PR.** With a feature branch in the layout, run the workflow's Feature PR step before any build, in a worktree of its own.
3. **Build the frontier.** A ticket is on the frontier when every blocker in this run has an open PR and every blocker outside it is closed or has an open PR in this repository. Compute the frontier from the progress file, never from GitHub's blocked-by counts, which drop only when a blocker closes. Start a build agent for each frontier ticket, up to `agents` at once (4 by default). When the run builds one ticket, this session may build it instead, as [Agents](#agents) says. Choose the base for both Build and PR as the workflow does. If `existingMemberFor(t)` finds the ticket's open PR in the verified ticket-bottom stack, use that member's recorded base. Otherwise use `baseFor(t, blockerPrs).base`. When a build returns `done` with a pushed `headSha`, open or update its draft PR as the workflow's PR step does, record it, and recompute the frontier. A build that is blocked, failed, or pushed nothing gets no PR, and the tickets that need it are not built.
4. **Review, check CI, fix.** For each PR, once it opens:
   1. **Review and post.** Read the PR's `base.sha` and `head.sha` over REST. Then run `company-skills:review-pr` in this session on the PR's URL with `base <base.sha> head <head.sha> agents <slots>`, where `<slots>` comes from [The agent budget](#the-agent-budget). This session coordinates the review itself, because a subagent may have no way to start the reviewers. `review-pr` picks the reviewers, verifies their findings, sends a checklist area they missed to another reviewer, and posts one review, even with no findings. Add no reviewer, brief, finding or posting step of your own, and post nothing when it stops. When it returns:
      - Save the result in the progress file before anything else: the reviewed commit, the review's URL, the posting login, the status, each area not covered in full, and the link to its run report or its fallback file. A later step that fails never removes it.
      - Log the outcome with that link in the ticket run's log. `review-pr` keeps its own entries in its own log.
      - The status is `complete` or `partial`, as `review-pr` gives it, or `not reviewed` when it stopped before any review was completed. For the last two, record a deviation on this ticket that names what was missing, such as no agent to verify the findings independently.
      - Go on to CI and Fix, whatever the status.
   2. Read CI once on the current head with foreground requests. Record the head and check results and proceed to Fix even if CI is pending. Start no polling process or timer. Request no review.
   3. Before every call, mark Fix as started and clear its previous stop reason and `fixed` head. Run `company-skills:review-fix-loop` on the PR's URL with the round cap and the run's `agents`, which runs its rounds in this session, as its "Running the rounds in this session" section says. Hand it no review findings: it reads the posted review from GitHub and applies its own trust rules. Run one fix loop at a time: the loops share the clone's refs. Each loop keeps its own run-report log. Record its outcome in the ticket run’s log with the published report link or the absolute path to the fallback Markdown file it returned. Include that link or path with the outcome in the parent report. Keep the loop’s individual entries in its own log. When the loop returns, save its stop reason and the head it finished on as `fixed`. Note whether the account the review was posted as is trusted, as the script does. Then bring an adopted worktree up to the published head, as [Adopting a worktree](#adopting-a-worktree) says.

   Reviews and CI reads for one PR can run while other tickets build. Start the fix loops after every build and review has returned: this session runs each fix loop itself, and must stay free to start builds as the frontier opens.
5. **Stack.** Wait until every ticket's fix loop has returned or failed and every ticket without a PR has a recorded outcome. Assemble the full line as the workflow does, including existing members and the feature PR when present. If any planned ticket lacks a branch or PR, or the number of distinct entries differs from the planned stack size, skip Stack and record the workflow's deviation: “A planned ticket has no pull request. The Stack phase cannot publish the complete line.” For a complete line of one PR, skip Stack and report the single PR. For a complete line of two or more PRs, run the workflow's Stack step: stacking-pull-requests' REST path, one atomic leased push, bases, then one GitHub stack, read back. Save the old and prepared tips before the atomic push. Verify each published tip against GitHub and record each head this run rebased. A rebase after Fix leaves the new commit without review or known CI.
6. **Report.** Finish run-report steps 2 through 6 from the current log, in this order:
   1. Apply the reconciliation rule in [Report delivery](#report-delivery).
   2. Write the results into the report's Outputs section, so the published copy is complete:
      - Give each ticket's outcome: its PR, CI state, open findings and why its fix loop stopped, or why it has no PR.
      - Then give each ticket's review: its status, the reviewed commit, the review's URL and posting login, each area not covered in full, and what was missing. Say plainly that a ticket was not reviewed or only partly reviewed.
      - Give each nested run's report link or fallback report path, and the progress file's path. Name each directory under `.scratch/implement-tickets/` and each worktree that the run leaves. Name an adopted worktree apart from those, with its path, its branch, and whether it is at the published head.
      - Give the stack as GitHub reports it, and the merge instructions only when the read-back stack holds every planned PR, as the workflow's Report step says. When the complete line is one verified PR into the default branch, say to mark that PR Ready and merge it once it is reviewed and green. If the planned line is incomplete or unverified, name the gap and say to hold the merge.
   3. Save the run status, problem counts, and whether the run finished its steps or stopped early before choosing a delivery method. When the host's Artifact tool is unavailable, go straight to the fallback in item 5. Otherwise save the delivery status as `publishing` in the progress file.
   4. Publish the report. Make at most one publish call here. As soon as the call returns a link, save `published` with that link, before any other action. A call that fails or times out can still have created the report, so apply the reconciliation rule and search for it once, as [Report delivery](#report-delivery) says. If the search finds the report, keep its link as an earlier snapshot: it predates the error. Identify it in the closing reply and deliver the current local report. If it finds no match or cannot settle the question, use the fallback without another publish call. In the second case say that a published copy may exist.
   5. When delivery needs a local file, save `fallback pending` with the intended absolute path before writing run-report step 5's complete Markdown report there. Give the person the fallback Markdown file’s absolute path, then save `fallback` with that path in the progress file once the path is handed over.
   6. Finish the reply with the supporting details first: what SKILL.md's step 4 lists, with the same merge instructions as the report, the adopted worktree's details, and the progress file's path. Leave that file in place. Include the publish error if one occurred. For this skill, end with the status, the problem counts and the report link or the fallback file’s absolute path. This closing replaces run-report step 6. Write nothing after it in the reply. When the host can write after sending the visible closing reply, record `closed` before the turn ends. Otherwise establish closure from that reply on resume.

### The agent budget

`agents` caps every agent active at once across the run, the review's included:

- `<slots>` is `agents` less the agents that are running when the review starts, at least 1. With no free slot, the review waits for one.
- Hold those slots until `review-pr` returns. Its scope agent, reviewers, verifiers and cross-check delegates all run in them, so start no other agent there. A build that becomes ready meanwhile waits unless another slot is free.
- Run one review at a time. Start a ready build before a waiting review, since other tickets can be waiting for that build.
- With `agents 2` and one build running, the review gets `agents 1`, and its reviewers and verifiers run one after another. Each is still a separate agent, so the review stays independent.
- A fix loop starts once every build and review has returned, so it gets the whole `agents` number.
- A built-in review skill or command can start agents of its own, which no cap reaches. `review-pr` reports them. Copy that into this ticket's results.

## Agents

Give each agent pointers: the ticket's URL, the spec's URL, the branch and base, the checks list, and the progress file's path. Never paste the spec or ticket text. When the tickets need exploring first, one exploration agent may write notes to a new run directory under `.scratch/implement-tickets/` at the root of the adopted worktree, or of this working tree when there is none, with `*` in that run directory’s `.gitignore`, and the build agents read them by path.

- **With subagents that run in the background**, start each build in the background in its own git worktree, so builds run at once. Start each agent with the rules block the script calls `RULES`, its `START` and `RELEASE` worktree rules, and the step's own prompt.
- **With subagents that run one at a time**, run the frontier in line order, and give each review `agents 1`.
- **With one ticket to build**, this session may write the code itself, in the adopted worktree or in one it makes with `git worktree add`. It follows the same Build prompt. This is not a deviation: the agents that `review-pr` starts did not write the code, so the review is independent.
- **Without subagents**, this session runs each step itself, one ticket at a time in line order, each build in its own `git worktree add` worktree or the adopted one, never in the main checkout. No independent review is then possible. `review-pr` stops before it reviews or posts, and this session never reviews its own code in its place. Record each ticket as `not reviewed`, with a deviation that this host cannot start agents, and go on to CI and Fix.

Record each worktree an agent may leave, with its path, as the workflow's `worktreesLeft` does. An adopted worktree is not one of them.

A version manager such as mise can refuse to run in a new worktree, because it does not trust the configuration file at that path. Every agent, and this session, then runs the pinned tool versions directly and changes no trust setting, as “A new worktree” in `review-fix`'s `references/checks.md` says.

## Report delivery

The delivery status in the progress file is one of:

- `pending`: no attempt to publish has started;
- `publishing`: an attempt started, and its result is not recorded;
- `published`: the report's link is recorded;
- `fallback pending`: the local report path is reserved and handover is outstanding;
- `fallback`: the person has the fallback Markdown file's path.

Apply this reconciliation rule before interpreting a search result, writing or handing over a report, or giving its closing reply: record any new publication or recovery error or retry in the saved log once. Check the log against the progress ledger and per-ticket results, add any missing entries, and save the resulting run status and problem counts.

When a run resumes, or its context was compacted during the Report step, act on the saved status before opening a log or starting Plan. If an older ledger lacks the completion flag, recover it from the saved log and planned steps. Save finished only with evidence that every step reached its recorded outcome. Save stopped early when unfinished work is identified. If the evidence cannot settle this, use the rows below only to recover delivery and stop before opening a successor log or scheduling work. Give its link or path, what was recovered, and the missing evidence needed to resume scheduling.

| Delivery status | Action |
| --- | --- |
| `pending` | Nothing was published. Continue the run with its saved log |
| `fallback pending` | Use the saved path. If the file is missing, incomplete or stale, regenerate the complete report from the reconciled log. Hand over its absolute path and record `fallback`. Publish nothing for that run. Continue with the delivered-state row below |
| `publishing` | Search for the report, as below, before anything else |
| `published` or `fallback` | Check `closed` and the conversation for this run’s closing reply. If the reply is visible, record `closed`. If neither establishes closure, give the missing closing reply with the saved link or path as Report item 6 directs. For a finished run, stop unless the person explicitly requested a new run after the earlier closing reply. Compaction alone never starts a successor. For that new request or to resume unfinished steps, follow Settings to open a new log and retain the predecessor |

A `pending` entry with no report name comes from an older version of this skill, which did not record attempts. If the saved log establishes that the run stopped before Report, or that the original host lacked an Artifact tool, publication was impossible. Recover any existing fallback through the local-file rows below without searching for an artifact or warning of a published copy. With no fallback, save the log’s run name with `pending` and continue on the saved log. If the previous host’s capability is unknown, the current host’s lack of an Artifact tool cannot rule out an earlier attempt. Treat any unresolved attempt as `publishing` and search using the run name and start date in its log, including when an early stop left tickets outstanding. A legacy title and calendar date can match another run. Count an artifact as this run’s only when its contents identify the saved run, for example by its exact log path and start time. If attribution is uncertain, leave the candidate unclaimed. Record the uncertainty, use the existing fallback at its saved path when present and rebuild it if incomplete or stale. With no fallback, use the incomplete-search row. After a complete search proves no delivery occurred, save the run name from the log as the stable report name before continuing unfinished work.

To search, list the person's own artifacts with the host's artifact tools, through every page, and find each title that contains the report name. Also look for the fallback file that run-report step 5 writes beside the log. Apply the reconciliation rule above. Before accepting a recovered artifact, compare its reported status, counts and outcomes with the reconciled log. If the recovered artifact is stale or its contents cannot be verified, retain its link in the ledger as the earlier published snapshot. Follow Report item 5 to deliver the current complete local report and identify the earlier snapshot in the closing reply. Make no further publication attempt. Otherwise apply the matching row. In the Report step, after a failed publish call, item 4 of that step applies instead:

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

A run that stops partway, from an interruption, a context limit, or a session that ended, continues when the person repeats the request or command. Reuse the ledger only when the saved settings match the requested run, including its repository, spec and explicit tickets. With missing or different settings, start a fresh ledger and use Plan to rediscover existing PRs and branches on GitHub. For a matching run, check each entry against GitHub before using it:

- A ticket whose branch or PR exists on GitHub is continued, never rebuilt or opened again. The Plan step finds its open PR, and the Build and PR steps reuse it.
- Before Fix starts, a review, a posted review, or a CI result counts only when its recorded head is the PR's head now. Repeat a missing or stale step on the current head.
- Before repeating a review, check GitHub for this run's posted review of the current head first, with the calls and the script in step 9.1 of `review-pr`. If it is there, save its URL, login and reviewed commit, and continue to CI. When the progress file has no status for it, the status is `partial` when the review has a **Deviations** section or the script's `unposted_replies` is not empty, with the reasons from both, and `complete` otherwise. If no such review is there, run `review-pr` on the current head. A saved result with no posted review is no review.
- Once Fix has started, keep Review, Post and the CI read complete. Keep their original SHAs so the report shows which commits they cover. Apply the first matching row below. Use a Stack checkpoint only when its pre-rebase head equals this Fix run's `fixed` head. If interrupted between the atomic push and its readback, compare the saved old and prepared tips with GitHub before recording the published heads. Clear that ticket's Stack checkpoint before restarting Fix on an external push.

| State on resume | Action |
| --- | --- |
| Fix has no stop reason | Resume Fix |
| Current head equals `fixed` | Keep the completed Fix |
| Current head equals the verified head published by this run's Stack | Keep the completed Fix and report the rebase |
| Any other head | Run Fix on the current head |

- A recorded adopted worktree is used again, with its own commits, without repeating the checks in [Adopting a worktree](#adopting-a-worktree). If the request now assigns a different one, stop and name both. The worktree's owner may have added commits, so name its commits in the report. Until the ticket's build is recorded, continue from uncommitted changes there only when this session or its own build agent made them, or the request says to continue from them. A session that goes on after context compaction is the same session. Otherwise stop before writing, change nothing there and name the files. When a row above keeps the completed Fix, bring the worktree up to the published head, as that section says. If the worktree is gone or has another branch checked out, leave it alone, report it, and continue from GitHub as a run that adopted none.
- The Feature PR and Stack steps already preserve existing tickets, closing lines and stack membership, so they run again as written.

With `base <branch>`, the run reuses that feature branch as the workflow does.
