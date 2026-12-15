"""Tests that review-post takes what review-pr hands it apart from the findings, and prints it where a retry looks.

review-pr finds its earlier review by the attestation's `Skills:` line. review-post once built that line only from the
findings' sources, so a run whose findings all came from another skill never named review-pr, and a retry posted twice.
It also had no place for review-pr's deviations other than the findings, which made the Findings count too high.

review-post posts its replies after the review, so a later run of review-pr can only learn that one is missing by
comparing the replies the review lists with those on the pull request.
"""

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

from test_contributing_links import section


REPO = Path(__file__).resolve().parents[2]
SKILLS = REPO / "plugins/company-skills/skills"
POST = (SKILLS / "review-post/SKILL.md").read_text(encoding="utf-8")
POSTING = (SKILLS / "review-post/references/posting.md").read_text(encoding="utf-8")
FIND = SKILLS / "using-github/scripts/find_attestation.py"


def flat(text):
    """Join a Markdown text's lines, so a phrase that wraps still matches."""
    return re.sub(r"\s+", " ", text)


def template():
    """Return review-post's summary template, without its indentation."""
    block = re.search(r"^   ```markdown\n(   ## Review attestation\n.*?)^   ```$", POST, re.MULTILINE | re.DOTALL)
    return re.sub(r"^   ", "", block.group(1), flags=re.MULTILINE)


def reply_footer():
    """Return the source line review-post's SKILL.md gives a reply."""
    return re.search(r"^   (<sub>Source: .* reply .*</sub>)$", POST, re.MULTILINE).group(1)


def find(body, sha, comments=()):
    """Run review-pr's script on a pull request with one review, of this body, and these review comments."""
    review = {"id": 1, "html_url": "https://example.test/pull/7#pullrequestreview-1", "user": {"login": "bot"},
              "state": "COMMENTED", "commit_id": sha, "body": body}
    with tempfile.TemporaryDirectory() as scratch:
        path = Path(scratch) / "comments.json"
        path.write_text(json.dumps(list(comments)), encoding="utf-8")
        run = subprocess.run([sys.executable, str(FIND), "--reviewed", sha, "--login", "bot", "--comments", str(path)],
                             input=json.dumps([review]), capture_output=True, text=True, check=True)
    return json.loads(run.stdout)


class InputsTest(unittest.TestCase):
    def setUp(self):
        inputs = flat(section(POST, "Inputs"))
        self.optional = inputs[inputs.index("- Optional, "):inputs.index("- The posting session's provenance")]

    def test_takes_the_skills_used_and_the_deviations_as_optional_inputs(self):
        for name in ("review's own sources", "skills used", "deviations"):
            with self.subTest(name=name):
                self.assertIn(f"- the **{name}**:", self.optional)

    def test_a_deviation_can_be_an_area_the_review_did_not_cover(self):
        self.assertRegex(self.optional, r"the \*\*deviations\*\*:[^.]*\barea\b[^.]*\bnot cover in full\b")


class SummaryTest(unittest.TestCase):
    def setUp(self):
        self.steps = flat(section(POST, "Steps"))

    def test_the_skills_line_starts_with_the_skills_used(self):
        self.assertRegex(self.steps, r"\*\*Skills\*\* lists the skills used input first, in its order and spelling")

    def test_deviations_are_outside_the_findings_count(self):
        self.assertRegex(self.steps, r"A deviation is never a ledger entry")
        self.assertIn("**Deviations (1):** not findings", template())

    def attestation(self, sha):
        body = template().replace("<reviewed short sha>", sha[:7])
        return re.sub(r"^Skills: .*$", "Skills: `review-pr`, `code-review`", body, flags=re.MULTILINE)

    def test_a_retry_finds_the_attestation_the_template_gives(self):
        sha = "0123456789abcdef0123456789abcdef01234567"
        self.assertTrue(find(self.attestation(sha), sha)["found"])

    def test_a_retry_names_the_templates_reply_until_it_is_posted(self):
        sha = "0123456789abcdef0123456789abcdef01234567"
        body = self.attestation(sha)
        [unposted] = find(body, sha)["review"]["unposted_replies"]
        self.assertRegex(unposted, r"^reply 1 of 1: `src/db\.rs:10` .*#discussion_r\d+")
        footer = reply_footer().replace("<review URL>", "https://example.test/pull/7#pullrequestreview-1")
        posted = {"user": {"login": "bot"}, "body": f"**major** Also on retry.\n\n{footer}"}
        self.assertEqual(find(body, sha, [posted])["review"]["unposted_replies"], [])

    def test_the_review_url_is_in_each_reply_before_anything_can_stop_the_replies(self):
        # A reply's body is kept when it fails, for a person to post. It must count for that review when they do.
        replies = flat(section(POSTING, "5. Post the replies"))
        self.assertLess(replies.index("`<review URL>`"), replies.index("list the reviews again"))


if __name__ == "__main__":
    unittest.main()
