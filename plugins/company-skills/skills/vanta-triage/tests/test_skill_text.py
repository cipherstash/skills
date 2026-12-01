"""Tests that SKILL.md's filter rule counts a repo or image that only open Linear issues name (spec #193 AC1).

Run: python3 -m unittest discover -s tests -p 'test_skill_text.py' (from the skill directory)."""

from pathlib import Path
import re
import unittest

SKILL = Path(__file__).resolve().parent.parent
TEXT = re.sub(r"\s+", " ", (SKILL / "SKILL.md").read_text(encoding="utf-8"))
PROMPTS = re.sub(r"\s+", " ", (SKILL / "tests" / "prompts.md").read_text(encoding="utf-8"))


class FilterResolutionTest(unittest.TestCase):
    def test_filter_is_resolved_after_the_plan_against_findings_config_and_issues(self):
        # A repo Vanta no longer reports can still have open [Vanta] issues to resolve. Judging the filter against
        # the findings and the config alone would turn that filtered run into an unfiltered dry run.
        self.assertIn(
            "After step 3, a repo or image filter that matches no repo or image in the findings, the config, the "
            "plan's groups, or the open `[Vanta]` issue titles makes the run a dry run with no filter.",
            TEXT,
        )
        self.assertNotIn("matches no repo or image in the findings or the config", TEXT)

    def test_has_a_behaviour_case_for_a_repo_with_open_issues_but_no_findings(self):
        self.assertIn(
            '"Sync Vanta with Linear for stack only" after every stack finding has cleared in Vanta, while open '
            "`[Vanta]` issues for stack remain",
            PROMPTS,
        )


if __name__ == "__main__":
    unittest.main()
