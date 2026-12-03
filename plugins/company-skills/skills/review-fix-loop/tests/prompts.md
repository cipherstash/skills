# Behavior cases

`review-fix-loop` is started only by a person typing the command. Claude Code never loads it on its own (`disable-model-invocation: true`), and Codex never selects it implicitly (`agents/openai.yaml`). "Should activate" lists commands a person types.

## Should activate

- `/company-skills:review-fix-loop 118`: starts the workflow with `{pr: 118}` and the default cap of 3 rounds.
- `/company-skills:review-fix-loop https://github.com/cipherstash/skills/pull/118 rounds 5`: starts it with `{pr: "https://github.com/cipherstash/skills/pull/118", rounds: 5}`.
- `/company-skills:review-fix-loop` with no arguments: stops, says the run needs a pull request number or URL, and starts nothing.

## Should not activate

- "Fix the review comments on PR 118" with no command typed: the model never starts a multi-agent run on its own. `review-fix` covers a one-off fix.
- "Review PR 118": a review, which the fix loop never runs or requests.
- "What feedback is still open on PR 118?": an audit, which `review-audit` does on its own.

## Expected behavior

- In a session whose working directory is any repository, not only this one, the command resolves the script from the installed skill's directory and calls the Workflow tool with that absolute `scriptPath` and `args` as a JSON object.
- If the script is missing from the skill's directory, the skill stops and names the path it checked. It never searches the working directory for a copy.
- In Codex, the skill says that workflows need Claude Code and stops.
- A pull request with no open feedback and passing CI ends after one audit, with no fix and no push.
- Each round fixes only the confirmed critical and major findings about the pull request's own change, and failing CI. Minor and pre-existing findings appear in the report and never reach `review-fix`.
- Each round's findings pass to `review-fix` in a handoff file under the repository's git directory, which is never committed, and `review-fix` gets only that file's path.
- Fixes are pushed as new signed commits to the pull request's own branch, never force-pushed or rebased.
- The run stops when nothing that keeps it going is open, when a round pushes nothing, when a finding a round fixed comes back open (the report names it), or at the round cap. At the cap the report lists what is open and says to rethink the approach.
- A pull request from a fork the run cannot push to stops before any round, and the report says why.
- `/company-skills:review-fix-loop <URL>` run in a clone of a different repository stops before any round, and the report names both repositories.
- When nothing else is open but CI is still running on the head, the run stops with CI still running, and the report says CI's result there is not known rather than calling the head clean.
- A failing check that a round fixed and that fails again stops the run as a finding that came back, whether the audit or the script listed it. A different check failing in a later round is a new finding.
- A run with nobody present reaches its run report without any agent waiting for a person.
- The run never requests a review, approves, or merges, and leaves the pull request's draft state as it was.
