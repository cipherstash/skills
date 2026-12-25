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


BASE = "abcdef0123456789abcdef0123456789abcdef01"


def find(body, sha, comments=(), left_out=None):
    """Run review-pr's script on a pull request with one review, of this body, and these review comments."""
    review = {"id": 1, "html_url": "https://example.test/pull/7#pullrequestreview-1", "user": {"login": "bot"},
              "state": "COMMENTED", "commit_id": sha, "body": body}
    with tempfile.TemporaryDirectory() as scratch:
        path = Path(scratch) / "comments.json"
        path.write_text(json.dumps(list(comments)), encoding="utf-8")
        extra = [] if left_out is None else ["--left-out", left_out]
        run = subprocess.run([sys.executable, str(FIND), "--reviewed", sha, "--base", BASE, "--login", "bot", "--comments", str(path),
                              *extra],
                             input=json.dumps([review]), capture_output=True, text=True, check=True)
    return json.loads(run.stdout)


class InputsTest(unittest.TestCase):
    def setUp(self):
        inputs = flat(section(POST, "Inputs"))
        self.optional = inputs[inputs.index("- Optional, "):inputs.index("- The posting session's provenance")]

    def test_takes_the_skills_used_and_the_deviations_as_optional_inputs(self):
        for name in ("review's own sources", "skills used", "spec checked", "left out by request", "deviations"):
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

    def test_the_attestation_says_which_issues_were_checked_or_that_none_was(self):
        self.assertRegex(template(), r"(?m)^Reviewers: .*\nSpec: #12 \(linked\)$")
        self.assertIn("`Spec: no spec was checked (<reason>)`", self.steps)
        self.assertRegex(self.steps, r"`Spec:` line [^.]*\bwhenever the input gives the spec checked\b[^.]*"
                                     r"\bno findings\b[^.]*\bsummary-only attestation\b")

    def test_nothing_the_review_posts_names_a_private_repository(self):
        rule = re.search(r"[^.]*\banother repository only when that repository is public", self.steps)
        self.assertIsNotNone(rule)
        for text in ("inline comment", "reply", "summary", "`Spec:` line", "questions", "deviations"):
            with self.subTest(text=text):
                self.assertIn(text, rule.group(0))

    def test_the_visibility_check_calls_no_other_host(self):
        # A name in a finding can come from the pull request's body, and gh sends GH_ENTERPRISE_TOKEN to other hosts.
        draft = re.search(r"4\. \*\*Draft\.\*\*(.*?)Write each inline comment", self.steps).group(1)
        self.assertEqual(re.findall(r"--hostname (<[^>]*>)", draft), ["<host>"])
        self.assertRegex(draft, r"(?<=\. )A repository on another host counts as not public: never call that host\.")

    def attestation(self, sha):
        body = template().replace("<reviewed full sha>", sha).replace("<reviewed base full sha>", BASE)
        return re.sub(r"^Skills: .*$", "Skills: `review-pr`, `code-review`", body, flags=re.MULTILINE)

    def test_a_retry_finds_the_attestation_the_template_gives(self):
        sha = "0123456789abcdef0123456789abcdef01234567"
        self.assertTrue(find(self.attestation(sha), sha, left_out="security")["found"])

    def test_what_the_request_left_out_is_its_own_section_that_a_retry_reads(self):
        # A review narrowed with `only` covers its own request only, and its Deviations are its only gaps (#446).
        sha = "0123456789abcdef0123456789abcdef01234567"
        self.assertIn("**Left out by request (1):** not findings, and not deviations", template())
        self.assertEqual(find(self.attestation(sha), sha, left_out="security")["review"]["left_out"], ["security"])
        self.assertFalse(find(self.attestation(sha), sha)["found"], "a whole review's retry reuses a narrowed one")

    def test_a_retry_names_the_templates_reply_until_it_is_posted(self):
        sha = "0123456789abcdef0123456789abcdef01234567"
        body = self.attestation(sha)
        [unposted] = find(body, sha, left_out="security")["review"]["unposted_replies"]
        self.assertRegex(unposted, r"^reply 1 of 1: `src/db\.rs:10` .*#discussion_r\d+")
        footer = reply_footer().replace("<review URL>", "https://example.test/pull/7#pullrequestreview-1")
        thread = int(re.search(r"#discussion_r(\d+)", unposted).group(1))
        posted = {"user": {"login": "bot"}, "in_reply_to_id": thread, "body": f"**major** Also on retry.\n\n{footer}"}
        self.assertEqual(find(body, sha, [posted], left_out="security")["review"]["unposted_replies"], [])

    def test_the_review_does_not_claim_its_replies_posted(self):
        # The review posts first, so its text stays on the pull request when a reply fails (#446).
        in_reply = re.search(r"^\*\*In reply \(1\):\*\* (.*)$", template(), re.MULTILINE).group(1)
        self.assertNotIn("each posted", in_reply)
        self.assertRegex(in_reply, r"\bon the comment it adds to\b")
        self.assertRegex(in_reply, r"\bnot there did not post\b")

    def test_the_review_url_is_in_each_reply_before_anything_can_stop_the_replies(self):
        # A reply's body is kept when it fails, for a person to post. It must count for that review when they do.
        replies = flat(section(POSTING, "5. Post the replies"))
        self.assertLess(replies.index("`<review URL>`"), replies.index("list the reviews again"))


class ReplyRecoveryTest(unittest.TestCase):
    """A reply that did not post is kept for a person to post, and counts only from the posting account (#446)."""

    def test_each_reply_is_written_before_the_review_posts(self):
        payload = flat(section(POSTING, "2. Build the payload"))
        self.assertRegex(payload, r"reply-<n>\.md")
        self.assertRegex(payload, r"(?i)\bbefore posting the review\b")
        self.assertNotIn("Only after the review has posted, write", flat(POSTING))

    def test_every_stop_names_the_reply_files(self):
        self.assertTrue(any(re.search(r"\bevery stop\b[^.]*\breply\b[^.]*\bfiles?\b", sentence, re.IGNORECASE)
                            for sentence in re.split(r"(?<=\.) ", flat(POSTING))),
                        "a stop before the replies post reports only review.json, which holds no reply")

    def test_a_reply_file_without_the_review_url_never_counts_as_posted(self):
        sha = "0123456789abcdef0123456789abcdef01234567"
        body = SummaryTest.attestation(None, sha)
        [unposted] = find(body, sha, left_out="security")["review"]["unposted_replies"]
        thread = int(re.search(r"#discussion_r(\d+)", unposted).group(1))
        for url, counts in (("<review URL>", False), ("https://example.test/pull/7#pullrequestreview-1", True)):
            with self.subTest(url=url):
                reply = {"user": {"login": "bot"}, "in_reply_to_id": thread,
                         "body": f"**major** Also on retry.\n\n{reply_footer().replace('<review URL>', url)}"}
                left = find(body, sha, [reply], left_out="security")["review"]["unposted_replies"]
                self.assertEqual(left == [], counts)

    def test_a_stop_after_this_attempts_review_posted_fills_its_url_into_the_reply_files(self):
        # The stop on another new review can come after this attempt's review posted, before step 5 fills the URL in.
        rejection = flat(section(POSTING, "4. Handle a rejection"))
        stop = rejection[rejection.index("Any other new review"):rejection.index("Otherwise read the 422")]
        self.assertRegex(stop, r"`html_url`[^.]*`<review URL>`[^.]*reply files?|reply files?[^.]*`html_url`",
                         "the stop hands over reply files whose source line still reads <review URL>")

    def test_the_recovery_instructions_name_the_posting_account(self):
        replies = flat(section(POSTING, "5. Post the replies"))
        failed = replies[replies.index("A failed reply"):]
        self.assertRegex(failed, r"\bposting account\b")
        report = (SKILLS / "review-pr/references/report.md").read_text(encoding="utf-8")
        item = flat(re.search(r"^1\. .*$", report, re.MULTILINE).group(0))
        self.assertRegex(item, r"reply's body[^.]*\bposting (account|login)\b")


if __name__ == "__main__":
    unittest.main()
