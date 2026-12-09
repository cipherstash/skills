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

Take the settings from the request or typed command, as SKILL.md's step 2 parses them: `spec`, `plan`, `tickets`, `base`, `rounds`, `agents`, `feature-branch off`. There is no `fixLoop`: each Fix phase runs `review-fix-loop`'s in-session rounds. Check them as the script's argument checks do before anything else, and stop with the same message on a bad value.

## The progress file

The progress file lives in the run's folder under `.scratch/implement-tickets/` in this session's working tree. `<root>` is the absolute path `git rev-parse --show-toplevel` prints in this session's working directory. It is the same from any directory in that working tree. Store a spec run at `<root>/.scratch/implement-tickets/spec-<number>/progress.json`. For a tickets-only run, sort the unique ticket numbers numerically and join them with hyphens. For example, `tickets 13,12` uses `tickets-12-13/progress.json` and `tickets 12,14` uses `tickets-12-14/progress.json` in the same folder. Pass the absolute path to every agent.

Before every write in `.scratch/implement-tickets/`, run this command from `<root>`, with `<run>` filled in. This is the command in CONTRIBUTING.md's "Where a skill writes its files":

```sh
test ! -L .scratch && test ! -L .scratch/implement-tickets && test ! -L .scratch/implement-tickets/.gitignore && test -z "$(git ls-files -- .scratch/implement-tickets)" && mkdir -p .scratch/implement-tickets/<run> && printf '*\n' > .scratch/implement-tickets/.gitignore
```

The `.gitignore` it writes keeps the files out of every commit. The command fails, and writes nothing, when a path in it is a symbolic link or git tracks a file in `.scratch/implement-tickets/`. If the command fails, write nothing in `.scratch/`, stop, and report that the folder is not safe to write in. Write nothing else in `<root>/.scratch/`, where a person may keep their own files.

Write the progress file after every step that changes GitHub or a branch. It holds:

- the repository, spec number, sorted explicit ticket list and effective command settings, including the base and layout options;

- the plan: repository, default branch, the line, the layout (feature PR, `feature-branch off`, or an existing ticket-bottom stack), and the feature PR's number and branch;
- for each ticket: its branch, PR number, the head each step saw (`built`, `reviewed`, `posted`, `ciWaited`, `fixed`), whether Fix started, its stop reason, the head verified after a Stack push, and the ticket's status;
- the ledger: every decision and deviation, with its ticket and step.

The file is a working record for this session and for a resume. It never outranks GitHub: before acting on an entry, read the branch or PR it names.

## Steps

1. **Plan.** Run the workflow's Plan step: read-only, REST through `gh api`, existing-stack discovery included. Then apply the script's checks in order: skip closed and unlabelled tickets, take a skipped blocker's state from its ticket entry, refuse a cycle, build the line (blockers first, then ticket number), and stop when the existing stack cannot be verified or does not match the requested layout. With `plan`, report the plan and stop. Stop when the working directory is a clone of another repository, naming both.
2. **Feature PR.** With a feature branch in the layout, run the workflow's Feature PR step before any build, in a worktree of its own.
3. **Build the frontier.** A ticket is on the frontier when every blocker in this run has an open PR and every blocker outside it is closed or has an open PR in this repository. Compute the frontier from the progress file, never from GitHub's blocked-by counts, which drop only when a blocker closes. Start a build agent for each frontier ticket, up to `agents` at once (4 by default). Choose the base for both Build and PR as the workflow does. If `existingMemberFor(t)` finds the ticket's open PR in the verified ticket-bottom stack, use that member's recorded base. Otherwise use `baseFor(t, blockerPrs).base`. When a build returns `done` with a pushed `headSha`, open or update its draft PR as the workflow's PR step does, record it, and recompute the frontier. A build that is blocked, failed, or pushed nothing gets no PR, and the tickets that need it are not built.
4. **Review, wait, fix.** For each PR, once it opens:
   1. Run the workflow's Review step in an agent that did not build that ticket. Run it in this session's working tree, never a worktree of its own, so its findings file at `<root>/.scratch/implement-tickets/<run>/review-<ticket>-<head>.json` stays for Post and for a resume. Before Post, record the reviewed head and the absolute findings file path together in the progress file.
   2. Post it with `company-skills:review-post`, as the workflow's Post step does, passing the findings file's path.
   3. Wait for CI on the head, up to 3 waits of 15 minutes. Request no review.
   4. Before every call, mark Fix as started and clear its previous stop reason and `fixed` head. Run `company-skills:review-fix-loop` on the PR's URL with the round cap, which runs its rounds in this session, as its "Running the rounds in this session" section says. Run one fix loop at a time: the loops share the clone's refs. When the loop returns, save its stop reason and the head it finished on as `fixed`. Note whether the account the review was posted as is trusted, as the script does.

   Reviews and CI waits for one PR can run while other tickets build. Start the fix loops after every build has returned: this session runs each fix loop itself, and must stay free to start builds as the frontier opens.
5. **Stack.** Wait until every ticket's fix loop has returned or failed and every ticket without a PR has a recorded outcome. Assemble the full line as the workflow does, including existing members and the feature PR when present. If any planned ticket lacks a branch or PR, or the number of distinct entries differs from the planned stack size, skip Stack and record the workflow's deviation: “A planned ticket has no pull request. The Stack phase cannot publish the complete line.” For a complete line of one PR, skip Stack and report the single PR. For a complete line of two or more PRs, run the workflow's Stack step: stacking-pull-requests' REST path, one atomic leased push, bases, then one GitHub stack, read back. Save the old and prepared tips before the atomic push. Verify each published tip against GitHub and record each head this run rebased. A rebase after Fix leaves the new commit without review or known CI.
6. **Report.** Write the run report with `company-skills:run-report` from the ledger and the per-ticket results, with the merge instructions only when the read-back stack holds every planned PR, as the workflow's Report step says. Then give the person what SKILL.md's step 4 lists. Leave the progress file and the findings files in place, and name the run's folder. The progress file is what a command typed again resumes from. The person can delete `.scratch/implement-tickets/` once nothing in it is needed.

## Agents

Give each agent pointers: the ticket's URL, the spec's URL, the branch and base, the checks list, and the progress file's path. Never paste the spec or ticket text. When the tickets need exploring first, one exploration agent, run in this session's working tree, may write notes to `<root>/.scratch/implement-tickets/<run>/notes/`. The build agents read them by absolute path. The run keeps the notes when it ends. A later run of the same work that explores again empties `notes/` first, so its build agents never read an earlier run's notes.

- **With subagents that run in the background**, start each build in the background in its own git worktree, so builds run at once. Start each agent with the rules block the script calls `RULES`, its `START` and `RELEASE` worktree rules, and the step's own prompt.
- **With subagents that run one at a time**, run the frontier in line order.
- **Without subagents**, this session runs each step itself, one ticket at a time in line order, each build in its own `git worktree add` worktree, never in the person's checkout. The review is then not independent: the session that wrote the code reviews it. Post it anyway, with the attestation's source saying so, and record a deviation for each PR.

Record each worktree an agent may leave, with its path, as the workflow's `worktreesLeft` does.

## Resuming

A run that stops partway, from an interruption, a context limit, or a session that ended, continues when the person repeats the request or command in the same working tree. The session finds the progress file at the same path, because `<root>` is that working tree's root. In another working tree or clone there is no progress file, so the run starts a fresh ledger, as below. Reuse the ledger only when the saved settings match the requested run, including its repository, spec and explicit tickets. With missing or different settings, start a fresh ledger and use Plan to rediscover existing PRs and branches on GitHub. For a matching run, check each entry against GitHub before using it:

- A ticket whose branch or PR exists on GitHub is continued, never rebuilt or opened again. The Plan step finds its open PR, and the Build and PR steps reuse it.
- Before Fix starts, a review, a posted review, or a CI result counts only when its recorded head is the PR's head now. Repeat a missing or stale step on the current head.
- Before resuming Post, check GitHub for this run's posted review of the current head first. If it exists, record its URL, author and head and continue to CI. Otherwise, reuse the findings file only if it belongs to the current head and is readable. If the file is missing or unreadable, repeat Review on the current head, save the new path and head, then run Post with that path. Apply the same recovery if the progress entry lacks a path. A missing file gives no evidence about the number of findings.
- Once Fix has started, keep Review, Post and the CI wait complete. Keep their original SHAs so the report shows which commits they cover. Apply the first matching row below. Use a Stack checkpoint only when its pre-rebase head equals this Fix run's `fixed` head. If interrupted between the atomic push and its readback, compare the saved old and prepared tips with GitHub before recording the published heads. Clear that ticket's Stack checkpoint before restarting Fix on an external push.

| State on resume | Action |
| --- | --- |
| Fix has no stop reason | Resume Fix |
| Current head equals `fixed` | Keep the completed Fix |
| Current head equals the verified head published by this run's Stack | Keep the completed Fix and report the rebase |
| Any other head | Run Fix on the current head |

- The Feature PR and Stack steps already preserve existing tickets, closing lines and stack membership, so they run again as written.

With `base <branch>`, the run reuses that feature branch as the workflow does.
