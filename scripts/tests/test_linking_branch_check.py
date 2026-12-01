"""Tests that linking-github-issues reads a missing branch from GitHub's real error text (PR 239 review).

GitHub's branches endpoint answers a missing branch with "Branch not found", so gh prints
`gh: Branch not found (HTTP 404)`. A skill that names "Not Found (HTTP 404)" as the text to match leads an agent to
read a free name as a failed check.
"""

from pathlib import Path
import re
import unittest


REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / "plugins" / "company-skills" / "skills" / "linking-github-issues" / "SKILL.md"


class BranchCheckTest(unittest.TestCase):
    def setUp(self):
        text = re.sub(r"\s+", " ", SKILL.read_text(encoding="utf-8"))
        self.rule = re.search(r"\*\*Checking for a branch\.\*\*(.+?)(?= - \*\*|$)", text).group(1)

    def test_does_not_name_the_wrong_error_text(self):
        self.assertNotIn("ends `Not Found (HTTP 404)`", self.rule)

    def test_quotes_the_text_gh_prints_for_a_missing_branch(self):
        self.assertIn("Branch not found (HTTP 404)", self.rule)
        self.assertIn("ends `(HTTP 404)`", self.rule)


if __name__ == "__main__":
    unittest.main()
