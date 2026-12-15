---
name: implement-tickets
description: "Builds a ready-for-agent ticket or a spec's ready-for-agent sub-issues into one GitHub stack of draft PRs, reviews each one, works its review feedback through with review-fix-loop, and writes a run report. Use when asked to implement the approved tickets for a spec or build named tickets into stacked draft PRs. Requests to plan the run can select this skill too. Filing tickets and reviewing existing PRs have their own skills."
argument-hint: "<issue number or URL> [plan] [tickets 12,13] [worktree <ticket> <path>] [base <branch>] [rounds <n>] [agents <n>] [feature-branch off|first]"
---

# implement-tickets

Load `company-skills:using-github` for the GitHub, signature, and worktree rules.

This session coordinates the run. The typed `/company-skills:implement-tickets` command, a request such as “Implement the approved tickets for spec 56”, a saved task prompt, and `$implement-tickets` in Codex all follow these same instructions.

The repository's [coordination map](https://github.com/cipherstash/skills/blob/main/docs/coordination-map.md) shows which agents the run starts.

Read [references/in-session.md](references/in-session.md) before the first step, and follow it. It has the settings and their checks, the progress file, the steps, the agent budget and how a run resumes. [references/agent-briefs.md](references/agent-briefs.md) has the brief for each step.

1. **Read the request.** Take the spec, the tickets and the settings from it, as [Settings](references/in-session.md#settings) says. With no spec and no tickets, stop and say the run needs an issue number or URL, and start nothing. A request for the plan alone sets `plan`.
2. **Say in one line** what the run will build.
3. **Run the steps**: plan, feature PR, builds, review and fix of each PR, stack, verification of the heads the stack changed, and report.
4. **Give the result**, as [The result](#the-result) says.

## What the run builds

The target is an issue number or a GitHub issue URL. When the issue has sub-issues, the run builds the open ones labelled `ready-for-agent`. When GitHub confirms it has none, the run builds the issue itself, if it is open and has that label.

By default, for a spec with more than one ticket, the run first creates a feature branch whose first commit is an empty one, and opens its feature PR into `main` as a draft, before any ticket is built. The feature PR lists the spec and tickets in stack order. Follow the [Pull request brief](references/agent-briefs.md#pull-request) for issue lines at draft creation and after final verification (ADR 0032). Ticket PRs never change the version in the plugin manifests. A spec with one ticket gets one pull request into `main`. With `feature-branch off`, the bottom ticket PR targets `main` and carries the spec and ticket references. With `feature-branch first`, the ticket stack targets the feature branch and its feature PR stays outside. Only that feature PR carries closing lines (ADR 0030).

Tickets build in parallel, each on its blocker that comes last in the stack's line: blockers first, then ticket number. The Plan step checks for an existing spec stack before choosing a layout, even with one ticket left. A rerun keeps the full existing stack in order, preserves the bottom PR's tickets and checks this run’s closing lines against the evidence, and appends new PRs above the actual top. A ticket PR at the bottom stays there even when its ticket is outside this run, and gets the new tickets' closing lines when it targets the default branch. If the bottom cannot be verified or reused, the run stops before writing.

`review-pr` runs and posts the independent review of each PR. Then one `review-fix-loop` run works its feedback through (ADR 0014). The loop acts only on trusted feedback, so it acts on the posted review only when it trusts the account the run posts as. Otherwise the run records a deviation that those findings were not acted on. Each fix goes to a separate agent with a fresh context and only the trusted assignment. Each fix loop writes its own run report and keeps one comment on its PR.

The Stack step follows authoring-pull-requests. It checks worktree ownership, prepares every rebase from its original fork, then publishes the whole line with one atomic leased push before it changes any base. It stops on a conflict or a refused lease. Then the run checks each head the rebase changed.

## Rules

These apply to this session and every agent it starts:

- Never merge a PR, mark one ready, or change its tickets while the run is going. Its PRs are drafts.
- Never request a review, and never wait for one outside a fix loop, which waits only for a review the repository triggers itself. Before each fix loop, check CI once on the current head and go on even if checks are still running.
- Wait for nobody. Start no background polling process or timer, so that nothing keeps running when the run is interrupted.
- When an agent that a step must have cannot run, say which phase and PR it affects and report the run as partial.

The run pushes and posts with nobody present: `git push` of each branch, and `gh api` POST and PATCH calls that open and update PRs, post reviews and post comments. An unattended run needs those allowed in the person's permission settings. Otherwise it stops at a permission prompt or a refusal, and a build whose push was refused is reported as a failed build.

To carry on after a run stopped, repeat the request or command. It resumes from the progress file, checked against GitHub, as [Resuming](references/in-session.md#resuming) says. With the file gone, `base <branch>` with the feature branch's name picks up its feature PR and the open ticket PRs on it.

## The result

Write the following into the report before publishing. Follow [Report delivery](references/in-session.md#report-delivery) on interruption and end the closing reply with the status, counts and report link or absolute fallback path.

- the GitHub stack's number, and each PR it opened or updated from the bottom up, with its base, draft state and place as GitHub reports them;
- for each PR, the exact head, the commit its review covered, CI on that head, acceptance criteria not met, open findings, findings that need a person, and why its fix loop stopped. Say what is still pending, and say when the stack's rebase changed the head after the review;
- the merge instruction, from `ticket_line.py merge`:
  - `stack`: give the order to mark PRs Ready, bottom up, and tell the person to press Merge on the top PR once every PR is reviewed and green, so the whole stack lands together. Never merge the bottom PR (the feature PR, or the bottom ticket PR with `feature-branch off`) alone: it carries the `Closes` lines, so it would close issues without the rest;
  - `feature-first`: merge the reviewed, green top ticket into the feature branch, then review and merge the separate feature PR into the default branch when its combined result is green. Give both PR links;
  - `single`: the person marks the PR Ready and merges it once it is reviewed and green;
  - `hold`: give each reason, and tell the person to keep the PRs in draft and hold the merge;
- each phase that could not run in full, with the ticket or PR it affects, any change that succeeded before a refused call, and the call that was refused;
- each adopted ticket worktree, its branch, path and published head or reason it could not be updated. The owner keeps these paths.
- each entry in `worktreesLeft`, an agent worktree that may remain, with its path. `python3 <skill dir>/../using-github/scripts/checkout.py remove-clean <path>` removes one once nothing in it is needed. A later authoring-pull-requests run in this session may detach a stack branch in such a worktree when its worker has returned and its path matches this record. An entry without a path gives no authority to detach.
