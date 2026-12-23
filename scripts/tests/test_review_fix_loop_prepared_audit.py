"""review-fix-loop prepares the opening audit's inputs itself, so the audit agent makes no fetch or checkout."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / "plugins" / "company-skills" / "skills"


def round_step_1() -> str:
    text = (SKILLS / "review-fix-loop" / "SKILL.md").read_text(encoding="utf-8")
    start = text.index("1. Run `company-skills:review-audit`")
    return " ".join(text[start:text.index("\n2. ", start)].split())


class PreparedAuditInputsTest(unittest.TestCase):
    def setUp(self):
        self.step = round_step_1()

    def test_the_session_fetches_and_checks_out_before_the_audit_agent_starts(self):
        before = self.step.index("Before starting the audit agent")
        for phrase in ("read.py\" feedback <PR> --permissions", "checkout.py\" read <PR> --head <sha>",
                       "checkout.py\" merge-base <PR> --head <sha>"):
            with self.subTest(phrase=phrase):
                self.assertGreater(self.step.index(phrase), before)

    def test_the_checkout_is_pinned_to_the_snapshot_head(self):
        self.assertIn("where `<sha>` is the snapshot's `pr.headRefOid`", self.step)

    def test_the_session_records_the_checkout_it_made_and_hands_all_four_over(self):
        self.assertIn("record the checkout's creation result under [the worktree handoff](references/worktree-handoff.md)", self.step)
        self.assertIn("Pass the snapshot's `pr.url` as the pull request, and the snapshot file, the checkout path, the merge "
                      "base and the base commit to review-audit as its prepared inputs", self.step)

    def test_the_checkout_is_recorded_before_the_merge_base_can_fail(self):
        read = self.step.index("checkout.py\" read <PR> --head <sha>")
        record = self.step.index("record the checkout's creation result")
        merge_base = self.step.index("checkout.py\" merge-base <PR> --head <sha>")
        self.assertLess(read, record)
        self.assertLess(record, merge_base)
        self.assertIn("as soon as `read` returns", self.step)

    def test_a_failed_preparation_falls_back_to_the_audit_fetching_its_own(self):
        self.assertIn("If any preparation step fails, log it and start the audit without prepared inputs, requesting checkout retention", self.step)

    def test_a_moved_head_prepares_again(self):
        self.assertIn("If the audit stops because the head moved, prepare the inputs again at the new head", self.step)

    def test_any_other_prepared_input_stop_falls_back_to_the_audit_fetching_its_own(self):
        self.assertIn("If it stops on any other check of its prepared inputs, log the reason and start the audit again "
                      "without prepared inputs, requesting checkout retention under the worktree handoff", self.step)

    def test_review_audit_names_the_script_the_loop_relies_on(self):
        self.assertTrue((SKILLS / "review-audit" / "scripts" / "prepared_inputs.py").is_file())
        self.assertIn("references/prepared-inputs.md", (SKILLS / "review-audit" / "SKILL.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
