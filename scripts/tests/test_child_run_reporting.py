"""Check the published reporting instructions at the child-run handoffs."""

import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2] / "plugins/company-skills/skills"


class ChildRunReportingTests(unittest.TestCase):
    def skill(self, name, path="SKILL.md"):
        return (SKILLS / name / path).read_text(encoding="utf-8")

    def test_reconciliation_requires_explicit_run_attribution(self):
        report = self.skill("run-report")
        self.assertIn("positive attribution to this run", report)
        self.assertIn("session ID and time overlap do not establish ownership", report)

    def test_attempt_identity_survives_preflight_stop_and_compaction(self):
        tickets = self.skill("implement-tickets", "references/in-session.md")
        self.assertIn("Save the child attempt before dispatch", tickets)
        self.assertIn("before a child scratch directory exists", tickets)
        self.assertIn("pass the original run ID", tickets)

    def test_parent_verifies_child_reports_and_counts_partial_work(self):
        tickets = self.skill("implement-tickets", "references/in-session.md")
        self.assertIn("Read the contents of every linked child report", tickets)
        self.assertIn("unreadable or unattributable report in **Unverified**", tickets)
        self.assertIn("partial or blocked PR", tickets)
        self.assertIn("unless the parent run as a whole is `FAILED`", tickets)
