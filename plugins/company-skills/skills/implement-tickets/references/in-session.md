# Running implement-tickets in this session

Read this when the model selects the skill from a request or the host has no Workflow tool. This session is the orchestrator. It builds the same thing the workflow builds: one GitHub stack of draft PRs, each reviewed independently and worked through with `review-fix-loop`, and a run report. The workflow script `workflows/implement-tickets.js` is the reference for every prompt below: where this file says "as the workflow's Build step", read that step's prompt in the script and give it to the agent with this run's values.

The orchestration follows the implement-spec skill from Matt Pocock's skills: the tickets are a task graph, a frontier of ready tickets builds at once, and agents get pointers, not pasted summaries. This path does not invoke that skill, and needs nothing from that plugin.

## Contents

- [Settings](#settings)
- [The progress file](#the-progress-file)
- [Steps](#steps)
- [Agents](#agents)
- [Resuming](#resuming)

## Settings

Accept a GitHub issue URL or a bare issue number. Use the URL’s repository when given, and the clone’s origin remote for a bare number. Take the settings from the request or typed command, as SKILL.md's step 2 parses them: `spec`, `plan`, `tickets`, `base`, `rounds`, `agents`, `feature-branch off`. There is no `fixLoop`: each Fix phase runs `review-fix-loop`'s in-session rounds. Check them as the script's argument checks do before anything else, and stop with the same message on a bad value.

For `plan`, go straight to Plan, give the plan and stop without opening a log or publishing a run report. For every other valid request, load `company-skills:run-report` now. Before Plan, read the progress file and choose the log:

- For unfinished work with matching settings, use the saved absolute path and start time to identify the existing log and append to it, including after context compaction. If the log is missing or cannot be identified, open a new one with run-report step 1 and record the loss as its first deviation.
- For a fresh run or one whose previous report was published or delivered as a fallback Markdown file, open a new log with step 1. Completed delivery needs no loss entry.

Immediately save the current log’s absolute path and start time in the progress file and mark report delivery as pending.

## The progress file

The progress file is saved state for resuming from any worktree. Use `git rev-parse --path-format=absolute --git-common-dir` for the shared git directory. Pass the resulting absolute progress file path to every agent. Store a spec run at `<git common dir>/implement-tickets/spec-<number>.json`. For a tickets-only run, sort the unique ticket numbers numerically and join them with hyphens. For example, `tickets 13,12` uses `tickets-12-13.json` and `tickets 12,14` uses `tickets-12-14.json` in the same directory. Write the file after every step that changes GitHub or a branch. It holds:

- the absolute log path, start time and the report’s delivery status (pending, published, or delivered as a fallback file);
- the repository, spec number, sorted explicit ticket list and effective command settings, including the base and layout options;

- the plan: repository, default branch, the line, the layout (feature PR, `feature-branch off`, or an existing ticket-bottom stack), and the feature PR's number and branch;
- for each ticket: its branch, PR number, the head each step saw (`built`, `reviewed`, `posted`, `ciWaited`, `fixed`), whether Fix started, its stop reason, the head verified after a Stack push, and the ticket's status;
- the ledger: every decision and deviation, with its ticket and step.

The file is a working record for this session and for a resume. It never outranks GitHub: before acting on an entry, read the branch or PR it names.

Follow run-report step 2 throughout the run. Append each deviation when it happens, including during read-only steps. Agents return their deviations to this session. Only this session writes the log, and it appends each agent’s deviations as soon as the agent returns, before acting on its result.

## Steps

1. **Plan.** Run the workflow's Plan step: read-only, REST through `gh api`, existing-stack discovery included. Without an explicit ticket list, use the complete sub-issue list when it has any entries. Only a successfully read empty list makes the named issue itself the candidate. For a direct ticket, use the original issue number for the progress filename and treat the issue as the ticket when planning the PR and its closing line. Then apply the script's checks in order: skip closed and unlabelled tickets, take a skipped blocker's state from its ticket entry, refuse a cycle, build the line (blockers first, then ticket number), and stop when the existing stack cannot be verified or does not match the requested layout. With `plan`, report the plan and stop. Stop when the working directory is a clone of another repository, naming both.
2. **Feature PR.** With a feature branch in the layout, run the workflow's Feature PR step before any build, in a worktree of its own.
3. **Build the frontier.** A ticket is on the frontier when every blocker in this run has an open PR and every blocker outside it is closed or has an open PR in this repository. Compute the frontier from the progress file, never from GitHub's blocked-by counts, which drop only when a blocker closes. Start a build agent for each frontier ticket, up to `agents` at once (4 by default). Choose the base for both Build and PR as the workflow does. If `existingMemberFor(t)` finds the ticket's open PR in the verified ticket-bottom stack, use that member's recorded base. Otherwise use `baseFor(t, blockerPrs).base`. When a build returns `done` with a pushed `headSha`, open or update its draft PR as the workflow's PR step does, record it, and recompute the frontier. A build that is blocked, failed, or pushed nothing gets no PR, and the tickets that need it are not built.
4. **Review, check CI, fix.** For each PR, once it opens:
   1. Run the workflow's Review step in an agent that did not build that ticket. Write the findings to a new run directory under `.scratch/implement-tickets/` at the root of this working tree and put `*` in that run directory’s `.gitignore`. Keep the findings with the progress file for resuming. Before Post, record the reviewed head and the absolute findings file path together in the progress file.
   2. Post it with `company-skills:review-post`, as the workflow's Post step does, passing the findings file's path.
   3. Read CI once on the current head with foreground requests. Record the head and check results and proceed to Fix even if CI is pending. Start no polling process or timer. Request no review.
   4. Before every call, mark Fix as started and clear its previous stop reason and `fixed` head. Run `company-skills:review-fix-loop` on the PR's URL with the round cap, which runs its rounds in this session, as its "Running the rounds in this session" section says. Run one fix loop at a time: the loops share the clone's refs. Each loop keeps its own run-report log. Record its outcome in the ticket run’s log with the published report link or the absolute path to the fallback Markdown file it returned. Include that link or path with the outcome in the parent report. Keep the loop’s individual entries in its own log. When the loop returns, save its stop reason and the head it finished on as `fixed`. Note whether the account the review was posted as is trusted, as the script does.

   Reviews and CI reads for one PR can run while other tickets build. Start the fix loops after every build has returned: this session runs each fix loop itself, and must stay free to start builds as the frontier opens.
5. **Stack.** Wait until every ticket's fix loop has returned or failed and every ticket without a PR has a recorded outcome. Assemble the full line as the workflow does, including existing members and the feature PR when present. If any planned ticket lacks a branch or PR, or the number of distinct entries differs from the planned stack size, skip Stack and record the workflow's deviation: “A planned ticket has no pull request. The Stack phase cannot publish the complete line.” For a complete line of one PR, skip Stack and report the single PR. For a complete line of two or more PRs, run the workflow's Stack step: stacking-pull-requests' REST path, one atomic leased push, bases, then one GitHub stack, read back. Save the old and prepared tips before the atomic push. Verify each published tip against GitHub and record each head this run rebased. A rebase after Fix leaves the new commit without review or known CI.
6. **Report.** Finish run-report steps 2 through 6 from the current log. During reconciliation, check it against the progress ledger and per-ticket results, and account for any missing entries. Record publication in the progress file when the report is published. If publication fails, give the person the fallback Markdown file’s absolute path and record delivery as complete in the progress file once the path is handed over. Give the ticket results, with the merge instructions only when the read-back stack holds every planned PR, as the workflow's Report step says. Then give the person what SKILL.md's step 4 lists. Leave the progress file in place and name its path. In the run report, list each retained handoff directory by ticket, using the paths in the progress file.

## Agents

Give each agent pointers: the ticket's URL, the spec's URL, the branch and base, the checks list, and the progress file's path. Never paste the spec or ticket text. When the tickets need exploring first, one exploration agent may write notes to a run directory under `.scratch/implement-tickets/` as in the Review step, and the build agents read them by path.

- **With subagents that run in the background**, start each build in the background in its own git worktree, so builds run at once. Start each agent with the rules block the script calls `RULES`, its `START` and `RELEASE` worktree rules, and the step's own prompt.
- **With subagents that run one at a time**, run the frontier in line order.
- **Without subagents**, this session runs each step itself, one ticket at a time in line order, each build in its own `git worktree add` worktree, never in the person's checkout. The review is then not independent: the session that wrote the code reviews it. Post it anyway, with the attestation's source saying so, and record a deviation for each PR.

Record each worktree an agent may leave, with its path, as the workflow's `worktreesLeft` does.

## Resuming

A run that stops partway, from an interruption, a context limit, or a session that ended, continues when the person repeats the request or command. Reuse the ledger only when the saved settings match the requested run, including its repository, spec and explicit tickets. With missing or different settings, start a fresh ledger and use Plan to rediscover existing PRs and branches on GitHub. For a matching run, check each entry against GitHub before using it:

- A ticket whose branch or PR exists on GitHub is continued, never rebuilt or opened again. The Plan step finds its open PR, and the Build and PR steps reuse it.
- Before Fix starts, a review, a posted review, or a CI result counts only when its recorded head is the PR's head now. Repeat a missing or stale step on the current head.
- Before resuming Post, check GitHub for this run's posted review of the current head first. If it exists, record its URL, author and head and continue to CI. Otherwise, reuse the findings file only if it belongs to the current head and is readable. If the file is missing or unreadable, repeat Review on the current head, save the new path and head, then run Post with that path. Apply the same recovery if the progress entry lacks a path. A missing file gives no evidence about the number of findings.
- Once Fix has started, keep Review, Post and the CI read complete. Keep their original SHAs so the report shows which commits they cover. Apply the first matching row below. Use a Stack checkpoint only when its pre-rebase head equals this Fix run's `fixed` head. If interrupted between the atomic push and its readback, compare the saved old and prepared tips with GitHub before recording the published heads. Clear that ticket's Stack checkpoint before restarting Fix on an external push.

| State on resume | Action |
| --- | --- |
| Fix has no stop reason | Resume Fix |
| Current head equals `fixed` | Keep the completed Fix |
| Current head equals the verified head published by this run's Stack | Keep the completed Fix and report the rebase |
| Any other head | Run Fix on the current head |

- The Feature PR and Stack steps already preserve existing tickets, closing lines and stack membership, so they run again as written.

With `base <branch>`, the run reuses that feature branch as the workflow does.
