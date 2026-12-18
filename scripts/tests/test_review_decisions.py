"""Check the public guides a verifier receives without the coordinator's context."""

import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2] / "plugins/company-skills/skills"


class ReviewDecisions(unittest.TestCase):
    def test_verifiers_check_coverage_without_a_production_trigger(self):
        for name in ("review-audit", "review-pr", "review-cross-check"):
            with self.subTest(name=name):
                brief = next((SKILLS / name / "references").glob("verif*-brief.md")).read_text()
                self.assertIn("test gap", brief)
                self.assertIn("already asserts", brief)
                self.assertIn("n/a", brief)

    def test_questions_survive_posting_and_audit(self):
        for path in ("review-pr/SKILL.md", "review-audit/references/collate.md"):
            self.assertIn("needs-decision —", (SKILLS / path).read_text())

    def test_gap_fix_can_pass_without_a_production_change(self):
        brief = (SKILLS / "review-fix/references/delegate-brief.md").read_text()
        self.assertIn("may pass at once", brief)
        assignment, rules = brief.split("## Rules")
        heuristic, report = rules.split("7. **Table tests")[1].split("## Return format")
        self.assertIn("missing assertion", assignment)
        self.assertIn("behavioural regression", heuristic)
        self.assertIn("passing result", report)
        guide = (SKILLS / "review-fix/SKILL.md").read_text()
        self.assertIn("missing assertion", guide.split("4. **Delegate.**")[1])
