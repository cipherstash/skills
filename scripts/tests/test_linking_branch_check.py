"""A request to link a branch goes to the issue’s Development controls."""

from pathlib import Path
import unittest


REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / "plugins" / "company-skills" / "skills" / "linking-github-issues" / "SKILL.md"


class BranchCheckTest(unittest.TestCase):
    def test_reports_the_issue_control_for_linked_branches(self):
        text = SKILL.read_text(encoding="utf-8")
        self.assertIn("**Linked branch:** point to **Development** on the issue page", text)
        self.assertIn("Report which branch operation was requested", text)

if __name__ == "__main__":
    unittest.main()
