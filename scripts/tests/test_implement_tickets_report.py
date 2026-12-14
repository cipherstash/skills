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
    return re.search(r"^6\. \*\*Report\.\*\*.*?(?=^#)", reference(), re.M | re.S)[0]


def rows(text):
    return dict(tuple(cell.strip() for cell in line.strip("|").split("|"))
                for line in text.splitlines() if line.startswith("|"))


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
            ("`published` or `fallback`", "open a new log"),
            ("One artifact has the name", "Publish nothing"),
            ("Several artifacts have the name", "Publish nothing"),
            ("No artifact was found, and a complete fallback file exists", "Publish nothing"),
            ("A complete search found no artifact, and there is no fallback file", "publish under the same name"),
            ("The search could not run, failed or was incomplete, and there is no fallback file",
             "before publishing again"),
        ):
            self.assertIn(words, delivery.get(state, ""), state)

    def test_completed_fallback_delivery_starts_a_fresh_log(self):
        self.assertIn("Completed delivery needs no loss entry", section("Settings"))
        self.assert_in_order(report_step(), "fallback Markdown file’s absolute path", "save `fallback`")

    def test_report_holds_the_run_results_before_it_is_published(self):
        self.assert_in_order(report_step(), "Write the results into the report", "each ticket's outcome",
                             "fallback report path", "Name each directory under `.scratch/implement-tickets/`",
                             "merge instructions only when the read-back stack holds every planned PR",
                             "Publish the report")

    def test_reply_ends_with_the_status_and_report_link(self):
        self.assert_in_order(report_step(), "Publish the report", "supporting details first",
                             "End with run-report step 6's closing", "Write nothing after it")

    def test_plan_only_reply_gives_recovered_errors_without_a_log(self):
        settings, plan = section("Settings"), re.search(r"^1\. \*\*Plan\.\*\*.*", reference(), re.M)[0]
        for text in (settings, plan):
            self.assertRegex(text, r"each error .*recovered")
        self.assertIn("without opening a log or publishing a run report", settings)

    def test_behavior_cases_cover_delivery_and_render_as_one_list(self):
        cases = (SKILL / "tests/prompts.md").read_text(encoding="utf-8").split("## Expected behavior\n", 1)[1]
        self.assertNotIn("", cases.strip().splitlines())
        for phrase in ("interrupted after the report is published and before its link is saved",
                       "the search for an earlier report fails", "In plan mode, a GitHub read fails"):
            self.assertIn(phrase, cases)


if __name__ == "__main__":
    unittest.main()
