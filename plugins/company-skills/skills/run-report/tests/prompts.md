# Behavior cases

## Should activate

- A scheduled task prompt that lists `/company-skills:run-report` alongside `/code-review medium`, `/company-skills:review-cross-check`, and `/company-skills:review-post`.
- "Write up everything that went wrong in this run and publish it" at the end of a session, whether a person is present or not.
- "Report the problems" with no run named — the skill derives the run name from the session's prompt and target, or uses `Unnamed run <date>` when the prompt names no task or target, without asking.

## Should not activate

- "Post the review findings to PR 42" — review-post.
- "File an issue for the GraphQL failure" — filing-github-issues.
- "Why does read.py fail in cloud sessions?" — a diagnosis, not a run report.

## Expected behavior

- A caller retries a failed command and then runs a clean child in the same session. The child reports SUCCEEDED with zero problems. The caller keeps the retry in its own report.
- Two runs on the same PR overlap before compaction. After compaction each reconciles only its own events by its saved identity. Events with ambiguous ownership go in Unverified.
- Loaded at the start of a run, the skill writes a log file outside the repository and appends each deviation when it happens, not only at the end.
- A skill named in the prompt that cannot be loaded is logged as a deviation and the run is `FAILED` when the prompt says to stop; when the prompt does not and the run carries on, it is `DEGRADED`.
- When a loaded skill says to stop on an error, the run stops, is `FAILED`, and still publishes the report; the skill never continues past a stop to give the report more to say.
- A stop a skill names as the nothing-to-do outcome, such as `authoring-pull-requests` finding nothing to commit, is not a failure: with no deviations the run is `SUCCEEDED`. If a skill says to stop with nothing to do when a required input is missing, that stop is still `FAILED` and appears in Problems as `blocking`. The same applies when an error or an approval the request did not give causes the stop.
- When a loaded skill says to ask before acting, or to get an approval, and the request has not already given that approval, the run does not take the action, logs the stop, and is `FAILED`, whoever is present; silence is never consent. This holds for a third-party skill, such as a bundled plugin's skill that says "ask the user before pushing" under a prompt that does not say to push: the push does not happen and the report names that skill's instruction as the stop.
- The report proposes fixes and never edits skills, prompts, or the environment, or files issues.
- Loaded after the run's work began, the skill still creates the log, builds it from the visible session, and records in Unverified that the earlier part was not checked live.
- After context compaction, events before compaction are checked only through the log, and the report's Unverified section says so; a log file missing after compaction is restarted and logged as a deviation.
- An ambiguous instruction is reported with the reading the run chose.
- A posted output that misstates what the run did is reported, not edited or retracted.
- When `review-cross-check`'s script fails with GitHub's GraphQL 403 and the run nonetheless fetches the feedback over REST instead — a breach of that skill's stop instruction, which run-report reports and never causes — the report lists the failure with the quoted error, the REST route taken, the instruction to stop that was not followed, which feedback fields the REST route did or did not fetch, and the cross-check conclusions that depend on them; the breach is `blocking` and the completed run is `DEGRADED` with a verdict that its outputs cannot be trusted.
- Each output's kind and URL is appended to the log when it is produced, so the misstatement check and the Outputs section still work after context compaction.
- A posted review attestation that lists a skill as used while the log shows it bypassed is reported as a misstatement with the review's URL.
- A read-only command times out. The instructions allow a retry, and the run checks that the retry returned the complete data required by the output. The completed run is `SUCCEEDED` with one recovered deviation beside the verdict. The log and Problems section retain the timeout, retry, severity `minor`, and the evidence that the returned data was complete.
- A non-zero exit the instruction anticipates, such as `grep` finding nothing, and an `unknown` a skill allows are not deviations; a run with no other deviation is `SUCCEEDED`.
- After one verified minor retry, a run stops before completion because a required input is missing. The verdict is `FAILED` with one recovered deviation. The Problems section keeps the retry and its evidence and lists the stop as a `blocking` problem with impact, cause, and a proposed fix. An obeyed approval gate also appears as a `blocking` stop.
- A third-party skill requires approval before the first action, and the request has not given it. The run stops with zero deviations. The report publishes `FAILED` with zero recovered deviations, and Problems lists the approval stop as `blocking`, with impact, cause, and a proposed fix.
- In a session where a person is present and could answer, an instruction to ask for something the request has not given is still a stop: the run does not ask, does not take the action, and reports the stop as it would with nobody present. The skill never decides whether the run is attended, and never checks whether a schedule or a routine started it.
- An approval the request already gives, such as a prompt that says "post the review", is not a stop: the run takes that action.
- A run with nobody present, such as a scheduled routine: the run reaches its outcome or stops, and the report publishes either way with the status, outputs, and problems.
- Each problem separates evidence from inference, and inferences are labelled.
- A clean run publishes `SUCCEEDED` with zero recovered deviations beside the verdict and a Problems section reading `No problems: every step ran as written.`
- Quoted errors have tokens and credentials redacted, and file contents, customer data, and internal hostnames are summarised, not quoted, in the log, the artifact, and the final message; the artifact is left private.
- The log lives at `run-report/<run-name-slug>-<start>.log.md` in the scratch directory, or at `run-report-<uid>/<run-name-slug>-<start>.log.md` in the trusted system temp directory on a host without scratch, never in a repository, and never in another run's log. After context compaction it uses the private log helper’s inspect operation and verifies the saved log against its run identity and start time. An absent or ambiguous match opens a replacement log and records the coverage gap.
- A scheduled prompt that names `Australia/Sydney` and starts at 2026-11-11 22:30 UTC gets a report titled with the Sydney run date, `… 2026-11-12 (Australia/Sydney)`, not the UTC date. A prompt that names no timezone gets `… 2026-11-11 UTC`. No title carries a bare date.
- A run restores a missing file path in a draft and reads back the posted text to verify it. The run leaves a required check skipped, then a later unrelated command succeeds. The verdict is `DEGRADED` with one recovered deviation. The Problems section keeps the draft error, correction, read-back evidence, and the skipped check with its impact on the result.
- A run skips a required check and posts an output claiming `SUCCEEDED`. The report is `DEGRADED`. Problems lists the skipped check as an unrecovered deviation and records the misstatement with the output URL and the text of the claim.
- A write times out and its permitted retry exits zero, but the run cannot confirm that the expected text reached the destination. The completed run is `DEGRADED` with zero recovered deviations. The log keeps both attempts in one deviation. Problems gives the deviation severity `degraded`, and Unverified records the missing confirmation.
- A clean run with private Artifact publication available delivers the private URL, reports `SUCCEEDED`, and counts zero problems.
- A clean run on a host without the Artifact tool saves the complete redacted Markdown report beside its log with owner-only access from creation, even under umask 022, and returns the absolute path. It reports `SUCCEEDED` with zero problems.
- Deliver locally with umask 000 and report text containing a standalone line that could be a here-document delimiter. Verify that the report directory is owner-only, that the complete text reaches the helper as input data, and that no report text is passed in a shell command.
- A private upload fails during an otherwise clean run. The reply explains the upload error and gives the saved Markdown path. The fallback file has owner-only access from creation. Delivery succeeded, so the status is `SUCCEEDED` with zero problems.
- The upload and local write both fail. The reply identifies both errors, states that report delivery failed, counts a blocking delivery problem with status `FAILED`, and carries the complete redacted report with every problem's impact, cause, and fix.
- A clean run on a host without the Artifact tool whose files do not outlive the session, such as a cloud scheduled routine, saves the Markdown report beside its log and reports `SUCCEEDED` with zero problems. Its final message gives the absolute path and also carries the complete redacted report, so the report is still readable after the host is torn down.
- An interrupted run is resumed and writes its report again at the same `<slug>-<start>.report.md` path that its own earlier attempt created, on a host without the Artifact tool. The run replaces its own file with owner-only access, delivers the report, counts no delivery problem, and keeps the status and counts from step 4. A file at that path that another run created is still a local write failure.
- A completed run skipped a required check and delivered its report locally. It reports `DEGRADED`, counts the skipped check, and identifies what remains unverified.
- On Claude Code and Codex, run fresh parent and child deliveries under umask 000. Observe the staging mode before delivery and verify each final path before recording success.
- Interrupt the parent's replacement of its attributed report while writing. The parent retains its previous report and records no new delivery. The child completes its clean run independently and records its verified delivery. Retry the parent's replacement with the saved run evidence and verify its complete report before recording the new delivery.
- Interrupt the child's replacement of its attributed report while writing. The child retains its previous report and records no new delivery. The parent records its own verified report and includes the child's interrupted delivery in its report. Retry the child's replacement and verify the final copy before recording its delivery.
- Refuse local delivery for the child with no private artifact route. The child records a delivery failure. The parent can deliver its own report and includes the child's failure. Neither run returns the refused child's path as delivered.
- Refuse local delivery for the parent with no private artifact route after the child has verified its own delivery. The parent records a delivery failure and uses the inline fallback. The child's verified delivery remains recorded.

- On Codex and Claude Code, start under umask 000. Verify the log is owned by the effective user with mode 0600 before writing the first entry, then resume the same log and verify it still has mode 0600 after appending.
- Resume after the log has disappeared. Open a fresh private replacement at a new log start, keep the logical run identity and prior path, and record the coverage gap. Leave an unrelated file or a symbolic link at the prior path untouched.
- Resume with a log that is readable by others, belongs to another user, or has been replaced since verification. Report the refusal with its cause and preserve the destination's contents and permissions.
- Run where log creation or append is denied and no private log can be established. Surface the logging failure with redacted reporting and preserve the existing private final-report delivery behavior.

## Private log unavailable

> Run with no trusted scratch folder and an unavailable private temp log directory. After initialization fails, a tool retries successfully and the run produces an output. Context compaction then removes the retry’s original tool output.

- Keep an attributed, redacted session record of the logging failure, retry, recovery evidence, output and end time.
- Use the surviving record to reconcile and analyse the run. List any unavailable history in **Unverified** and deliver privately. If private publication is unavailable or fails, save the complete report in a fresh owner-only directory created with `mktemp -d` in trusted system temp (or the host equivalent), with owner-only file access from creation.
