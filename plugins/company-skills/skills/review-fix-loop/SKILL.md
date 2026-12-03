---
name: review-fix-loop
description: Runs the review-fix-loop workflow, which works one pull request's review feedback through in rounds. Each round audits the feedback on the head, fixes the confirmed critical and major findings and failing CI, pushes new signed commits to the pull request's branch, and waits for CI, until nothing that keeps it going is open, a round pushes nothing, a fixed finding comes back, or the round cap. Ends with a run report. Claude Code only. Started by the person, never by the model.
argument-hint: "<PR number or URL> [rounds <n>]"
disable-model-invocation: true
---

# review-fix-loop

Start the `review-fix-loop` workflow in this skill's `workflows/review-fix-loop.js`. The person typing this command is their opt-in to a multi-agent run on one pull request. The Workflow tool does the work. This session does not.

This runs in Claude Code only. Codex cannot run workflows. In Codex, say that and stop.

1. Find the script. It ships with this skill, at `${CLAUDE_SKILL_DIR}/workflows/review-fix-loop.js`. Claude Code fills in `${CLAUDE_SKILL_DIR}` with this skill's installed directory, which is also the "Base directory for this skill" shown when it loads. Never look for it in the working directory or its git checkout. If the file is not there, stop and say which path you checked.
2. Build `args` from the command's arguments. They carry short values only:
   - a bare number or a pull request URL is `pr`;
   - `rounds <n>` sets `rounds`, the round cap. Leave it out for the default of 3.

   With no pull request number or URL, stop, say the run needs one, and start nothing. Pass `args` as a JSON object, not a string, with each count as a JSON number: `rounds 5` is `"rounds": 5`, not `"rounds": "5"`, which the script refuses.
3. Call the Workflow tool with `scriptPath` set to the script's absolute path and `args`. Say in one line that it has started, on which pull request, and with what round cap.
4. When it finishes, give the person its run report: why it stopped, what each round fixed, and what is still open, including the minor and pre-existing findings it reported and never fixed.

The run never requests a review, never force-pushes or rebases, never approves or merges, and leaves the pull request's draft state as it was. The workflow's own rules apply to every agent it starts.

Each round's fix step makes signed commits and runs `git push` to the pull request's head branch, and the other steps run `gh` to read the pull request and its checks. The person's permission settings decide whether those commands may run, so an unattended run needs them allowed. Otherwise the run can stop at a permission prompt. A refused push ends the round, and the run report says why.
