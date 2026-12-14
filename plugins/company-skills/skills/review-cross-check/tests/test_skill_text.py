"""Tests that SKILL.md keeps a caller's agent limit, so review-pr's cross-check stays inside its caller's budget.

Run: python3 -m unittest discover -s <skill>/tests
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

SKILL = (Path(__file__).resolve().parents[1] / "SKILL.md").read_text(encoding="utf-8")


class AgentLimitTest(unittest.TestCase):
    def setUp(self):
        verify = re.search(r"^5\. \*\*Verify\.\*\*.*?(?=^6\. )", SKILL, re.MULTILINE | re.DOTALL)
        self.verify = re.sub(r"\s+", " ", verify.group(0))

    def test_never_runs_more_delegates_than_the_caller_allows(self):
        self.assertRegex(self.verify, r"When the request names an agent limit[^.]* never more than that many delegates")

    def test_a_limit_of_zero_starts_no_delegate(self):
        self.assertRegex(self.verify, r"A limit of 0 starts no delegate")


if __name__ == "__main__":
    unittest.main()
