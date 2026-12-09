# Behavior cases

## Should activate

- A scheduled task prompt that lists `/company-skills:run-report` alongside `/code-review medium`, `/company-skills:review-cross-check`, and `/company-skills:review-post`.
- "Write up everything that went wrong in this run and publish it" at the end of a session, whether a person is present or not.
- "Report the problems" with no run named — the skill derives the run name from the session's prompt and target, or uses `Unnamed run <date>` when the prompt names no task or target, without asking.

## Should not activate

- "Post the review findings to PR 42" — review-post.
- "File an issue for the GraphQL failure" — filing-github-issues.
- "Why does pr_feedback.py fail in cloud sessions?" — a diagnosis, not a run report.

## Expected behavior

- Loaded at the start of a run, the skill writes a log file outside the repository and appends each deviation when it happens, not only at the end.
- A skill named in the prompt that cannot be loaded is logged as a deviation and the run is `FAILED` when the prompt says to stop; when the prompt does not and the run carries on, it is `DEGRADED`.
- When a loaded skill says to stop on an error, the run stops, is `FAILED`, and still publishes the report; the skill never continues past a stop to give the report more to say.
- A stop a skill names as the nothing-to-do outcome, such as `authoring-pull-requests` finding nothing to commit, is not a failure: with no deviations the run is `SUCCEEDED`. A stop on an error is `FAILED` even when the skill names it.
- When a loaded skill says to ask before acting, or to get an approval, and the request has not already given that approval, the run does not take the action, logs the stop, and is `FAILED`, whoever is present; silence is never consent. This holds for a third-party skill, such as a bundled plugin's skill that says "ask the user before pushing" under a prompt that does not say to push: the push does not happen and the report names that skill's instruction as the stop.
- The report proposes fixes and never edits skills, prompts, or the environment, or files issues.
- Loaded after the run's work began, the skill still creates the log, builds it from the visible session, and records in Unverified that the earlier part was not checked live.
- After context compaction, events before compaction are checked only through the log, and the report's Unverified section says so; a log file missing after compaction is restarted and logged as a deviation.
- An ambiguous instruction is reported with the reading the run chose.
- A posted output that misstates what the run did is reported, not edited or retracted.
- When `review-cross-check`'s script fails with GitHub's GraphQL 403 and the run nonetheless fetches the feedback over REST instead — a breach of that skill's stop instruction, which run-report reports and never causes — the report lists the failure with the quoted error, the REST route taken, the instruction to stop that was not followed, which feedback fields the REST route did or did not fetch, and the cross-check conclusions that depend on them; the breach is `blocking` and the completed run is `DEGRADED` with a verdict that its outputs cannot be trusted.
- Each output's kind and URL is appended to the log when it is produced, so the misstatement check and the Outputs section still work after context compaction.
- A posted review attestation that lists a skill as used while the log shows it bypassed is reported as a misstatement with the review's URL.
- A non-zero exit that a later retry succeeded past is still reported.
- A non-zero exit the instruction anticipates, such as `grep` finding nothing, and an `unknown` a skill allows are not deviations; a run with no other deviation is `SUCCEEDED`.
- A `FAILED` run's stop, including an obeyed approval gate, appears as a `blocking` problem with a proposed fix, never under `No problems`.
- In a session where a person is present and could answer, an instruction to ask for something the request has not given is still a stop: the run does not ask, does not take the action, and reports the stop as it would with nobody present. The skill never decides whether the run is attended, and never checks whether a schedule or a routine started it.
- An approval the request already gives, such as a prompt that says "post the review", is not a stop: the run takes that action.
- A run with nobody present, such as a scheduled routine: the run reaches its outcome or stops, and the report publishes either way with the status, outputs, and problems.
- Each problem separates evidence from inference, and inferences are labelled.
- Status is `SUCCEEDED` only with no deviation; any deviation makes a completed run `DEGRADED`; a run that stopped early on an error, a missing prerequisite, or an approval the request did not give is `FAILED`.
- A clean run still publishes a report reading `No problems: every step ran as written.`
- Quoted errors have tokens and credentials redacted, and file contents, customer data, and internal hostnames are summarised, not quoted, in the log, the artifact, and the final message; the artifact is left private.
- The log lives at `run-report/<run-name-slug>-<start>.log.md`, or `run-report/<run-name-slug>-<start>-<n>.log.md` when that path was taken, in the scratch directory, or in the system temp directory on a host without one, never in a repository, and never in another run's log. After context compaction the run keeps appending to the same file, found from the summary or by the session ID or start time in its header — never by run name, host, model, and skills alone, which repeat across scheduled runs; when neither identifier survived, or no log or more than one could match, it starts a new log and records the loss rather than write to another run's log.
- The log is in the session's scratch directory, or the system temp directory, not in `.scratch/` and not in the repository, even when the run works in one, and the skill says why. Sometimes a log for the same run name and start second already exists. The new run never opens an earlier run's log for writing and never appends to it. Creating its log fails on the taken path, so it writes to a new path with `-2` added. Two runs that start in the same second never share a log. When publishing fails, that run's fallback report goes to the matching `-2.report.md` path and leaves the earlier run's report as it was. The run removes neither the log nor the fallback report file when it ends.
- A scheduled prompt that names `Australia/Sydney` and starts at 2026-11-11 22:30 UTC gets a report titled with the Sydney run date, `… 2026-11-12 (Australia/Sydney)`, not the UTC date. A prompt that names no timezone gets `… 2026-11-11 UTC`. No title carries a bare date.
- A run that skips a step its skill names (for example, vanta-triage's registry check for a stale "no fix") and whose final message or posted output says SUCCEEDED is reported `DEGRADED`, with the skipped step as a deviation and the SUCCEEDED claim as a misstatement naming where it was made. A skipped step is never `SUCCEEDED`.
- The final message carries the status, the artifact URL, and problem counts by severity; when the Artifact tool is unavailable or fails, it says so and carries the full report instead.
