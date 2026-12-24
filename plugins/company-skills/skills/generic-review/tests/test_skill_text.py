"""Checks that generic-review tells its reviewer to report untested behavior."""

import re
import unittest
from pathlib import Path

SKILL = (Path(__file__).resolve().parents[1] / "SKILL.md").read_text(encoding="utf-8")


def section(heading):
    match = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", SKILL, re.M | re.S)
    assert match, f"SKILL.md has no section {heading!r}"
    return match.group(1)


class TestGapFindingTest(unittest.TestCase):
    # Issue 535: languages without a specialist get their test-gap review here.
    def test_the_review_reports_untested_behavior(self):
        self.assertIn(
            "whose plausible regression no test would catch. A test that runs the code without asserting that behavior does not cover it.",
            section("Review the scope"),
        )

    def test_another_input_for_an_asserted_behavior_is_not_a_gap(self):
        self.assertIn(
            "another input or argument combination for a behavior some test already asserts",
            section("Review the scope"),
        )

    def test_the_finding_contract_accepts_a_test_gap(self):
        contract = section("Finding contract")
        self.assertIn("or, for a **test gap**, the plausible regression", contract)
        self.assertIn("Without one of these, it is not a finding.", contract)


if __name__ == "__main__":
    unittest.main()
