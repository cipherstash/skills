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

    def test_direct_audit_handoff_excludes_paused_unresolved_findings(self):
        for skill, instruction in (
            ("review-audit", "Name review-fix for Unresolved entries without a pending decision"),
            ("review-fix", "take its **Unresolved** entries without a pending decision as findings"),
            ("review-resolve", "Name review-fix as the next step only for Unresolved entries without a pending decision"),
        ):
            with self.subTest(skill=skill):
                entrypoint = SKILLS / skill / "SKILL.md"
                report = guide(skill, "sections") if skill == "review-audit" else entrypoint.read_text(encoding="utf-8")
                self.assertIn(instruction, report)

    def test_disputed_addressed_verdict_uses_independent_check(self):
        verdicts = guide("review-audit", "check-verdicts")
        self.assertIn("Treat any gap as a disputed technical conclusion", verdicts)
        self.assertNotIn("mark the entry `needs-decision`", verdicts)

    def test_loop_reports_both_facts_and_holds_dispatch_until_reopened(self):
        recovery = guide("review-fix-loop", "recovery-and-summary")
        self.assertIn("unresolved with a pending decision", recovery)
        self.assertIn("exclude it from automatic fix dispatch", recovery)
        self.assertIn("reassess under the same id", recovery)
        self.assertIn("Report the event that reopened it", recovery)
