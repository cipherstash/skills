"""Check that review-pr's questions for a person reach the pull request once, as questions."""

import re
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2] / "plugins/company-skills/skills"


def read(path):
    """Return a guide's text with its lines joined, so a phrase that wraps still matches."""
    return re.sub(r"\s+", " ", (SKILLS / path).read_text(encoding="utf-8"))


def between(text, start, end):
    """Return the part of text after start and before end."""
    return text.split(start, 1)[1].split(end, 1)[0]


class QuestionsReachThePullRequestOnce(unittest.TestCase):
    def test_questions_are_matched_against_existing_feedback(self):
        review_pr = read("review-pr/SKILL.md")
        handoff = between(review_pr, "### 7. Cross-check", "then run `company-skills:review-cross-check`")
        self.assertIn("needs-decision", handoff)
        cross_check = read("review-cross-check/SKILL.md")
        matching = between(cross_check, "6. **Cross-check.**", "7. **Report.**")
        self.assertIn("question", matching)

    def test_report_says_questions_are_posted(self):
        report = (SKILLS / "review-pr/references/report.md").read_text(encoding="utf-8")
        postable = next(line for line in report.splitlines() if line.startswith("4. "))
        questions = next(line for line in report.splitlines() if line.startswith("5. "))
        self.assertIn("question", postable)
        self.assertNotIn("None of these is posted", questions)
        self.assertIn("report-only", questions)

    def test_review_post_has_a_question_kind(self):
        post = read("review-post/SKILL.md")
        lead = between(post, "4. **Draft.**", "Write the summary:")
        counts = between(post, "Write the summary:", "5. **Show.**")
        self.assertIn("question", lead)
        self.assertIn("question", counts)


if __name__ == "__main__":
    unittest.main()
