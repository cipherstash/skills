---
name: run-report
description: "Logs every problem a run hits and publishes a run report (status, and each problem's analysis and impact) as a private artifact or local Markdown file, even for a clean run. Use when a scheduled task's or routine's prompt lists this skill or asks for a run report, or when asked to report what went wrong in a run. Does not diagnose a single failure, post review findings (review-post), or file issues (filing-github-issues)."
argument-hint: "[run name]"
---

# run-report

Make every **deviation** visible. A deviation is any point where the run did not do what its prompt or a skill said, as written: a command that failed, a retry, a fallback route, a workaround, a step skipped or done in part, a value left `unknown` where no instruction allowed it, a gap filled by assumption. Keep corrected deviations visible so readers can see what happened and how the run verified recovery.

This skill records; it changes nothing about how the run behaves except that every approval gate the request has not answered becomes a stop. Follow every other skill's and the prompt's instructions as written, including each instruction to stop, and never continue past a stop to give the report more to say. An instruction to ask, or to get an approval, from any skill, is a stop, whoever is present, unless all it asks for is an approval the request already gives: do not ask, do not take the action, and never treat silence as consent. Never decide whether the run is attended, or check whether a schedule or a routine started it; the rule is the same either way. Once company skills hold no approval gates, this catches only third-party skills. The report still publishes after any stop. The skill proposes fixes and never makes them: it does not edit skills, prompts, or the environment, or file issues.

Every run must deliver a report. Count a delivery problem only when no supported method delivers it.

## Inputs

- The run's prompt and the skills it loaded: the instructions deviations are measured against.
- A run name, if given; otherwise derive one from the prompt and its target, such as `Code review PR 1496`; when the prompt names no task or target, `Unnamed run <run date>`, with the run date as step 5 defines it. Never ask.

- A run ID and target, when the calling skill supplies them. Otherwise use the run name and start time as its identity and make the name unique among runs that share the session.

## Private log writes

Use `python3 "<skill dir>/scripts/private_log.py" create "<log path>"` for every fresh or replacement log. Pass the header on standard input as one block of nonblank lines ending with a blank line within 16 KiB. Use the session's trusted scratch directory or its trusted system temp location as step 1 specifies. The Python 3 helper uses POSIX file operations on Codex and Claude Code. It creates a missing log directory with mode 0700 and opens the log exclusively with mode 0600 from creation. It requires the log directory to be owned by the effective user with mode 0700 (an inherited setgid bit is allowed) and refuses directory symlinks. Where the host grants access beyond POSIX mode bits, use only a location where host permissions also restrict access to the owner.

Use `python3 "<skill dir>/scripts/private_log.py" inspect "<log path>"` to read the device and inode on the first output line and the header below it. Pass `--identity "<device>:<inode>"` when inspecting the saved path with a recorded file identity. The helper opens without following links or blocking and checks the opened file’s type, owner, mode, link count and any supplied file identity before reading. Verify its run identity and start time against the session's record before using those numbers. For every entry, including the end time, use `python3 "<skill dir>/scripts/private_log.py" append "<log path>" --identity "<device>:<inode>"` and pass the entry on standard input. Keep the verified numbers with the saved log path. The helper checks ownership, file type, mode and identity on the opened file before reading the entry. It rejects symbolic links and files with multiple hard links.

A nonzero exit means private logging failed. Preserve the rejected path and report the failure without including the entry's sensitive content. Use the replacement rule in step 1 for an absent or unverifiable log. If you cannot establish a private log, keep an attributed, redacted session record for steps 2–4. Record the run identity, start time, logging failure and any history gap in the session summary so they survive compaction. Continue to the private delivery methods in step 5. Never send log content to an insecure location or bypass the helper with shell redirection to the log.

## Steps

1. **Open the log.** Create the log at `run-report/<slug>-<start>.log.md`, where the slug is the run name in lowercase ASCII letters and digits with every other run of characters replaced by a single hyphen and no leading or trailing hyphen, and `<start>` is the run's start time as `YYYYMMDD-HHMMSS` — or, when this skill loaded late and the start is unknown, the load time, noted as such. Use the session’s trusted scratch directory as the base for `run-report/`. On a host without one, use the trusted system temp directory (`$TMPDIR`, else `/tmp`) as the base and use `run-report-<uid>/` in place of `run-report/`, where `<uid>` is the numeric effective user ID from `id -u`. Keep it outside repositories so the log survives any worktree the run removes. Never write to another run's log. State the full log path and the run's start time in the session once the log exists, so a compaction summary keeps them. Record in the log's header the run name, start time, host product (such as Claude Code or Codex), model ID, the session ID when the host exposes one, and the prompt's skills, each marked loaded or missing. A missing skill is the first deviation. When this skill was loaded after the run's work began, still create the log now and note the late load in it. Include the run identity and target in the header and state them with the path and start time. After compaction verify the saved log's header against the recorded identity and start time before appending. If the path is missing, search for a single header matching the recorded identity and start time. A shared session ID, matching target, or overlapping time alone never identifies a log. If its identity cannot be verified, preserve the old file, open a replacement with a new log start and the same logical run identity, and record the lost coverage as a deviation and in **Unverified**. Retain a reference to the previous log when known. Completion: the private log exists at that path, or the session records why private logging failed.

2. **Log as you go.** Continue the run's own work. The moment a deviation happens, record an entry before doing anything else. Append it to the private log if available. Otherwise add the redacted entry to the session record and carry it forward in the compaction summary:
   - **Where**: the skill and step, or the prompt line, whose instruction was not followed as written.
   - **What happened**: the command or tool call and its exact error, exit code, or output, quoted. Quote only the lines that show the problem. Redact tokens, secrets, and credentials, and summarise rather than quote file contents, customer data, and internal hostnames.
   - **What the run did instead**: the retry, alternate command or API, manual step, assumption, or skip. When an instruction said to stop and the run continued anyway, say so; that is itself a deviation.

   A non-zero exit or warning planned as an outcome of a step, such as `grep` finding nothing or a check whose failure selects a branch, is not a deviation. Log a timeout or other failure and its retry as one deviation even when the instructions permit the retry. When the run corrects a deviation, record the correction and the evidence that it restored the required work or output. Keep the original entry.

   When the run stops — obeying a stop instruction or an approval gate — record an entry for the stop with the same fields, even though obeying it is not a deviation. When the run produces an output — a posted review, a comment, a PR, an issue — record its kind and URL, with any claim it makes about which skills or steps ran. When the run's work ends, record the end time. Completion, checked when the run's work ends: every output is in the private log or redacted session record, and every unanticipated non-zero exit, tool error, retry, and alternate route still visible in the session and attributable to this run has an entry.

3. **Reconcile.** Read back through the session as far as it is still visible — or, when this skill was loaded late, build the log or redacted session record from it now. Require positive attribution to this run for each event or output. Match the run's own dispatch, tool call, delegate return or saved handoff to its identity. Record that association as the work happens when runs share a session. A session ID and time overlap do not establish ownership, and neither does the same PR. Keep caller, sibling and other attempt events in their owning logs. A caller records a child's outcome and any impact on the caller's work. If potentially relevant evidence cannot be attributed, note the gap in **Unverified** without importing it as a deviation. Look for these missed deviations in this run's events:
   - unanticipated non-zero exits and tool errors, including ones a later call succeeded past;
   - retries and timeouts;
   - fallbacks: a different command, API, endpoint, or tool than the one written;
   - steps skipped, partly done, or done out of order;
   - data read in part: truncated output, an unread page, a file too large to read;
   - values reported `unknown` where no instruction allowed it, or guessed;
   - instructions that were ambiguous, contradictory, or impossible here, and the reading the run chose — unless an instruction said to ask, which makes it a stop;
   - missing skills, tools, permissions, credentials, or network access;
   - warnings the run noted and moved past that bear on an output.

   When context was compacted, or the skill was loaded late, check the earlier part of the session using the private log or surviving redacted session record. Record any unavailable history in **Unverified**.

   Then compare the outputs in the private log, redacted session record and visible session with the recorded deviations. A claim in an output that the log contradicts — a skill or step named as used while the log shows it bypassed or degraded, tests reported passing that failed, feedback reported fully checked that was read in part — is a **misstatement**: add a deviation naming the output's URL and what it claims. Only read the outputs; do not edit, retract, or comment on them. An output that cannot be read goes in **Unverified**. Completion: every item above was checked against the visible events attributable to the run, any gap is recorded as unverified, and every output was compared with the log.

4. **Analyse.** For each deviation, add:
   - **Impact**: which outputs, findings, or claims rest on it, and what is now unverified or wrong. A fallback that fetched less data than the written route says which data, and which conclusions depended on it.
   - **Cause**: what the evidence shows, separated from what is inferred; label each inference.
   - **Fix**: the change to the skill, prompt, or environment that would stop it recurring, proposed only.
   - **Severity**: `blocking` when the run's output cannot be trusted without rework, `degraded` when it stands with stated gaps, `minor` when the output is unaffected. Continuing past a stop or an approval gate the request did not give is always `blocking`. If a write’s delivery remains unconfirmed after a retry, give the deviation at least `degraded` severity and record the missing confirmation in **Unverified**.

   Count a deviation as recovered when it is `minor`, the correction fully restored the required work or output, and the private log or redacted session record shows how the run verified that result. A later command's success alone leaves a skipped check unresolved. An approval bypass stays `blocking` regardless of later results.

   Set the run status:
   - `FAILED` when the run stopped before completing its work on an error, a missing prerequisite, or an approval the request did not give. Log and report the stop as a `blocking` problem with impact, cause, and fix, even when the run obeyed it. Count a stop the instructions name as the nothing-to-do outcome, such as "nothing to commit", as completion only when the run reached that outcome without an error, a missing prerequisite, or an approval the request did not give causing the stop.
   - `SUCCEEDED` when the run completed and every deviation qualifies as recovered, including a clean run with zero deviations.
   - `DEGRADED` for every other completed run. If any problem is `blocking`, the verdict explicitly warns that the outputs cannot be trusted.

   Completion: every deviation has impact, cause, fix, and severity, and every recovered deviation has evidence.

5. **Deliver the report.** Choose a supported method before publishing. When the host can publish privately with its Artifact tool, follow its instructions and keep the artifact private. Otherwise save the complete report as `<slug>-<start>.report.md` beside the log, or, if the log is unavailable, in a fresh owner-only directory outside repositories. On POSIX, run `mktemp -d` in the trusted system temp location from step 1 and use the returned path. On another host, use its equivalent for creating a private temp directory. For every local delivery, including an upload fallback, create a new file exclusively with owner-only access from creation (POSIX mode 0600 or the host equivalent). When the path holds a report this run created in an earlier attempt, replace it: create a new owner-only file the same way beside it, then rename it over the old one. Treat any other existing path or inability to enforce these permissions as a local write failure. Sharing either copy is the user’s choice. Title it with the run name and the **run date**: the calendar date the run started, in the timezone the prompt names, followed by that timezone, as in `Vanta triage 2026-11-12 (Australia/Sydney)`. When the prompt names no timezone, use the UTC date labelled `UTC`, as in `Vanta triage 2026-11-11 UTC`. Never title a report with a bare date: a scheduled run's UTC date can be a day behind the date it was scheduled on. Sections, in order:
   - **Status** — the status, run name, run ID and target if supplied, start and end time, host product, model ID, skills loaded and missing, and a one-line verdict on whether the outputs can be trusted, followed by the number of recovered deviations.
   - **Outputs** — each output the run produced, with its URL, and the deviations it rests on.
   - **Problems** — blocking first, then degraded, then minor. For each, give the severity, where it occurred, what happened, what the run did instead, impact, cause, and fix. Include the recovery evidence for each recovered deviation.
   - **Unverified** — what this run could not confirm, and why.

   Include every blocking stop identified in step 4 in the Problems section. Apply step 2’s redaction rules to the artifact, local file and final message. With zero problems the Problems section reads `No problems: every step ran as written.`

   If private publication fails, record the redacted error as a delivery note and save the complete Markdown report using the same local delivery rule, including the private temp directory when the log is unavailable. Successful delivery by either method preserves the status and counts from step 4. If every supported method fails, record the errors, count one blocking delivery problem, and set the status to `FAILED`. Preserve all work problems and counts.

6. **Report.** End the final message with the status, counts by severity and the private URL or absolute Markdown path. If an upload failed, explain the error and identify where the report was saved. When the report was delivered only as a local file, also carry the complete redacted report in the final message, since the file may not outlive the host. If delivery failed, state that plainly, give the redacted errors and carry the complete redacted report in the final message.
