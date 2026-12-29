"""Contract checks for the audit and fix-loop reporting seams."""

import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]


def guide(skill, name):
    return (SKILLS / skill / "references" / f"{name}.md").read_text(encoding="utf-8")


class PendingFindingsTests(unittest.TestCase):
    def test_audit_counts_confirmed_limitation_once_and_keeps_question(self):
        sections = guide("review-audit", "sections")
        self.assertIn("Count it once as unresolved", sections)
        self.assertIn("question without a confirmed defect", sections)

    def test_coordinator_disagreement_requires_independent_evidence(self):
        verdicts = guide("review-audit", "check-verdicts")
        self.assertIn("record both assessments", verdicts)
        self.assertIn("independent evidence check before changing", verdicts)

    def test_loop_reports_both_facts_and_holds_dispatch_until_reopened(self):
        recovery = guide("review-fix-loop", "recovery-and-summary")
        self.assertIn("unresolved with a pending decision", recovery)
        self.assertIn("exclude it from automatic fix dispatch", recovery)
        self.assertIn("reassess under the same id", recovery)
        self.assertIn("Report the event that reopened it", recovery)
