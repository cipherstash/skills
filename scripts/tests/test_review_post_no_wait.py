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

    def test_retry_rechecks_the_head_after_preparing_the_payload(self):
        retry = self.text[self.text.index("Retry once"):]
        self.assertIn("Immediately before the second POST, repeat step 1", retry)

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


class OtherReviewStopTest(unittest.TestCase):
    """The stop on another review that appears while posting sees every author, and runs after a first post too."""

    def setUp(self):
        self.posting = read(SKILL_DIR / "references/posting.md")

    def test_snapshot_records_every_authors_reviews(self):
        post = section(self.posting, "3. Post one review")
        snapshot = next(line for line in post.splitlines() if "reviews-before.txt" in line and "gh api" in line)
        self.assertNotIn("select(.user.login", snapshot)

    def test_retry_check_lists_every_authors_reviews(self):
        retry = section(self.posting, "4. Handle a rejection")
        listing = next(line for line in retry.splitlines() if line.startswith("gh api --paginate"))
        self.assertNotIn("select(.user.login", listing)

    def test_checks_for_another_review_before_the_replies(self):
        replies = flat(section(self.posting, "5. Post the replies"))
        self.assertIn("list the reviews again", replies)
        self.assertIn("any other review whose `id` is not in `reviews-before.txt`", replies)


class HostnamePlacementTest(unittest.TestCase):
    """`--hostname` goes after the endpoint, so the README's ask rules still match on a GitHub Enterprise host."""

    def test_posting_puts_hostname_after_the_endpoint(self):
        intro = flat(read(SKILL_DIR / "references/posting.md").split("\n## ", 1)[0])
        self.assertIn("at the end of the call, after the endpoint", intro)

    def test_skill_puts_hostname_after_the_endpoint(self):
        self.assertIn("at the end of the call, after the endpoint", flat(read(SKILL_DIR / "SKILL.md")))

    def test_readme_says_the_rules_rely_on_that_order(self):
        readme = flat(read(REPO / "README.md"))
        start = readme.index("`review-post` posts when invoked")
        paragraph = readme[start:readme.index("`review-audit` and `review-cross-check` require", start)]
        self.assertIn("`--method POST` straight after `gh api`", paragraph)


class StatedReviewedCommitTest(unittest.TestCase):
    def test_a_commit_stated_in_the_request_is_a_source(self):
        inputs = flat(section(read(SKILL_DIR / "SKILL.md"), "Inputs"))
        self.assertIn("the commit they name or the request states", inputs)

    def test_a_file_and_request_that_disagree_is_a_stop(self):
        inputs = flat(section(read(SKILL_DIR / "SKILL.md"), "Inputs"))
        self.assertIn("When they name different commits, stop and name both", inputs)


if __name__ == "__main__":
    unittest.main()
