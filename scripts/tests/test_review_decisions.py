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

    def test_a_posted_question_waits_until_a_trusted_answer(self):
        def rule(path, marker):
            text = (SKILLS / path).read_text()
            return next(p for p in text.split("\n\n") if marker in p)

        collate = rule("review-audit/references/collate.md", "needs-decision —")
        brief = rule("review-audit/references/verify-brief.md", "posted `needs-decision`")
        cases = rule("review-audit/tests/prompts.md", "needs-decision —")
        for name, paragraph, phrase in (
            ("collate keeps an unanswered question", collate, "Needs decision"),
            ("collate keeps it from a fixer", collate, "fixer"),
            ("collate judges a trusted answer", collate, "trusted person answers"),
            ("brief keeps an unanswered question", brief, "for a person"),
            ("brief judges a trusted answer", brief, "trusted person answers"),
            ("behaviour case for an answered question", cases, "answers"),
            ("collate leaves other answers to a person", collate, "resolving the question's thread"),
            ("brief leaves other answers to a person", brief, "resolving its thread"),
        ):
            with self.subTest(name=name):
                self.assertIn(phrase, paragraph)
        for name, paragraph in (("collate", collate), ("brief", brief), ("behaviour case", cases)):
            with self.subTest(name=f"{name} never refutes on an answer"):
                self.assertNotIn("citing the answer", paragraph)

    def test_a_question_without_a_thread_can_be_settled(self):
        # A question posted as a review body's summary bullet has no thread to
        # answer on or resolve, so it needs an exit of its own.
        def rule(path, marker):
            text = (SKILLS / path).read_text()
            return next(p for p in text.split("\n\n") if marker in p)

        adr = Path(__file__).resolve().parents[2] / "docs/adr/0033-post-review-questions.md"
        for name, paragraph in (
            ("collate", rule("review-audit/references/collate.md", "needs-decision —")),
            ("brief", rule("review-audit/references/verify-brief.md", "posted `needs-decision`")),
            ("behaviour case", rule("review-audit/tests/prompts.md", "needs-decision —")),
            ("ADR 0033", rule(str(adr), "resolves the question's thread")),
        ):
            with self.subTest(name=name):
                self.assertIn("no thread", paragraph)
                self.assertIn("conversation comment", paragraph)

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
