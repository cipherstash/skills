# Behavior cases

`implement-tickets` is started only by a person typing the command. Claude Code never loads it on its own (`disable-model-invocation: true`), and Codex never selects it implicitly (`agents/openai.yaml`). "Should activate" lists commands a person types.

## Should activate

- `/company-skills:implement-tickets 56`: starts the workflow with `{spec: 56}`.
- `/company-skills:implement-tickets 56 plan`: starts it with `{spec: 56, planOnly: true}` and returns the plan without building.
- `/company-skills:implement-tickets tickets 57,58 base feat/x rounds 3`: starts it with `{tickets: [57, 58], base: "feat/x", maxFixRounds: 3}`.
- `/company-skills:implement-tickets 56 routine off`: starts it with `{spec: 56, routine: false}`.
- `/company-skills:implement-tickets` with no arguments: stops, says the run needs the spec issue number, and starts nothing.

## Should not activate

- "Implement the tickets for spec 56" with no command typed: the model never starts a multi-agent run on its own.
- "Review PR 118": a review, not a build.
- "Break spec 56 into tickets": filing tickets comes before this workflow.

## Expected behavior

- In a session whose working directory is any repository, not only this one, the command resolves the script from the installed skill's directory and calls the Workflow tool with that absolute `scriptPath` and `args` as a JSON object.
- If the script is missing from the skill's directory, the skill stops and names the path it checked. It never searches the working directory for a copy.
- In Codex, the skill says that workflows need Claude Code and stops.
- When the run ends, the reply gives the run report and lists each PR with its place in the chain, CI state, and open findings.
- In a repository without `.github/workflows/claude-review.yml`, the run requests no review from `cipherstash-agent` and does not wait for one. A haiku step waits for CI only, and each fix round audits the independent review, the PR's threads and CI.
- Without the `mattpocock-skills` plugin, the build and review agents follow its `tdd` and `code-review` steps themselves and record a deviation.
- The independent reviewer and each audit agent write their findings for review-fix to separate temporary files outside the repository. The fix agent receives the producer's absolute path and passes it as the only argument to `review-fix`. The audit reads the independent review from its original file in every round. When `review-fix` ends with the fixes in the working tree, the agent commits and pushes them with `authoring-pull-requests`, to the PR's head branch only.
- A run with nobody present reaches its run report without any agent waiting for a person: `review-fix` checks out the PR's branch on its own, and no prompt pre-approves its steps.
- The session never merges a PR, marks one ready, or changes its tickets while the run is going.
