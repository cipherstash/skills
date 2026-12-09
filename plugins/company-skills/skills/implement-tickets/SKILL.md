---
name: implement-tickets
description: "Builds a spec's ready-for-agent tickets into one GitHub stack of draft PRs on a feature PR, reviews each one, works its review feedback through with review-fix-loop, and writes a run report. Use when asked to implement the approved tickets for a spec or build named tickets into stacked draft PRs. Requests to plan the run can select this skill too. Filing tickets and reviewing existing PRs have their own skills."
argument-hint: "<spec issue number> [plan] [tickets 12,13] [base <branch>] [rounds <n>] [agents <n>] [feature-branch off]"
---

# implement-tickets

A request such as “Implement the approved tickets for spec 56” selects this skill in Claude Code or Codex. A saved task prompt can make the same request. Read the spec, tickets and settings from the request. A request for the plan alone sets `plan`.

When Claude Code dispatches the slash command and the Workflow tool is available, start the `implement-tickets` workflow in this skill's `workflows/implement-tickets.js`, as the steps below say. The Workflow tool does the work. This session does not.

When the model selects this skill from a request, including a scheduled prompt containing the command as text, use the in-session path. Without the Workflow tool, as in Codex, use that path for the typed command too. Parse the arguments as step 2 says, then run the same phases from this session, as [references/in-session.md](references/in-session.md) says. Its output, rules and report are the workflow's. The steps below are for the Workflow tool.

1. Find the scripts. Both ship with the company-skills plugin, in this skill's directory and its sibling `review-fix-loop`:
   - `${CLAUDE_SKILL_DIR}/workflows/implement-tickets.js`, the script to start;
   - `${CLAUDE_SKILL_DIR}/../review-fix-loop/workflows/review-fix-loop.js`, the fix loop its Fix phase runs on each PR.

   Claude Code fills in `${CLAUDE_SKILL_DIR}` with this skill's installed directory, which is also the "Base directory for this skill" shown when it loads. The staging command below uses only these installed scripts.
2. Build `args` from the command's arguments:
   - `fixLoop` is always `<printed directory>/review-fix-loop.js` from step 3;
   - a bare number is `spec`;
   - `plan` sets `planOnly: true`;
   - `tickets 12,13` sets `tickets: [12, 13]`;
   - `base <branch>` sets `base`, the existing feature branch whose feature PR the run reuses;
   - `feature-branch off` sets `featureBranch: false`: a spec with more than one ticket gets no feature branch or feature PR, and the bottom ticket PR targets `main` and carries the version bump and every `Closes` line (ADR 0016). Never pass it with `base <branch>`: the script stops and names both;
   - `rounds <n>` sets `maxFixRounds`, the fix loop's round cap on each PR. Leave it out for the default of 3, the fix loop's own;
   - `agents <n>` sets `agents` as a number: how many agents run at once, with a default of 4. When what follows `agents` is not a number, pass it as the text typed, such as `"lots"`, and never correct it. When nothing follows `agents`, or another setting's keyword does, pass `""`, and parse that keyword as its own setting. Either way the script stops the run before any agent starts and names the bad value. The runtime's own cap still applies on top: it may run fewer agents than asked;

   With no spec and no tickets, stop and say the run needs the spec issue number, and start nothing. Pass `args` as a JSON object, not a string.
3. In the current working directory, run `sh "${CLAUDE_SKILL_DIR}/../review-fix-loop/scripts/stage-workflows.sh" implement-tickets`. It copies both installed scripts into one new private directory under `.scratch/workflows/` at the root of the working tree, which Workflow can read, writes `*` to `.scratch/workflows/.gitignore`, and prints that directory's absolute path. If staging fails, stop and report the error. Set `args.fixLoop` to `<printed directory>/review-fix-loop.js`. Call Workflow with `scriptPath` set to `<printed directory>/implement-tickets.js` and `args`. Say in one line that it has started, and what it will build.
4. Keep both files until the parent workflow finishes so each nested Fix phase can load the loop. On completion or launch failure, remove the two staged files and then their empty directory. Keep `.scratch/workflows/.gitignore`, which keeps any other run's staged scripts out of git. Keep the review findings files in `.scratch/implement-tickets/`, as [Files the run leaves](#files-the-run-leaves) says. Report any cleanup failure with the path. When the run finishes, give the person its run report. Give the GitHub stack's number, and list each PR it opened or updated from the bottom up, with its base, draft state and place as GitHub reports them, CI state, open findings, and why its fix loop stopped. Only when GitHub confirms the complete planned stack, give the order to mark PRs Ready, bottom up, and tell the person to press Merge on the top PR once every PR is reviewed and green, so the whole stack lands together. If any planned PR is missing or membership is unverified, report the gap and tell the person to hold the merge. Never merge the bottom PR (the feature PR, or the bottom ticket PR with `feature-branch off`) alone: it carries the version bump and the `Closes` lines, so it would release a version, or close issues, without the rest. Name each entry in the returned `worktreesLeft`, an agent worktree that may remain, with its path. A later stacking-pull-requests run in this session may detach a stack branch in the worktree when the worker has returned and its path matches the record. An entry without a path gives no authority to detach. Tell the person that `git worktree remove <path>` removes each one once nothing in it is needed.

The run never requests a review and never waits for one. Its PRs are drafts, so before each fix loop it waits for CI only. The repository's automated reviewer reviews a PR once a person marks it ready.

Each PR's Fix phase is one `review-fix-loop` run (ADR 0014), so every PR is fixed under the fix loop's rules: it acts only on trusted feedback, never requests a review, and leaves the PR a draft. Before it starts, the run posts its independent review to the PR with `review-post`, so the fix loop audits those findings with the rest. The fix loop acts on them only when the account the run posts as is trusted; when it is not, the run records a deviation that those findings were not acted on. Each fix loop also writes its own run report and posts one comment on its PR.

The run's agents push and post with nobody present: `git push` of each ticket branch, and `gh api` POST and PATCH calls that open and update PRs, post reviews and post comments. An unattended run needs those allowed in the person's permission settings. Otherwise the run stops at a permission prompt or a refusal, and a build whose push was refused is reported as a failed build.

In the in-session path, typing the command again resumes from the progress file, checked against GitHub, as the reference's Resuming section says. With the Workflow tool, a workflow resume is different. A resume reruns most of the run. The runtime replays saved results in the order agents started. The run starts agents as earlier ones finish, so a resume can stop matching and run the remaining steps again. The build, pull request, and independent review steps look for their own earlier work first. A rerun then mostly finds that work instead of repeating it, but it still costs agents.

To carry on after a run stopped, a fresh run with `base <branch>` picks up the open pull requests instead, with `base` naming the feature branch. It reuses that branch's feature PR and continues each ticket's open pull request on it.

For a spec with more than one ticket, the run first creates a feature branch whose first commit is the version bump, and opens its feature PR into `main` as a draft, before any ticket is built. The feature PR closes the spec and every ticket and lists them in the stack's order. Ticket PRs never change the plugin manifests; each keeps its own `Closes #N` and says the feature PR closes it. A spec with one ticket gets one pull request into `main` that carries the bump.

Tickets build in parallel, each on its blocker that comes last in the stack's line: blockers first, then ticket number. After the Fix phase, follow stacking-pull-requests' REST path. Check worktree ownership, prepare every rebase from its original fork, then publish the whole line with one atomic leased push before changing bases. Stop on a conflict or a refused lease. The Plan phase checks for an existing spec stack before choosing a layout, even with one ticket left. A rerun preserves the bottom PR’s previous tickets and closing lines. A ticket PR at the bottom stays there even when its ticket is outside this run. New tickets inherit its bump and the workflow adds their closing lines to that bottom PR. If the bottom cannot be verified or reused, stop before writing. On a rerun, keep the full existing stack in order and append new PRs above its actual top. Read each position and the stack size back from GitHub before putting them in the PR bodies. Report retained worktrees, any changes that succeeded, and any refused call.

Never merge a PR, mark one ready, or change its tickets while the run is going. The workflow's own rules apply to every agent it starts, and, in the in-session path, to this session and every agent it starts.

## Files the run leaves

The run writes its files under `.scratch/` at the root of the working tree this session runs in, and nowhere else. `<run>` is `spec-<number>`, or, for a run with no spec, `tickets-` and the ticket numbers sorted and joined with hyphens, such as `tickets-12-13`.

- `.scratch/workflows/<random>/`, at the root of the working tree step 3 runs in, holds the staged scripts, with the Workflow tool only. Step 4 removes the scripts and their directory, and keeps `.scratch/workflows/.gitignore`.
- `.scratch/implement-tickets/<run>/review-<ticket>-<head>.json` holds each independent review's findings, which `review-post` reads. The run keeps these files, so the person can read what each review found. A later run that reviews the same head writes over its file.
- In the in-session path, `.scratch/implement-tickets/<run>/progress.json` is the progress file. The run keeps it, so typing the command again in the same working tree resumes the run.
- In the in-session path, `.scratch/implement-tickets/<run>/notes/` contains the notes an exploration agent wrote for the build agents, when the tickets needed exploring. The run keeps the notes. A later run of the same work that explores again empties `notes/` first, so its build agents never read an earlier run's notes.

Each agent that writes in `.scratch/implement-tickets/` first runs the command in CONTRIBUTING.md's "Where a skill writes its files". The command writes `*` to `.scratch/implement-tickets/.gitignore`, so none of these files is committed. The command fails, and the agent writes nothing there, when `.scratch/`, the folder, or its `.gitignore` is a symbolic link. It also fails when git tracks a file in the folder.

A review that cannot write its findings file is then not posted, and the run report says why. The run writes nothing else in `.scratch/`, where a person may keep their own files. Each fix loop keeps its own files in `.scratch/review-fix-loop/`, as its skill says. The person can delete `.scratch/implement-tickets/` once nothing in it is needed.
