"""Tests that review-post's text keeps the stops and retries an unattended run needs (ticket #50).

review-post posts without waiting for a person, so its text must say what a run does on a transient failure, on a
handoff file it cannot use, and how a team that wants a yes before each post gates it in Claude Code.
"""

from pathlib import Path
import re
import unittest

from test_contributing_links import section


REPO = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO / "plugins/company-skills/skills/review-post"


def flat(text):
    """Join a Markdown text's lines, so a phrase that wraps still matches."""
    return re.sub(r"\s+", " ", text)


def read(path):
    return path.read_text(encoding="utf-8")


class RetryTest(unittest.TestCase):
    def setUp(self):
        self.text = flat(section(read(SKILL_DIR / "references/posting.md"), "4. Handle a rejection"))

    def test_retries_once_after_a_timeout_or_5xx_that_posted_nothing(self):
        self.assertIn("after a timeout or 5xx when the check found no posted review", self.text)

    def test_does_not_limit_the_retry_to_moved_comments(self):
        self.assertNotIn("only after moving comments", self.text)


class HandoffFileTest(unittest.TestCase):
    def test_an_unusable_handoff_file_is_a_stop_that_names_it(self):
        inputs = flat(section(read(SKILL_DIR / "SKILL.md"), "Inputs"))
        self.assertIn("A handoff file the request names that cannot be read, or holds none of these shapes, is a stop "
                      "that names the file", inputs)
        self.assertIn("never treat it as no findings", inputs)

    def test_behavior_cases_cover_an_unusable_handoff_file(self):
        cases = flat(read(SKILL_DIR / "tests/prompts.md"))
        self.assertIn("the file is missing, empty, or holds none of the findings shapes", cases)


class ReadmeApprovalRuleTest(unittest.TestCase):
    def test_names_the_commands_an_ask_rule_must_match(self):
        readme = flat(read(REPO / "README.md"))
        start = readme.index("`review-post` posts when invoked")
        paragraph = readme[start:readme.index("`review-audit` and `review-cross-check` require", start)]
        self.assertIn("Bash(gh api --method POST repos/*/pulls/*/reviews*)", paragraph)
        self.assertIn("Bash(gh api --method POST repos/*/pulls/*/comments/*/replies*)", paragraph)


if __name__ == "__main__":
    unittest.main()
