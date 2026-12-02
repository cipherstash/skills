"""Tests that the shared text reads a review's yes only from the default branch (ticket #192).

A stacked pull request's base is the head of another unmerged pull request. If the yes in `AGENTS.md` or `CLAUDE.md`
were read at that base, the lower pull request could grant it to the one above. ADR 0002, GLOSSARY.md, and
CONTRIBUTING.md each say the base commit counts only where it meets the default branch.
"""

import unittest

from test_contributing_links import section
from test_skills_never_wait import ADR_0002, flat, glossary_entry, read

RULE = "unmerged pull request"
# Every short statement of the yes rule names the default branch, so a new review skill built from it does not read
# the yes at a stacked pull request's base.
SHORT_RULE = "`AGENTS.md` or `CLAUDE.md` at the base commit, read on the default branch"
SHORT_RULE_SITES = (
    "CONTRIBUTING.md",
    "README.md",
    "plugins/company-skills/skills/golang-review/tests/prompts.md",
    "plugins/company-skills/skills/golang-review/references/checks.md",
    ".claude/skills/building-language-skills/SKILL.md",
    ".claude/skills/building-language-skills/references/tickets.md",
    ".claude/skills/building-language-skills/references/gotchas.md",
)


class YesFromTheDefaultBranchTest(unittest.TestCase):
    def test_adr_0002_reads_the_yes_on_the_default_branch(self):
        text = flat(read(ADR_0002))
        self.assertIn("on the default branch", text)
        self.assertIn(RULE, text)

    def test_glossary_execution_surface_reads_the_yes_on_the_default_branch(self):
        self.assertIn("on the default branch", glossary_entry("Execution surface"))

    def test_contributing_language_rule_reads_the_yes_on_the_default_branch(self):
        text = flat(section(read("CONTRIBUTING.md"), "Language skills"))
        self.assertIn("on the default branch", text)
        self.assertIn(RULE, text)

    def test_every_short_statement_of_the_yes_names_the_default_branch(self):
        for path in SHORT_RULE_SITES:
            text = flat(read(path))
            with self.subTest(path=path):
                self.assertNotRegex(text, r"`CLAUDE\.md` at the base commit(?!, read on the default branch)")
                self.assertNotIn("from the request or the base commit", text)
            with self.subTest(path=path, present=True):
                if path != "plugins/company-skills/skills/golang-review/references/checks.md":
                    self.assertIn(SHORT_RULE, text)

    def test_checks_not_run_reason_names_the_default_branch(self):
        text = flat(read("plugins/company-skills/skills/golang-review/references/checks.md"))
        self.assertIn("there is no yes from the request or from " + SHORT_RULE, text)


if __name__ == "__main__":
    unittest.main()
