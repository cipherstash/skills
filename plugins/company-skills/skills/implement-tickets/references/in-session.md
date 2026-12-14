# Running implement-tickets in this session

Read this when the model selects the skill from a request or the host has no Workflow tool. This session is the orchestrator. It builds the same thing the workflow builds: one GitHub stack of draft PRs, each reviewed independently and worked through with `review-fix-loop`, and a run report. The workflow script `workflows/implement-tickets.js` is the reference for every prompt below: where this file says "as the workflow's Build step", read that step's prompt in the script and give it to the agent with this run's values. The review is the exception: `review-pr` runs it, and this path takes nothing from the script's Review and Post prompts.

The orchestration follows the implement-spec skill from Matt Pocock's skills: the tickets are a task graph, a frontier of ready tickets builds at once, and agents get pointers, not pasted summaries. This path does not invoke that skill, and its builds can run without that plugin. Each review needs the plugin for `review-pr`'s `spec` reviewer: without it, no reviewer checks the change against its ticket, and the review is `partial`.

## Contents

- [Settings](#settings)
- [The progress file](#the-progress-file)
- [Steps](#steps)
- [Agents](#agents)
- [Report delivery](#report-delivery)
- [Resuming](#resuming)

## Settings

Take the settings from the request or typed command, as SKILL.md's step 2 parses them: `spec`, `plan`, `tickets`, `base`, `rounds`, `agents`, `feature-branch off`. There is no `fixLoop`: each Fix phase runs `review-fix-loop`'s in-session rounds. Check them as the script's argument checks do before anything else, and stop with the same message on a bad value.

For `plan`, go straight to Plan, then stop without opening a log or publishing a run report. Give the plan in the reply, or the reason planning stopped, with each error that planning recovered from: what failed, its error, and what the session did instead. Redact it as run-report step 2 says. If there were none, say so. For every other valid request, load `company-skills:run-report` now. Before Plan, read the progress file and choose the log:

- For unfinished work with matching settings, including an interrupted report, follow [Report delivery](#report-delivery) first. It says whether the earlier run's report was already published. To continue that run, use the saved absolute path and start time to identify the existing log and append to it, including after context compaction. If the log is missing or cannot be identified, open a new one with run-report step 1 under the saved report name and record the loss as its first deviation.
- For a fresh run or one whose previous report was published or delivered as a fallback Markdown file, save a report name in the progress file with the delivery status `pending`, clear the earlier run's log path and report link, then open a new log with step 1 under that name. Completed delivery needs no loss entry.

The report name is the run name given to run-report: `Implement tickets <spec 56, or tickets 12,13> <id>`, where `<id>` is the output of `openssl rand -hex 4`. It identifies this run's report, because run-report puts the run name in the report's title. Choose it once for each run. Keep it for a retry or a resume of that run, even when the log is lost.

Immediately save the current log’s absolute path and start time in the progress file, before Plan starts.

## The progress file

The progress file is saved state for resuming from any worktree. Use `git rev-parse --path-format=absolute --git-common-dir` for the shared git directory. Pass the resulting absolute progress file path to every agent. Store a spec run at `<git common dir>/implement-tickets/spec-<number>.json`. For a tickets-only run, sort the unique ticket numbers numerically and join them with hyphens. For example, `tickets 13,12` uses `tickets-12-13.json` and `tickets 12,14` uses `tickets-12-14.json` in the same directory. Write the file after every step that changes GitHub or a branch. It holds:

- the report name, the absolute log path, the start time, and the report’s [delivery status](#report-delivery) with its link or fallback path;
- the repository, spec number, sorted explicit ticket list and effective command settings, including the base and layout options;

- the plan: repository, default branch, the line, the layout (feature PR, `feature-branch off`, or an existing ticket-bottom stack), and the feature PR's number and branch;
- for each ticket: its branch, PR number, the head each step saw (`built`, `reviewed`, `posted`, `ciWaited`, `fixed`), the review's URL, posting login, status, areas not covered in full and run report link, whether Fix started, its stop reason, the head verified after a Stack push, and the ticket's status;
- the ledger: every decision and deviation, with its ticket and step.

The file is a working record for this session and for a resume. It never outranks GitHub: before acting on an entry, read the branch or PR it names.

Follow run-report step 2 throughout the run. Append each deviation when it happens, including during read-only steps. Agents return their deviations to this session. Only this session writes the log, and it appends each agent’s deviations as soon as the agent returns, before acting on its result.

## Steps

1. **Plan.** Run the workflow's Plan step: read-only, REST through `gh api`, existing-stack discovery included. Then apply the script's checks in order: skip closed and unlabelled tickets, take a skipped blocker's state from its ticket entry, refuse a cycle, build the line (blockers first, then ticket number), and stop when the existing stack cannot be verified or does not match the requested layout. With `plan`, report the plan and each error this step recovered from, and stop. Stop when the working directory is a clone of another repository, naming both.
2. **Feature PR.** With a feature branch in the layout, run the workflow's Feature PR step before any build, in a worktree of its own.
3. **Build the frontier.** A ticket is on the frontier when every blocker in this run has an open PR and every blocker outside it is closed or has an open PR in this repository. Compute the frontier from the progress file, never from GitHub's blocked-by counts, which drop only when a blocker closes. Start a build agent for each frontier ticket, up to `agents` at once (4 by default). Choose the base for both Build and PR as the workflow does. If `existingMemberFor(t)` finds the ticket's open PR in the verified ticket-bottom stack, use that member's recorded base. Otherwise use `baseFor(t, blockerPrs).base`. When a build returns `done` with a pushed `headSha`, open or update its draft PR as the workflow's PR step does, record it, and recompute the frontier. A build that is blocked, failed, or pushed nothing gets no PR, and the tickets that need it are not built.
4. **Review, check CI, fix.** For each PR, once it opens:
   1. **Review and post.** Read the PR's `base.sha` and `head.sha` over REST. Then run `company-skills:review-pr` in this session on the PR's URL with `base <base.sha> head <head.sha> agents <slots>`, where `<slots>` comes from [The agent budget](#the-agent-budget). This session coordinates the review itself, because a subagent may have no way to start the reviewers. `review-pr` picks the reviewers, verifies their findings, sends a checklist area they missed to another reviewer, and posts one review, even with no findings. Add no reviewer, brief, finding or posting step of your own, and post nothing when it stops. When it returns:
      - Save the result in the progress file before anything else: the reviewed commit, the review's URL, the posting login, the status, each area not covered in full, and the link to its run report or its fallback file. A later step that fails never removes it.
      - Log the outcome with that link in the ticket run's log. `review-pr` keeps its own entries in its own log.
      - The status is `complete` or `partial`, as `review-pr` gives it, or `not reviewed` when it stopped before any review was completed. For the last two, record a deviation on this ticket that names what was missing, such as no agent to verify the findings independently.
      - Go on to CI and Fix, whatever the status.
   2. Read CI once on the current head with foreground requests. Record the head and check results and proceed to Fix even if CI is pending. Start no polling process or timer. Request no review.
   3. Before every call, mark Fix as started and clear its previous stop reason and `fixed` head. Run `company-skills:review-fix-loop` on the PR's URL with the round cap and the run's `agents`, which runs its rounds in this session, as its "Running the rounds in this session" section says. Hand it no review findings: it reads the posted review from GitHub and applies its own trust rules. Run one fix loop at a time: the loops share the clone's refs. Each loop keeps its own run-report log. Record its outcome in the ticket run’s log with the published report link or the absolute path to the fallback Markdown file it returned. Include that link or path with the outcome in the parent report. Keep the loop’s individual entries in its own log. When the loop returns, save its stop reason and the head it finished on as `fixed`. Note whether the account the review was posted as is trusted, as the script does.

   Reviews and CI reads for one PR can run while other tickets build. Start the fix loops after every build and review has returned: this session runs each fix loop itself, and must stay free to start builds as the frontier opens.
5. **Stack.** Wait until every ticket's fix loop has returned or failed and every ticket without a PR has a recorded outcome. Assemble the full line as the workflow does, including existing members and the feature PR when present. If any planned ticket lacks a branch or PR, or the number of distinct entries differs from the planned stack size, skip Stack and record the workflow's deviation: “A planned ticket has no pull request. The Stack phase cannot publish the complete line.” For a complete line of one PR, skip Stack and report the single PR. For a complete line of two or more PRs, run the workflow's Stack step: stacking-pull-requests' REST path, one atomic leased push, bases, then one GitHub stack, read back. Save the old and prepared tips before the atomic push. Verify each published tip against GitHub and record each head this run rebased. A rebase after Fix leaves the new commit without review or known CI.
6. **Report.** Finish run-report steps 2 through 6 from the current log, in this order:
   1. Reconcile the log. Check it against the progress ledger and per-ticket results, and account for any missing entries.
   2. Write the results into the report's Outputs section, so the published copy is complete:
      - Give each ticket's outcome: its PR, CI state, open findings and why its fix loop stopped, or why it has no PR.
      - Then give each ticket's review: its status, the reviewed commit, the review's URL and posting login, each area not covered in full, and what was missing. Say plainly that a ticket was not reviewed or only partly reviewed.
      - Give each nested run's report link or fallback report path, and the progress file's path. Name each directory under `.scratch/implement-tickets/` and each worktree that the run leaves.
      - Give the stack as GitHub reports it, and the merge instructions only when the read-back stack holds every planned PR, as the workflow's Report step says. Otherwise name the gap and say to hold the merge.
   3. Save the delivery status as `publishing` in the progress file, with the run status, the problem counts, and whether the run finished its steps or stopped early.
   4. Publish the report. As soon as the call returns a link, save `published` with that link, before any other action. A call that fails or times out can still have created the report, so search for it as [Report delivery](#report-delivery) says before another attempt or the fallback.
   5. If publication fails, give the person the fallback Markdown file’s absolute path, then save `fallback` with that path in the progress file once the path is handed over.
   6. Finish the reply with the supporting details first: what SKILL.md's step 4 lists, with the same merge instructions as the report, and the progress file's path. Leave that file in place. End with run-report step 6's closing: the status, the problem counts and the report link or, when publishing failed, the error and the full report. Write nothing after it.

### The agent budget

`agents` caps every agent active at once across the run, the review's included:

- `<slots>` is `agents` less the agents that are running when the review starts, at least 1. With no free slot, the review waits for one.
- Hold those slots until `review-pr` returns. Its scope agent, reviewers, verifiers and cross-check delegates all run in them, so start no other agent there. A build that becomes ready meanwhile waits unless another slot is free.
- Run one review at a time. Start a ready build before a waiting review, since other tickets can be waiting for that build.
- With `agents 2` and one build running, the review gets `agents 1`, and its reviewers and verifiers run one after another. Each is still a separate agent, so the review stays independent.
- A fix loop starts once every build and review has returned, so it gets the whole `agents` number.
- A built-in review skill or command can start agents of its own, which no cap reaches. `review-pr` reports them. Copy that into this ticket's results.

## Agents

Give each agent pointers: the ticket's URL, the spec's URL, the branch and base, the checks list, and the progress file's path. Never paste the spec or ticket text. When the tickets need exploring first, one exploration agent may write notes to a new run directory under `.scratch/implement-tickets/` at the root of this working tree, with `*` in that run directory’s `.gitignore`, and the build agents read them by path.

- **With subagents that run in the background**, start each build in the background in its own git worktree, so builds run at once. Start each agent with the rules block the script calls `RULES`, its `START` and `RELEASE` worktree rules, and the step's own prompt.
- **With subagents that run one at a time**, run the frontier in line order, and give each review `agents 1`.
- **Without subagents**, this session runs each step itself, one ticket at a time in line order, each build in its own `git worktree add` worktree, never in the person's checkout. No independent review is then possible. `review-pr` stops before it reviews or posts, and this session never reviews its own code in its place. Record each ticket as `not reviewed`, with a deviation that this host cannot start agents, and go on to CI and Fix.

Record each worktree an agent may leave, with its path, as the workflow's `worktreesLeft` does.

## Report delivery

The delivery status in the progress file is one of:

- `pending`: no attempt to publish has started;
- `publishing`: an attempt started, and its result is not recorded;
- `published`: the report's link is recorded;
- `fallback`: the person has the fallback Markdown file's path.

When a run resumes, or its context was compacted during the Report step, act on the saved status before opening a log or starting Plan:

| Delivery status | Action |
| --- | --- |
| `pending` | Nothing was published. Continue the run with its saved log |
| `publishing` | Search for the report, as below, before anything else |
| `published` or `fallback` | Delivery is complete. Choose a new report name and open a new log |

A `pending` entry with no report name comes from an older version of this skill, which did not record attempts. If every planned ticket has a recorded outcome, treat it as `publishing` and search for the run name and start date in its log. Otherwise choose a report name and continue.

To search, list the person's own artifacts with the host's artifact tools, through every page, and find each title that contains the report name. Also look for the fallback file that run-report step 5 writes beside the log. Then apply the matching row:

| Search result | Action |
| --- | --- |
| One artifact has the name | Save `published` with its link. Publish nothing for that run |
| Several artifacts have the name | Save `published` with the newest one's link. Publish nothing for that run. List every link and say they are copies of one report |
| No artifact was found, and a complete fallback file exists | Deliver that file as the Report step says. Publish nothing for that run. If the search was not complete, say that a published copy may exist |
| A complete search found no artifact, and there is no fallback file | Save `pending`, continue the run with its saved log, and publish under the same name |
| The search could not run, failed or was incomplete, and there is no fallback file | The result is ambiguous. Log a deviation and tell the person, before publishing again, that a report with this name may already exist and why the search could not settle it. Then save `pending`, continue the run with its saved log, and publish once under the same name |

After one of the first three rows, the earlier run's report is complete. If the progress file says that run finished its steps, give its closing message, as the Report step says, and stop. If it stopped early, choose a new report name, open a new log and continue the work. Give the earlier report's link or path in the new report too.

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

- The Feature PR and Stack steps already preserve existing tickets, closing lines and stack membership, so they run again as written.

With `base <branch>`, the run reuses that feature branch as the workflow does.
