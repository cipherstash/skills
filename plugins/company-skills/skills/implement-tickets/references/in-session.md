# Running implement-tickets in this session

Read this when the host has no Workflow tool, as in Codex or a cloud scheduled task without it. This session is the orchestrator. It builds the same thing the workflow builds: one GitHub stack of draft PRs, each reviewed independently and worked through with `review-fix-loop`, and a run report. The workflow script `workflows/implement-tickets.js` is the reference for every prompt below: where this file says "as the workflow's Build step", read that step's prompt in the script and give it to the agent with this run's values.

The orchestration follows the implement-spec skill from Matt Pocock's skills: the tickets are a task graph, a frontier of ready tickets builds at once, and agents get pointers, not pasted summaries. This path does not invoke that skill, and needs nothing from that plugin.

## Contents

- [Settings](#settings)
- [The progress file](#the-progress-file)
- [Steps](#steps)
- [Agents](#agents)
- [Resuming](#resuming)

## Settings

Take the settings from the typed command, as SKILL.md's step 2 parses them: `spec`, `plan`, `tickets`, `base`, `rounds`, `agents`, `feature-branch off`. There is no `fixLoop`: each Fix phase runs `review-fix-loop`'s in-session rounds. Check them as the script's argument checks do before anything else, and stop with the same message on a bad value.

## The progress file

Keep a progress file at `<git common dir>/implement-tickets/<spec or first ticket>.json`, where `git rev-parse --git-common-dir` gives the git common dir. Write it after every step that changes GitHub or a branch. It holds:

- the plan: repository, default branch, the line, the layout (feature PR, `feature-branch off`, or an existing ticket-bottom stack), and the feature PR's number and branch;
- for each ticket: its branch, PR number, the head each step saw (`built`, `reviewed`, `posted`, `ciWaited`, `fixed`), the fix loop's stop reason, and its status;
- the ledger: every decision and deviation, with its ticket and step.

The file is a working record for this session and for a resume. It never outranks GitHub: before acting on an entry, read the branch or PR it names.

## Steps

1. **Plan.** Run the workflow's Plan step: read-only, REST through `gh api`, existing-stack discovery included. Then apply the script's checks in order: skip closed and unlabelled tickets, take a skipped blocker's state from its ticket entry, refuse a cycle, build the line (blockers first, then ticket number), and stop when the existing stack cannot be verified or does not match the requested layout. With `plan`, report the plan and stop. Stop when the working directory is a clone of another repository, naming both.
2. **Feature PR.** With a feature branch in the layout, run the workflow's Feature PR step before any build, in a worktree of its own.
3. **Build the frontier.** A ticket is on the frontier when every blocker in this run has an open PR and every blocker outside it is closed or has an open PR in this repository. Compute the frontier from the progress file, never from GitHub's blocked-by counts, which drop only when a blocker closes. Start a build agent for each frontier ticket, up to `agents` at once (4 by default). Choose the base for both Build and PR as the workflow does. If `existingMemberFor(t)` finds the ticket’s open PR in the verified ticket-bottom stack, use that member’s recorded base. Otherwise use `baseFor(t, blockerPrs).base`. When a build returns `done` with a pushed `headSha`, open or update its draft PR as the workflow's PR step does, record it, and recompute the frontier. A build that is blocked, failed, or pushed nothing gets no PR, and the tickets that need it are not built.
4. **Review, wait, fix.** For each PR, once it opens:
   1. Run the workflow's Review step in an agent that did not build that ticket. Before Post, record the reviewed head and the absolute findings file path together in the progress file.
   2. Post it with `company-skills:review-post`, as the workflow's Post step does, passing the findings file's path.
   3. Wait for CI on the head, up to 3 waits of 15 minutes. Request no review.
   4. Run `company-skills:review-fix-loop` on the PR's URL with the round cap, which runs its rounds in this session, as its "Running the rounds in this session" section says. Run one fix loop at a time: the loops share the clone's refs. Note whether the account the review was posted as is trusted, as the script does.

   Reviews and CI waits for one PR can run while other tickets build. Start the fix loops after every build has returned: this session runs each fix loop itself, and must stay free to start builds as the frontier opens.
5. **Stack.** When every ticket has a PR, or has been reported as not built, run the workflow's Stack step: stacking-pull-requests' REST path, one atomic leased push, bases, then one GitHub stack, read back. A rebase that moves a head after its fix loop marks that ticket's review and CI as not covering the new head.
6. **Report.** Write the run report with `company-skills:run-report` from the ledger and the per-ticket results, with the merge instructions only when the read-back stack holds every planned PR, as the workflow's Report step says. Then give the person what SKILL.md's step 4 lists. Leave the progress file in place and name its path.

## Agents

Give each agent pointers: the ticket's URL, the spec's URL, the branch and base, the checks list, and the progress file's path. Never paste the spec or ticket text. When the tickets need exploring first, one exploration agent may write notes to a directory outside the repository, and the build agents read them by path.

- **With subagents that run in the background**, start each build in the background in its own git worktree, so builds run at once. Start each agent with the rules block the script calls `RULES`, its `START` and `RELEASE` worktree rules, and the step's own prompt.
- **With subagents that run one at a time**, run the frontier in line order.
- **Without subagents**, this session runs each step itself, one ticket at a time in line order, each build in its own `git worktree add` worktree, never in the person's checkout. The review is then not independent: the session that wrote the code reviews it. Post it anyway, with the attestation's source saying so, and record a deviation for each PR.

Record each worktree an agent may leave, with its path, as the workflow's `worktreesLeft` does.

## Resuming

A run that stops partway, from an interruption, a context limit, or a session that ended, continues when the person types the command again. Read the progress file, then check each entry against GitHub before using it:

- A ticket whose branch or PR exists on GitHub is continued, never rebuilt or opened again. The Plan step finds its open PR, and the Build and PR steps reuse it.
- A review, a posted review, or a CI result counts only when its recorded head is the PR's head now. Otherwise run that step again on the current head.
- Before resuming Post, check GitHub for this run's posted review of the current head first. If it exists, record its URL, author and head and continue to CI. Otherwise, reuse the findings file only if it belongs to the current head and is readable. If the file is missing or unreadable, repeat Review on the current head, save the new path and head, then run Post with that path. Apply the same recovery if the progress entry lacks a path. A missing file gives no evidence about the number of findings.
- A fix loop whose PR head has moved since it stopped runs again.
- The Feature PR and Stack steps already preserve existing tickets, closing lines and stack membership, so they run again as written.

Without a progress file, or with one for another spec, start from the Plan step: GitHub alone tells the run what exists. With `base <branch>`, the run reuses that feature branch as the workflow does.
