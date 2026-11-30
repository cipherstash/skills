"""Tests that the shared text reads a review's yes only from the default branch (ticket #192).

A stacked pull request's base is the head of another unmerged pull request. If the yes in `AGENTS.md` or `CLAUDE.md`
were read at that base, the lower pull request could grant it to the one above. ADR 0002, GLOSSARY.md, and
CONTRIBUTING.md each say the base commit counts only where it meets the default branch.
"""

import unittest

from test_contributing_links import section
from test_skills_never_wait import ADR_0002, CONTRIBUTING, flat, glossary_entry, read

RULE = "unmerged pull request"


class YesFromTheDefaultBranchTest(unittest.TestCase):
    def test_adr_0002_reads_the_yes_on_the_default_branch(self):
        text = flat(read(ADR_0002))
        self.assertIn("on the default branch", text)
        self.assertIn(RULE, text)

    def test_glossary_execution_surface_reads_the_yes_on_the_default_branch(self):
        self.assertIn("on the default branch", glossary_entry("Execution surface"))

    def test_contributing_language_rule_reads_the_yes_on_the_default_branch(self):
        text = flat(section(CONTRIBUTING.read_text(encoding="utf-8"), "Language skills"))
        self.assertIn("on the default branch", text)
        self.assertIn(RULE, text)


if __name__ == "__main__":
    unittest.main()
