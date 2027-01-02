"""Check how the in-session path of implement-tickets delivers its run report (#436).

The session follows references/in-session.md, so a rule the text leaves out is a step the run never takes.
"""

import re
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "plugins/company-skills/skills/implement-tickets"


def reference():
    return (SKILL / "references/in-session.md").read_text(encoding="utf-8")


def section(heading):
    return reference().split(f"\n## {heading}\n", 1)[-1].split("\n## ", 1)[0]


def report_step():
    return re.search(r"^7\. \*\*Report\.\*\*.*?(?=^#)", reference(), re.M | re.S)[0]


def expected_behavior():
    return (SKILL / "tests/prompts.md").read_text(encoding="utf-8").split("## Expected behavior\n", 1)[1]


def behavior_cases():
    cases = expected_behavior()
    return [line for line in cases.splitlines() if line.startswith("- ")]


def rows(text):
    return dict(tuple(cell.strip() for cell in line.strip("|").split("|"))
                for line in text.splitlines() if line.startswith("|"))


def delivery_action(status):
    return next((action for states, action in rows(section("Report delivery")).items()
                 if f"`{status}`" in states), "")


class ReportDeliveryTests(unittest.TestCase):
    def assert_in_order(self, text, *phrases):
        positions = []
        for phrase in phrases:
            self.assertIn(phrase, text)
            positions.append(text.index(phrase))
        self.assertEqual(positions, sorted(positions), phrases)

    def test_report_identity_is_saved_before_the_log_opens_and_kept_when_it_is_lost(self):
        settings = section("Settings")
        self.assert_in_order(settings, "save a report name", "open a new log")
        self.assertIn("openssl rand -hex 4", settings)
        self.assertIn("open a new one with run-report step 1 under the saved report name", settings)
        self.assertIn("the report name", section("The progress file"))

    def test_publication_is_recorded_before_and_after_the_publish_call(self):
        self.assert_in_order(report_step(), "delivery status as `publishing`", "Publish the report",
                             "save `published`")

    def test_resume_reconciles_an_interrupted_publication(self):
        delivery = rows(section("Report delivery"))
        for state, words in (
            ("`pending`", "Nothing was published"),
            ("`publishing`", "Search"),
            ("One artifact has the name", "Publish nothing"),
            ("Several artifacts have the name", "Publish nothing"),
            ("No attributable artifact was found, and a partial fallback file exists beside the saved log", "rebuild the complete file"),
            ("No artifact was found, and a complete fallback file exists", "Publish nothing"),
            ("A complete search found no artifact, and there is no fallback file", "publish under the same name"),
            ("The search could not run, failed or was incomplete, and there is no fallback file",
             "Publish nothing"),
            ("`fallback pending`", "Hand over its absolute path"),
        ):
            self.assertIn(words, delivery.get(state, ""), state)

    def test_completed_fallback_delivery_starts_a_fresh_log(self):
        self.assertIn("delivered as a fallback Markdown file", section("Settings"))
        self.assertRegex(section("Settings"), r"Completed delivery[^.]*need[s]? no loss entry")
        self.assert_in_order(report_step(), "fallback Markdown file’s absolute path", "save `fallback`")

    def test_report_holds_the_run_results_before_it_is_published(self):
        self.assert_in_order(report_step(), "Write the results into the report", "each ticket's outcome",
                             "fallback report path", "Name each directory under `.scratch/implement-tickets/`",
                             "merge instructions only when the read-back stack holds every planned PR",
                             "Publish the report")

    def test_non_ticket_pr_results_survive_interrupted_fallback_delivery(self):
        outputs = report_step().split("\n   2. ", 1)[1].split("\n   3. ", 1)[0]
        self.assertIn("[The result](../SKILL.md#the-result)", outputs)
        self.assertIn("feature PR and existing stack members", outputs)
        contract = (SKILL / "SKILL.md").read_text().split("## The result", 1)[1]
        for field in ("exact head", "commit its review covered", "CI on that head",
                      "acceptance criteria not met", "findings that need a person"):
            self.assertIn(field, contract)
        self.assertIn("Outputs from item 2", report_step().split("\n   5. ", 1)[1])
        delivery = section("Report delivery")
        self.assertIn("Reconcile the Outputs for every PR under Report item 2", delivery)
        pending = rows(delivery)["`fallback pending`"]
        self.assert_in_order(pending, "saved path", "regenerate the complete report", "Hand over")

    def test_reply_ends_with_the_status_and_report_link(self):
        self.assert_in_order(report_step(), "Publish the report", "supporting details first",
                             "end with the status", "Write nothing after it")

    def test_completed_delivery_recovers_closure_before_opening_a_successor_log(self):
        for status in ("published", "fallback", "delivery failed"):
            with self.subTest(status=status):
                self.assert_in_order(delivery_action(status), "Check `closed`",
                                     "If the reply is visible, record `closed`",
                                     "If neither establishes closure, give the missing closing reply as Report item 6 directs",
                                     "stop unless the person explicitly requested a new run",
                                     "Compaction alone never starts a successor",
                                     "open a new log and retain the predecessor")

    def test_published_closing_uses_the_saved_link(self):
        report = report_step()
        self.assert_in_order(report, "save `published` with that link", "end with the status",
                             "the report link or the verified fallback file’s absolute path")

    def test_resume_rechecks_the_saved_fallback_before_reusing_it(self):
        self.assert_in_order(delivery_action("fallback"), "verify its privacy before reusing the path",
                             "Recover a failed verification through the local-file procedure",
                             "Check `closed`")

    def test_terminal_failure_keeps_redacted_errors_and_closes_with_the_inline_report(self):
        report = report_step()
        fallback = report.split("\n   5. ", 1)[1].split("\n   6. ", 1)[0]
        self.assert_in_order(fallback, "If every supported delivery method fails",
                             "save `delivery failed`", "redacted errors", "updated status and counts",
                             "no active delivery path")
        self.assert_in_order(report.split("\n   6. ", 1)[1], "When delivery failed",
                             "status, counts, redacted errors and complete redacted report inline")
        self.assertIn("reconstruct the inline report from the reconciled log and saved errors without retrying delivery",
                      delivery_action("delivery failed"))
        self.assertRegex(section("Settings"), r"recorded terminal delivery failure need no loss entry")

    def test_behavior_case_covers_interruption_before_the_terminal_failure_reply(self):
        self.assertTrue(any(all(phrase in case for phrase in (
            "after saving `delivery failed` and before the closing reply",
            "complete redacted report and error inline",
            "status `FAILED` and one blocking delivery problem",
            "no unverified path", "no further delivery attempt", "record closure after the reply",
        )) for case in behavior_cases()))

    def test_behavior_cases_cover_compaction_between_publication_and_the_closing_message(self):
        self.assertTrue([case for case in behavior_cases()
                         if "compact" in case and re.search(r"closing (message|reply)", case)
                         and re.search(r"publishes (no second report|nothing)", case)])

    def test_merge_instructions_cover_every_kind_of_line(self):
        outputs = next(line for line in report_step().splitlines() if "read-back stack holds every planned PR" in line)
        for line_kind, pattern in (
            ("complete stack", r"merge instructions only when the read-back stack holds every planned PR"),
            ("one verified PR", r"(one|single)\b[^.]*\bPR\b[^.]*\bReady\b[^.]*\bmerge"),
            ("incomplete or unverified line", r"hold the merge"),
        ):
            with self.subTest(line_kind):
                self.assertRegex(outputs, pattern)

    def test_behavior_cases_cover_the_merge_instructions_of_a_one_pr_run(self):
        self.assertTrue([case for case in behavior_cases()
                         if re.search(r"\b(one|single) (verified )?PR\b", case)
                         and "published report" in case and re.search(r"\bReady\b", case)])

    def test_adopted_worktree_rules_fit_the_report_delivery_steps(self):
        step = report_step()
        outputs = step.split("\n   2. ", 1)[1].split("\n   3. ", 1)[0]
        reply = step.split("\n   6. ", 1)[1]
        with self.subTest("section"):
            self.assertIn("\n## Adopting a worktree\n", reference())
        with self.subTest("report's Outputs"):
            self.assertIn("adopted worktree", outputs)
        with self.subTest("reply"):
            self.assertIn("adopted worktree", reply)
        with self.subTest("report name held until the progress file can be written"):
            self.assertRegex(section("Settings"), r"report name[^.]*\badopts?\b|\badopt(s|ed)?\b[^.]*report name")

    def test_failed_publication_in_the_live_run_ends_at_the_fallback(self):
        report = report_step()
        publish = report.split("\n   4. ", 1)[1].split("\n   5. ", 1)[0]
        self.assertRegex(publish, r"at most (one|once)\b")
        no_match = re.search(r"If [^.]*?(?:no match|no artifact)[^.]*\.", publish)
        self.assertIsNotNone(no_match, "missing live no-match instruction")
        self.assertRegex(no_match[0], r"fallback[^.]*(without another|without a second) publish")
        self.assertRegex(report, r"tool is (unavailable|not available|missing)[^.]*\bfallback\b")

    def test_finished_run_records_that_its_closing_reply_was_given(self):
        self.assertRegex(report_step().split("\n   6. ", 1)[1], r"(?i)(save|record|mark)[^.]*closed")
        self.assertIn("Otherwise establish closure from that reply on resume.",
                      report_step().split("\n   6. ", 1)[1])

    def test_legacy_build_can_resume_on_evidence_publication_was_impossible(self):
        legacy = section("Report delivery").split("A `pending` entry", 1)[1].split("\n\n", 1)[0]
        self.assertRegex(legacy, r"(?i)(unavailable|lacked|no Artifact tool|could not publish|before (the )?Report)")
        self.assertIn("saved log", legacy)
        self.assertRegex(legacy, r"(?i)(unknown|uncertain|cannot establish|cannot tell)[^.]*((previous|original|earlier) host|publish|attempt)|(previous|original|earlier) host[^.]*(unknown|uncertain)")

    def test_legacy_log_and_recovered_report_share_a_name(self):
        legacy = section("Report delivery").split("After a complete search", 1)[1].split("\n", 1)[0]
        self.assertRegex(legacy, r"(?i)(log.s run name|run name (from|in) (its|the|that) (saved )?log|record the (new name|rename))")

    def test_live_publish_error_keeps_the_discovered_snapshot(self):
        publish = report_step().split("\n   4. ", 1)[1].split("\n   5. ", 1)[0]
        self.assertIn("earlier snapshot", publish)
        self.assertRegex(publish, r"(?i)(local report|fallback)")

    def test_fallback_closing_gives_the_absolute_path(self):
        closing = report_step().split("\n   6. ", 1)[1]
        self.assertRegex(closing, r"absolute (fallback )?path|fallback (file.s )?absolute path")
        self.assertNotIn("the error and the full report", closing)

    def test_rollover_clears_the_previous_log_before_opening_another(self):
        rollover = section("Settings").split("- For a fresh run", 1)[1].split("\n", 1)[0]
        before_open = rollover.split("open a new log", 1)[0]
        for field in ("start time", "counts", "completion"):
            with self.subTest(field=field):
                self.assertIn(field, before_open)

    def test_unknown_completion_names_what_allows_work_to_resume(self):
        recovery = section("Report delivery").split("If the evidence cannot settle this", 1)[1].split("\n", 1)[0]
        self.assertRegex(recovery, r"(?i)(resume|continue|go on|stopped early)")

    def test_progress_file_retains_state_needed_at_delivery_and_rollover(self):
        inventory = section("The progress file")
        for field in ("predecessor", "stopped early", "run status", "problem counts"):
            with self.subTest(field=field):
                self.assertIn(field, inventory)

    def test_behavior_cases_cover_delivery_and_render_as_one_list(self):
        cases = expected_behavior()
        main_list = cases.split("\n### ", 1)[0]
        self.assertNotIn("", main_list.strip().splitlines())
        for phrase in ("interrupted after the report is published and before its link is saved",
                       "the search for an earlier report fails"):
            self.assertIn(phrase, cases)


if __name__ == "__main__":
    unittest.main()
