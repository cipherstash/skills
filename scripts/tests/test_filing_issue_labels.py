"""Tests for the labels that filing-github-issues puts on a new issue (issue #440).

A new issue gets only the labels that the request names. A label on a related issue can record a triage decision, such
as `ready-for-agent`, that no maintainer has made about the new one.
"""

import re
import unittest

from test_github_write_route import SKILLS, flat, read
from test_skills_stop_and_report import cases


SKILL = "filing-github-issues"


class FilingIssueLabelsTest(unittest.TestCase):
    def assert_a_case_says(self, pattern):
        expected = cases(SKILL, "Expected behavior")
        self.assertTrue(any(re.search(pattern, item) for item in expected), f"no behavior case matches {pattern!r}")

    def test_a_related_issues_triage_label_is_not_copied(self):
        self.assert_a_case_says(r"related issue has `ready-for-agent`.*new issue does not get it")
        text = flat(read(SKILLS / SKILL / "SKILL.md"))
        self.assertRegex(text, r"Apply only the labels that the request names")
        self.assertRegex(text, r"Never copy a label from another issue")
        self.assertNotRegex(text, r"read them off the issues")

    def test_a_request_that_names_no_labels_files_the_issue_without_any(self):
        self.assert_a_case_says(r"names no labels.*filed without any.*report says that it has no labels")
        text = flat(read(SKILLS / SKILL / "SKILL.md"))
        self.assertRegex(text, r"When the request names no labels, use none")
        report = text.split("## Report", 1)[1].split("## Boundaries", 1)[0]
        self.assertRegex(report, r"When the request named no labels, say that the issue has none")

    def test_a_named_label_that_does_not_exist_is_reported(self):
        self.assert_a_case_says(r"404 when the skill confirms a label.*goes on, and the report names it")
        text = flat(read(SKILLS / SKILL / "SKILL.md"))
        self.assertRegex(text, r"Confirm one label: [^*]*?leave it out, go on, and say so in the report")

    def test_the_list_of_labels_is_not_a_list_to_choose_from(self):
        text = flat(read(SKILLS / SKILL / "SKILL.md"))
        self.assertRegex(text, r"- Read the labels, never to choose one for a new issue: ")


if __name__ == "__main__":
    unittest.main()
