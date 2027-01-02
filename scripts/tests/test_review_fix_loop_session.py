"""What the published review-fix-loop skill must say, so that a session can run its rounds without a script."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "plugins" / "company-skills" / "skills" / "review-fix-loop"


class ReviewFixLoopSkillTest(unittest.TestCase):
    SKILL = SKILL_DIR / "SKILL.md"

    def test_the_command_and_a_request_reach_the_same_instructions(self):
        text = self.SKILL.read_text()
        front = text.split("---")[1]
        self.assertIn("name: review-fix-loop", front)
        self.assertNotIn("disable-model-invocation", front)
        self.assertFalse((SKILL_DIR / "agents" / "openai.yaml").exists())
        self.assertIn("all follow these same instructions", " ".join(text.split()))
        self.assertIn("## Running the rounds in this session", text)

    def test_skill_passes_short_arguments_and_stops_without_a_pull_request(self):
        text = " ".join(self.SKILL.read_text().split())
        self.assertIn("Stop, name the problem and start nothing when", text)
        for stop in ("no pull request is named", "a count is not a whole number of at least 1", "a setting has no value",
                     "a resume argument has no run id, has an invalid run id, or is unattached to a target"):
            with self.subTest(stop=stop):
                self.assertIn(stop, text)

    def test_prerequisites_apply_per_finding(self):
        text = self.SKILL.read_text()
        self.assertIn("Installable packages count as available", text)
        self.assertIn("Exclude only findings whose required checks or fixes need a missing prerequisite", text)

    def test_the_run_stops_before_round_1_on_a_pull_request_it_cannot_work_on(self):
        text = self.in_session()
        before = text[:text.index("Each round:")]
        for stop in ("closed or merged", "Name both repositories", "head repository is gone or cannot be read",
                     "cannot push to its head branch", "`maintainer_can_modify`", "only when its push URL identifies the head repository"):
            with self.subTest(stop=stop):
                self.assertIn(stop, before)

    def test_skill_names_the_steps_that_push_and_says_to_allow_them(self):
        text = " ".join(self.SKILL.read_text().split())
        self.assertIn("`git push`", text)
        self.assertIn("an unattended run needs them allowed", text)

    def test_skill_documents_trust_by_write_access(self):
        text = " ".join(self.SKILL.read_text().split())
        self.assertIn("write access", text)
        self.assertIn("admin or write", text)
        self.assertIn("maintain role as write and the triage role as read", text)
        self.assertNotIn("write, maintain or admin", text)

    def test_skill_says_the_loop_never_switches_the_persons_checkout(self):
        # Ticket #275: the fix step works in its own worktree, and nothing detaches at the end.
        text = " ".join(self.SKILL.read_text().split())
        self.assertIn("never switches the person's checkout", text)
        self.assertIn("a git worktree of its own", text)
        self.assertNotIn("detached HEAD", text)
        self.assertNotIn("git switch --detach", text)
        cases = " ".join((SKILL_DIR / "tests" / "prompts.md").read_text().split())
        self.assertNotIn("detached HEAD", cases)
        self.assertIn("never switches the person's checkout", cases)

    def test_no_trusted_team_line_is_left_in_the_skill_agents_md_the_readme_or_the_prompts(self):
        for path in (self.SKILL, ROOT / "AGENTS.md", ROOT / "README.md", SKILL_DIR / "tests" / "prompts.md"):
            with self.subTest(path=path.name):
                self.assertNotIn("Trusted team", path.read_text())

    def test_explicit_resume_uses_a_predecessor_even_if_its_log_matches(self):
        text = self.SKILL.read_text()
        self.assertIn("Treat the named run only as a predecessor", text)
        self.assertIn("Do not pass its ID to preflight", text)
        self.assertIn("use fresh setup even if a saved log or caller record matches the named run", text)
        self.assertIn("reuse its log, checkpoint or report path for the new attempt", text)
        recovery = self.recovery()
        self.assertIn("`predecessorRunId` (the run ID named by explicit resume, or `null` for a fresh allowance)", recovery)
        self.assertIn("Record the immediate predecessor separately from the original allowance", recovery)
        self.assertIn("When resuming a resume, follow its verified original allowance ID and reconcile all registered reservations against that root.", recovery)
        self.assertIn("Read back the predecessor's completed public writes and carry their verified IDs into reconciliation before preparing any new write.", recovery)

    def test_interrupted_explicit_resume_continues_its_new_attempt(self):
        text = " ".join(self.SKILL.read_text().split())
        self.assertIn("Apply fresh setup once per new invocation.", text)
        self.assertIn("After compaction or interruption, continue the verified attempt for that invocation, including one started by an explicit resume.", text)

    def test_report_replacement_is_limited_to_the_current_attempt(self):
        recovery = self.recovery()
        self.assertIn("Only a same-attempt continuation may replace a verified run-owned copy", recovery)
        self.assertIn("Verify and link already delivered predecessor reports as historical evidence", recovery)

    def test_ticket_child_continuation_reuses_its_record_without_explicit_resume(self):
        caller = SKILL_DIR.parent / "implement-tickets/references/in-session.md"
        self.assertIn("Do not express that continuation as an explicit resume", caller.read_text())
        text = self.SKILL.read_text()
        self.assertIn("Continue its verified log, checkpoint, round count and deadlines", text)
        self.assertIn("Reconcile any interrupted write from GitHub before retrying it", text)

    def test_accepts_multiple_targets_with_optional_resume_and_rejects_unknown_words(self):
        text = self.SKILL.read_text()
        self.assertIn(
            'argument-hint: "<pull request> [resume <run-id>] [<pull request> [resume <run-id>]]...'
            ' [rounds <n>] [agents <n>]"',
            text,
        )
        settings = text.split("## Settings")[1].split("\n## ")[0]
        self.assertEqual(re.findall(r"^\| `(\w+) ", settings, re.MULTILINE), ["rounds", "agents"])
        self.assertIn("`resume <run-id>` immediately after each target", settings)
        self.assertIn("name the unknown word", settings)
        self.assertIn("before any change", settings)

    def test_multiple_prs_use_their_current_bases_and_one_delegate_budget(self):
        text = self.in_session()
        for rule in ("independent PRs in parallel", "bottom up", "its own current base",
                     "unrequested", "one budget", "separate log", "fresh run id per PR",
                     "unknown stack membership"):
            with self.subTest(rule=rule):
                self.assertIn(rule, text)

    def test_preflight_and_prerequisite_checks_precede_the_opening_audit(self):
        # Ticket #531: five setup steps took 28 to 45 seconds before the opening audit.
        text = self.in_session()
        before = text[:text.index("Each round:")]
        command = 'python3 "<skill dir>/scripts/preflight.py" <PR>'
        self.assertTrue(before.startswith(f"## Running the rounds in this session Set up each pull request with one "
                                          f"preflight command, run from the target clone: `{command}`"))
        self.assertIn("With one pull request, run it first, straight after the settings above are validated.", before)
        self.assertNotIn("before any other step", before)
        self.assertIn("start the opening audit after the ready preflight, log setup and prerequisite checks", before)
        self.assertIn("Before the opening audit for each ready PR", before)
        self.assertIn("Record every missing prerequisite together", before)
        self.assertNotIn("First check that `git rev-parse --show-toplevel` succeeds", before)
        for result in ("notAClone", "repositoryUnresolved", "pullUnreadable", "`closed`", "`merged`", "headGone",
                       "wrongClone", "noPushAccess", "pushAccessUnknown", "runExists", "runDirUnwritable"):
            with self.subTest(result=result):
                self.assertIn(result, before)
        self.assertTrue((SKILL_DIR / "scripts" / "preflight.py").is_file())

    def test_ready_upper_waits_for_all_requested_lower_results(self):
        before = self.in_session().split("Each round:")[0]
        self.assertIn("For a requested upper PR, start no audit until stack eligibility passes", before)
        self.assertIn('python3 "<skill dir>/scripts/stack_eligibility.py"', before)
        self.assertIn("Start no audit, fix or push for them", before)

    def test_upper_opening_audit_uses_the_comparison_that_passes_eligibility(self):
        rounds = self.in_session().split("Each round:", 1)[1]
        opening_rule = rounds.split("1. Run", 1)[0]
        self.assertIn("compare the prepared head and base commit with the pair that passed stack eligibility",
                      opening_rule)
        self.assertIn("repeat stack eligibility using the newly prepared pair", opening_rule)
        self.assertIn("never start an unprepared opening audit", opening_rule)

    def test_several_pull_requests_log_the_ordering_phase_in_one_coordinating_log(self):
        # PR #538 review: with several pull requests, failures before any preflight went unlogged.
        text = self.in_session()
        ordering = text[:text.index("When each PR's turn comes")]
        self.assertIn("open one coordinating log", ordering)
        self.assertIn("before resolving the clone", ordering)
        self.assertIn("A pull request skipped before its preflight", ordering)
        self.assertIn("records the log's absolute path in `run-log.md` only for a ready run", text)

    def in_session(self):
        text = self.SKILL.read_text()
        start = text.index("## Running the rounds in this session")
        return " ".join(text[start:text.index("## Trusted feedback")].split())

    def test_in_session_resolve_filters_threads_and_replies_with_the_fixing_commit(self):
        # PR #301 review: the in-session path handed review-resolve the whole audit report.
        text = self.in_session()
        self.assertNotIn("then `company-skills:review-resolve` with that report", text)
        self.assertIn("raised by a trusted comment", text)
        self.assertIn("counts as fixed", text)
        self.assertIn("keeps the whole thread open", text)
        self.assertIn("naming its fixing commit", text)

    def test_in_session_resolves_addressed_threads_from_the_first_audit(self):
        # Ticket #384 (ADR 0024): every current audit, the first included, goes to review-resolve before any fix.
        text = self.in_session()
        self.assertNotIn("No thread is resolved on the first audit", text)
        self.assertIn("every audit, the first included", text)
        self.assertLess(text.index("`company-skills:review-resolve`"), text.index("`company-skills:review-fix`"))
        self.assertIn("A failed check about other code does not hold a thread back", text)
        reference = " ".join((SKILL_DIR / "references" / "audit-and-resolution.md").read_text().split())
        for field in ("stable id", "source links", "trust", "scope", "evidence", "every thread"):
            with self.subTest(field=field):
                self.assertIn(field, reference)
        self.assertIn("`partial`", reference)
        self.assertIn("unverified", reference)

    def test_in_session_fixes_minor_findings_about_the_change(self):
        # Ticket #385 (ADR 0024): every trusted defect the PR introduces is eligible, minor ones included.
        text = self.in_session()
        self.assertNotIn("minor and pre-existing findings go to the report only", text)
        self.assertIn("minor ones included", text)
        assignment = (SKILL_DIR / "references" / "fix-round.md").read_text()
        self.assertIn("Never send pre-existing findings", assignment)
        self.assertIn("15 minutes after the push", self.completion())
        self.assertIn("`cipherstash-agent`", self.completion())

    def test_in_session_dispatches_review_fix_once_per_round_with_an_assignment(self):
        # Ticket #385: one review-fix run per round owns every fix worker, in a worktree detached at the audited head.
        text = self.in_session()
        self.assertIn("run `company-skills:review-fix` once", text)
        reference = " ".join((SKILL_DIR / "references" / "fix-round.md").read_text().split())
        self.assertIn("assignment", reference)
        self.assertIn("git worktree add --detach", reference)
        self.assertIn("every assigned id", reference)

    def test_in_session_publishes_through_authoring_pull_requests_without_rewriting(self):
        # Ticket #385: one integration step pushes new signed commits with authoring-pull-requests, never a rewrite.
        # Ticket #534: the session runs the publish command itself, and starts that agent only when the branch moved.
        text = self.in_session()
        self.assertIn("Publish with `scripts/publish_round.py`, run by this session", text)
        self.assertIn("Start the integration agent only when it returns `branch-moved` or `push-refused`", text)
        reference = " ".join((SKILL_DIR / "references" / "fix-round.md").read_text().split())
        self.assertIn('publish_round.py" publish', reference)
        self.assertIn("never force-pushes, rebases or rewrites a commit", reference)
        self.assertIn("Adding commits to an existing pull request", reference)
        self.assertIn("fast-forward push", reference)
        self.assertIn("git ls-remote", reference)

    def test_in_session_keeps_the_callers_agent_budget_across_nested_skills(self):
        # Ticket #386: `agents` now binds the session's route too, and the skills it runs share it (#368).
        settings = " ".join(self.SKILL.read_text().split())
        self.assertNotIn("wherever this session runs the rounds itself, it has no effect", settings)
        text = self.in_session()
        self.assertIn("references/refutations.md", text)
        reference = " ".join((SKILL_DIR / "references" / "refutations.md").read_text().split())
        self.assertIn("never has more than `agents`", reference)
        self.assertIn("agent limit", reference)
        self.assertIn('"agents"', reference)
        # At one slot the fixer returns, freeing its slot, before a fresh agent checks its refutations.
        self.assertIn("`provisional`", reference)
        self.assertLess(reference.index("has returned"), reference.index("start one fresh audit agent"))
        self.assertIn("the session holds no slot", reference)
        self.assertIn("sum of all reservations", reference)
        self.assertIn("at most `n - 1` delegates", reference)

    def test_in_session_replies_once_on_trusted_audit_checked_refutations_and_sends_disputes_to_a_person(self):
        # Ticket #386 (#347): a supported refutation gets one reply and its thread stays open; weak
        # refutations and an audit that disputes a fixer's refutation become decisions for a person.
        reference = " ".join((SKILL_DIR / "references" / "refutations.md").read_text().split())
        self.assertIn("reply to the refuted ones", reference)
        self.assertIn("every source is trusted", reference)
        self.assertIn("thread stays open", reference)
        self.assertIn("mixed thread", reference)
        self.assertIn("**Refuted, with evidence**", reference)
        self.assertIn("decision for a person", reference)
        self.assertIn("disputes", reference)
        resolution = " ".join((SKILL_DIR / "references" / "audit-and-resolution.md").read_text().split())
        self.assertNotIn("Replies to refuted threads are not part of this step.", resolution)

    def verification(self):
        return " ".join((SKILL_DIR / "references" / "verification.md").read_text().split())

    def test_in_session_round_cap_counts_review_fix_runs_and_verifies_the_last_head(self):
        # Ticket #387: the cap counts review-fix runs only, and the last pushed head is verified even at the cap.
        text = self.in_session()
        self.assertIn("references/verification.md", text)
        self.assertIn("It counts `review-fix` runs", " ".join(self.SKILL.read_text().split()))
        self.assertIn("At the round cap, still run steps 1 and 2 on the last pushed head", text)
        reference = self.verification()
        self.assertIn("Audits, resolutions, publishing and waits count none", reference)
        self.assertIn("even when the cap is spent", reference)
        self.assertIn("every finding", reference)
        self.assertIn("no `review-fix` run", reference)

    def test_in_session_retries_a_fix_that_came_back_once_then_asks_for_a_decision(self):
        # Ticket #387: a claimed fix that survives verification gets one retry within the cap, then a decision request.
        text = self.in_session()
        self.assertNotIn("If a finding a round fixed comes back open there, stop after step 2", text)
        reference = self.verification()
        self.assertIn("one more attempt", reference)
        self.assertIn("`needs-decision`", reference)
        self.assertIn("the other findings go on", reference)
        self.assertIn("`partial`", reference)

    def test_in_session_checks_each_patch_against_a_head_that_moved(self):
        # Ticket #387: on a concurrent push, redundant patches are omitted and materially changed claims re-audited.
        reference = self.verification()
        self.assertIn("Adding commits to an existing pull request", reference)
        self.assertIn("whether it descends from the audited commit", reference)
        self.assertIn("audit the replacement head with its current base before integrating anything", reference)
        self.assertIn("already on the branch", reference)
        self.assertIn("left out", reference)
        self.assertIn("back to the audit", reference)
        self.assertIn("never force-pushes", reference)
        self.assertIn("`review-fix-loop/pr-<number>-r<round>-<run>`", reference)

    def test_in_session_every_stop_ends_with_the_report_and_the_closing_comment(self):
        # PR #301 review: only the round-cap stop wrote a report and posted the closing comment.
        text = self.in_session()
        self.assertNotIn("Stop at the round cap and list what is still open. Then remove", text)
        self.assertIn("However the run stops", text)
        self.assertIn("`company-skills:run-report`", text)
        self.assertIn("links the run report", text)

    def test_in_session_keeps_commits_a_push_did_not_take(self):
        # PR #301 review: a refused push followed by removing the worktree lost the fix commits.
        text = self.in_session()
        self.assertIn("verified pushed commit or recovery branch", text)
        self.assertIn("references/verification.md#when-someone-else-pushed-meanwhile", text)
        self.assertLess(text.index("verified pushed commit or recovery branch"),
                        text.index("checkout.py remove-clean"))

    def test_in_session_never_calls_a_head_clean_with_ci_running_or_untrusted(self):
        # PR #301 review: CI still running, or failing only in untrusted checks, ended as nothing open.
        text = self.in_session()
        self.assertIn("`CI still running`", text)
        self.assertIn("`CI failing, not trusted`", text)
        self.assertIn("never call the head clean", text)

    def completion(self):
        return " ".join((SKILL_DIR / "references" / "completion.md").read_text().split())

    def test_in_session_diagnoses_each_ci_failure_before_it_stops(self):
        # Ticket #388 (#304): a conflicted pull request with no check runs ended as nothing open.
        text = self.in_session()
        self.assertIn("references/completion.md", text)
        self.assertIn("`merge conflict`", text)
        self.assertIn("`CI missing`", text)
        self.assertIn("`CI failing, unrelated`", text)
        reference = self.completion()
        for phrase in ("`mergeable_state`", "Caused by the pull request", "Rerun it once", "Unrelated",
                       "No CI applies", "not applicable, full suite unverified", "`partial`"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, reference)

    def test_in_session_waits_only_for_a_review_the_repository_triggers_on_that_head(self):
        # Ticket #388: #303 stopped before the first review landed; #305 waited for a review no push triggers.
        text = self.in_session()
        self.assertIn("references/completion.md#waiting-for-the-automated-review", text)
        self.assertNotIn("with the workflow's caps: up to 30 minutes on a ready pull request", text)
        reference = self.completion()
        for phrase in ("up to 30 minutes", "`synchronize`", "`ready_for_review`", "the head the run started on",
                       "Work on the feedback that is there", "timed out", "reviewed head", "never requests a review"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, reference)

    def recovery(self):
        return " ".join((SKILL_DIR / "references" / "recovery-and-summary.md").read_text().split())

    def test_in_session_keeps_one_current_summary_comment_and_returns_the_runs_result(self):
        # Ticket #389 (#308): a rerun posted a new closing comment each time; the session updates its one summary.
        text = self.in_session()
        self.assertIn("references/recovery-and-summary.md#the-summary-comment", text)
        self.assertNotIn("post the one closing comment", text)
        reference = self.recovery()
        for phrase in ("<!-- review-fix-loop:summary -->", "PATCH", "read it back",
                       "the final head", "publication results", "recoverable unpublished work",
                       "`complete` or `partial`"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, reference)
        # A summary that could not be updated is a failed required publication: the run is partial.
        self.assertIn("A required publication that failed makes the run `partial`", reference)
        # Review of #392: a POST with no answer has no comment id to read back, so the run looks for its marker.
        self.assertIn("post with no answer has no comment id", reference)

    def test_in_session_restarts_from_the_current_head_and_carries_history_forward(self):
        # Ticket #389: a run restarted after a push audits the current head, recovers what earlier runs
        # recorded, says what it could not recover, and carries decision requests forward.
        text = self.in_session()
        self.assertIn("references/recovery-and-summary.md#restarting-a-run", text)
        reference = self.recovery()
        for phrase in ("`review-fix-loop/pr-<number>-r*`", "`review-fix-loop/pr-<number>-r<round>-<run>`",
                       "Restore the original cap, consumed rounds", "allow no additional fix dispatch",
                       "scripts/reserve.py", "before launching the fixer", "only its absolute path",
                       "Audit the pull request's current head", "never pushes a round again",
                       "missing history", "the decision stands", "a trusted person answers",
                       "new evidence", "the code it cites changes", "only the replies and updates still owed"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, reference)

    def test_the_skill_records_no_benchmark_data(self):
        # Ticket #609: benchmarking lives in scripts/benchmark503/, and the skill has no mode for it.
        self.assertFalse((SKILL_DIR / "scripts" / "timings.py").exists())
        self.assertFalse((SKILL_DIR / "references" / "measurements.md").exists())
        for name in ("timings.py", "test_timings.py"):
            with self.subTest(name=name):
                self.assertTrue((ROOT / "scripts" / "benchmark503" / name).is_file())
        for path in (self.SKILL, *sorted((SKILL_DIR / "references").glob("*.md"))):
            text = " ".join(path.read_text().split())
            for phrase in ("timings", "measurements", "benchmark", "unknownLaunchRounds", "wall seconds",
                           "how long the run waited", "minutes waited"):
                with self.subTest(path=path.name, phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_both_reports_come_from_the_private_checkpoint(self):
        self.assertIn("references/checkpoint.md", self.in_session())
        text = " ".join((SKILL_DIR / "references" / "checkpoint.md").read_text().split())
        for phrase in ("audited head", "attempts", "decisions", "checks", "publications and their read-backs",
                       "recovery branches", "worktrees", "`checkpoint.json`", "replace it atomically",
                       "Record each reservation and finding assignment before launching the fixer",
                       "Save the original deadlines", "never overwrite the source checkpoint", "render both reports from the checkpoint", "round counts",
                       "Leave out elapsed times, phase durations, overlap and agent counts",
                       "never a deviation"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    def test_a_restart_keeps_the_deadline_of_an_earlier_push(self):
        self.assertIn("checkpoint the push time and original wait deadlines", self.in_session())
        self.assertIn("one shared 15-minute deadline", self.in_session())
        reference = self.recovery()
        restart = reference[reference.index("## Restarting a run"):]
        self.assertIn("keep that push's saved time and deadline", restart)
        self.assertIn("Never start the 15 minutes again", restart)

    def test_a_restart_gives_a_review_from_a_later_event_its_own_deadline(self):
        reference = self.recovery()
        restart = reference[reference.index("## Restarting a run"):]
        for phrase in ("for CI and a review due from that push (`synchronize`)",
                       "When a due wait has expired",
                       "read CI again without waiting when the review wait ends, whether the review landed or timed out",
                       "A review due from a later `ready_for_review`, `opened` or `reopened` event keeps its 30 minutes from that event",
                       "even when the push's deadline has passed or its saved time is missing"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, restart)
        self.assertNotIn("for CI and the due review", restart)

    def test_a_carried_starting_review_uses_the_earlier_deadline_on_resume(self):
        self.assertIn("earlier of its original deadline and the first post-push deadline",
                      self.completion())
        self.assertIn("Restore the original triggering event time and the original push time",
                      self.recovery())
        self.assertIn("Apply the earlier cutoff before polling", self.recovery())
        self.assertIn("take the cutoff snapshot", self.recovery())
        self.assertIn("report the review as `pending` and give the missing timestamp as the cause",
                      self.recovery())
        checkpoint = (SKILL_DIR / "references" / "checkpoint.md").read_text()
        self.assertIn("Preserve the time and deadline of the first push that caps that review across later pushes",
                      checkpoint)
        self.assertIn("check the clock before polling", self.completion())
        self.assertIn("Use GitHub's review submission timestamp (`submitted_at`)", self.completion())
        self.assertIn("An attestation submitted at or before the deadline counts", self.completion())
        self.assertIn("When the snapshot cannot be read, report the review as pending", self.completion())
        cases = (SKILL_DIR / "tests" / "prompts.md").read_text()
        for expected in ("23:07:52 UTC", "23:20:53 UTC", "no extra review poll"):
            with self.subTest(expected=expected):
                self.assertIn(expected, cases)

    def test_a_review_from_a_new_event_after_publication_keeps_30_minutes(self):
        # Issue #611: a pull request marked ready after a push got only what was left of the push's 15 minutes.
        reference = self.completion()
        for phrase in ("CI and a review due from that push (`synchronize`) share one deadline 15 minutes after the push",
                       "A review due from a new event after publication gets up to 30 minutes from that event",
                       "each within its own deadline",
                       "When a review is due on the last head, do not wait for an earlier head's review",
                       "When a due review has a later deadline, keep waiting for that review until then"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, reference)
        self.assertNotIn("within the same post-push deadline if the run pushed", reference)
        self.assertIn("any trusted review due from that push within one shared 15-minute deadline", self.in_session())
        audit = " ".join((SKILL_DIR / "references" / "post-push-audit.md").read_text().split())
        for phrase in ("Keep the push-time deadline for CI and a review due from that push.",
                       "Apply the same deadline as a cap to a still-applicable starting-head review.",
                       "A review due from a new event after publication keeps [its own deadline]",
                       "within each one's applicable deadline"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, audit)

    def test_description_and_stop_case_say_a_fix_that_came_back_does_not_stop_the_run(self):
        # Ticket #389: since #387 the session retries a returning fix once, then asks a person, and goes on.
        front = " ".join(self.SKILL.read_text().split("---")[1].split())
        self.assertNotIn("a round pushes nothing, a fixed finding comes back, or at the round cap", front)
        self.assertIn("retries it once", front)
        self.assertIn("summary", front)
        cases = " ".join((SKILL_DIR / "tests" / "prompts.md").read_text().split())
        self.assertNotIn("- The run stops when nothing that keeps it going is open, when a round pushes nothing, "
                         "when a finding a round fixed comes back open", cases)
        self.assertIn("A finding a round fixed that comes back open does not stop the run", cases)

    def test_in_session_a_refused_push_and_a_moved_branch_take_one_procedure(self):
        # Review of #392: a refused push merged FETCH_HEAD and skipped the checks for redundant and changed fixes.
        text = self.in_session()
        self.assertNotIn("it should merge", text)
        self.assertNotIn("If nothing was pushed, stop.", text)
        reference = self.verification()
        self.assertIn("when the tip matched but the push was then refused, for example because the branch moved", reference)
        publish = " ".join((SKILL_DIR / "references" / "fix-round.md").read_text().split())
        self.assertNotIn("is merged and pushed once more", publish)
        authoring = " ".join((SKILL_DIR.parent / "authoring-pull-requests" / "SKILL.md").read_text().split())
        self.assertNotIn("merge `FETCH_HEAD`", authoring)
        self.assertIn("On a non-fast-forward refusal, fetch the new tip", authoring)

    def test_in_session_a_round_that_pushes_nothing_stops_only_when_nothing_went_back_to_the_audit(self):
        # Review of #392 (ticket #387): a round that pushed nothing because the branch moved goes on.
        front = " ".join(self.SKILL.read_text().split("---")[1].split())
        self.assertIn("a round pushes nothing and sends nothing back to the audit", front)
        self.assertIn("If nothing was pushed or returned to audit", self.in_session())

    def test_in_session_a_merge_conflict_stops_the_run_whatever_is_open(self):
        # Review of #392: step 3 stopped at a conflict only when nothing kept the run going.
        text = self.in_session()
        self.assertIn("With the pull request in conflict with its base, stop with `merge conflict` after step 2", text)

    def test_in_session_retries_an_unreadable_source_comment_and_ends_partial(self):
        # Review of #392 (spec #383): missing provenance is retried at source, and unverified trust is partial.
        text = self.in_session()
        self.assertNotIn("is not trusted this round", text)
        self.assertIn("read it once more", text)
        reference = " ".join((SKILL_DIR / "references" / "audit-and-resolution.md").read_text().split())
        self.assertIn("## Source comments the run could not read", reference)
        self.assertIn("unreadable source", reference)

    def test_settings_list_every_setting_the_argument_hint_names(self):
        text = self.SKILL.read_text()
        hint = re.search(r"^argument-hint: (.*)$", text, re.MULTILINE).group(1)
        settings = text.split("## Settings", 1)[1].split("\n## ", 1)[0]
        for setting in re.findall(r"\[(\w+) ", hint):
            if setting == "resume":
                continue
            with self.subTest(setting=setting):
                self.assertRegex(settings, rf"(?m)^\| `{setting} <")

    def test_published_files_cite_no_issue_numbers(self):
        # Review of #392: issue numbers point at a user's own issues.
        files = [self.SKILL, *sorted((SKILL_DIR / "references").glob("*.md"))]
        for path in files:
            with self.subTest(path=path.name):
                self.assertIsNone(re.search(r"#\d{3}", path.read_text()))
        for path in files[1:]:
            with self.subTest(path=path.name):
                self.assertNotIn("closing comment", path.read_text())
        self.assertEqual(sum(path.read_text().count("## The run's result") for path in files), 1)

    def test_a_returning_fix_records_a_decision_rather_than_asking(self):
        # Review of #392: "asks a person" read as an approval gate; the run records a decision for a person.
        front = " ".join(self.SKILL.read_text().split("---")[1].split())
        self.assertIn("records a decision for a person", front)
        for path in (self.SKILL, ROOT / "README.md", ROOT / "GLOSSARY.md"):
            with self.subTest(path=path.name):
                self.assertNotRegex(" ".join(path.read_text().split()), r"(ask|asks|asking) a person")

    def test_in_session_handoff_carries_the_trusted_comments_own_text(self):
        # PR #301 review: the in-session handoff was built from the audit's wording.
        text = self.in_session()
        self.assertIn("never the audit's wording", text)
        self.assertIn("`gh api`", text)
        self.assertIn("check its author", text)
        self.assertIn("Start a separate fix agent with a fresh context", text)

    def test_readme_describes_the_loop_as_merged_for_spec_383(self):
        # Ticket #389: the README paragraph had fallen behind tickets #386-#389.
        text = " ".join((ROOT / "README.md").read_text().split())
        self.assertNotIn("when the session runs the rounds itself, as in Codex, it has no effect", text)
        self.assertNotIn("The run stops when nothing that keeps it going is open, when a round pushes nothing, "
                         "when a finding a round fixed comes back open", text)
        for phrase in ("summary comment", "`complete` or `partial`", "retries it once", "`merge conflict`",
                       "`CI missing`", "Refuted, with evidence", "audits the current head"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)
        adr = (ROOT / "docs" / "adr" / "0024-the-fix-loop-composes-the-published-review-skills.md").read_text()
        status = adr.split("\n\n")[1]
        for ticket in ("#384", "#385", "#386", "#387", "#388", "#389"):
            with self.subTest(ticket=ticket):
                self.assertIn(ticket, status)

    def test_resolution_case_gives_the_rule_for_an_outside_fix(self):
        # Review of #392: the case said an outside fix counts once CI on the audited head passed, but only the checks
        # that cover its code need to pass.
        cases = " ".join((SKILL_DIR / "tests" / "prompts.md").read_text().split())
        self.assertNotIn("- After each audit of a commit the run pushed, `review-resolve`", cases)
        self.assertIn("any other fix counts once the checks that cover its code passed", cases)

    def test_glossary_finding_id_covers_a_failing_check(self):
        # Review of #392: completion.md gives a failing check the id `check:<check name>`.
        glossary = " ".join((ROOT / "GLOSSARY.md").read_text().split())
        entry = glossary[glossary.index("**Finding id**"):glossary.index("**Assignment**")]
        self.assertIn("`check:<check name>`", entry)

    def test_adr_0024_numbers_its_decisions_once_and_matches_its_sections(self):
        # Review of #392: decisions restarted at 1 in three sections, and one section's options were not a heading.
        adr = (ROOT / "docs" / "adr" / "0024-the-fix-loop-composes-the-published-review-skills.md").read_text()
        numbers = [int(n) for n in re.findall(r"^(\d+)\. \*\*", adr, re.MULTILINE)]
        self.assertEqual(numbers, list(range(1, len(numbers) + 1)))
        self.assertNotIn("\nConsidered options:", adr)
        for ticket in ("#386", "#387", "#388", "#389"):
            with self.subTest(ticket=ticket):
                self.assertRegex(adr, rf"\n## [^\n]*\(ticket {ticket}\)\n")

    def test_readme_gives_the_command_for_both_hosts(self):
        text = (ROOT / "README.md").read_text()
        self.assertIn("/company-skills:review-fix-loop 456", text)
        self.assertIn("$review-fix-loop 456", text)


if __name__ == "__main__":
    unittest.main()
