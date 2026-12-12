"""Tests for scripts/find_attestation.py, which finds review-pr's own earlier review of the pinned commit.

Run: python3 -m unittest discover -s <skill>/tests
"""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "find_attestation.py"

PINNED = "3780aa5c0ffee1234567890abcdef0123456789a"
OTHER = "20ba20e00000000000000000000000000000beef"


def attestation(reviewed: str = PINNED[:7], skills: str = "`review-pr`, `golang-review`", extra: str = "") -> str:
    return (
        "## Review attestation\n\n"
        f"Reviewed `{reviewed}` · posted from Claude Code · `claude-opus-5-5` · effort medium\n"
        "Sources: code-review · claude-opus-5-5\n"
        f"Skills: {skills}\n\n"
        f"{extra}"
        "No findings.\n"
    )


def review(id_: int, login: str = "cipherstash-agent", body: str | None = None, state: str = "COMMENTED",
           commit: str = PINNED) -> dict:
    return {
        "id": id_,
        "user": {"login": login},
        "html_url": f"https://github.com/o/r/pull/7#pullrequestreview-{id_}",
        "commit_id": commit,
        "state": state,
        "body": attestation() if body is None else body,
    }


def run(stdin: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], input=stdin, capture_output=True, text=True)


def find(reviews, reviewed: str = PINNED, login: str = "cipherstash-agent") -> dict:
    out = run(json.dumps(reviews), "--reviewed", reviewed, "--login", login)
    if out.returncode != 0:
        raise AssertionError(out.stderr)
    return json.loads(out.stdout)


class FindsItsOwnReview(unittest.TestCase):
    def test_finds_the_posting_accounts_attestation_naming_the_pinned_commit(self):
        result = find([review(11)])
        self.assertTrue(result["found"])
        self.assertEqual(result["review"]["html_url"], "https://github.com/o/r/pull/7#pullrequestreview-11")
        self.assertEqual(result["review"]["login"], "cipherstash-agent")
        self.assertEqual(result["review"]["reviewed"], PINNED)

    def test_finds_a_summary_only_attestation_anchored_to_a_later_head(self):
        body = attestation(extra=f"Head is now `{OTHER[:7]}`; findings were not re-checked against it.\n\n")
        result = find([review(12, body=body, commit=OTHER)])
        self.assertTrue(result["found"])
        self.assertEqual(result["review"]["commit_id"], OTHER)
        self.assertEqual(result["review"]["reviewed"], PINNED)

    def test_a_full_sha_on_the_reviewed_line_matches(self):
        self.assertTrue(find([review(11, body=attestation(reviewed=PINNED))])["found"])

    def test_returns_the_earliest_of_several_matches(self):
        self.assertEqual(find([review(11), review(12)])["review"]["id"], 11)

    def test_a_plugin_prefixed_review_pr_in_the_skills_line_counts(self):
        for skills in ("`company-skills:review-pr`, `golang-review`", "golang-review, company-skills:review-pr",
                       "review-pr"):
            with self.subTest(skills=skills):
                self.assertTrue(find([review(11, body=attestation(skills=skills))])["found"])

    def test_the_login_matches_whatever_its_case_or_a_leading_at(self):
        self.assertTrue(find([review(11)], login="@CipherStash-Agent")["found"])


class ReadsEveryPage(unittest.TestCase):
    def test_an_empty_page_is_a_pull_request_with_no_reviews(self):
        self.assertFalse(find([])["found"])

    def test_reads_the_arrays_gh_paginate_prints_one_page_after_another(self):
        pages = json.dumps([review(1, login="someone")]) + "\n" + json.dumps([review(2)])
        out = run(pages, "--reviewed", PINNED, "--login", "cipherstash-agent")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout)["review"]["id"], 2)


class RefusesWhatItCannotRead(unittest.TestCase):
    def assertRefused(self, stdin: str, *args: str):
        out = run(stdin, *args)
        self.assertEqual(out.returncode, 2, out.stdout)
        self.assertEqual(out.stdout, "")
        self.assertTrue(out.stderr.strip())

    def test_input_that_is_not_json_is_refused(self):
        self.assertRefused("gh: Not Found (HTTP 404)", "--reviewed", PINNED, "--login", "a")

    def test_input_that_holds_no_page_is_refused(self):
        for stdin in ("", "\n", " \t\r\n"):
            with self.subTest(stdin=stdin):
                self.assertRefused(stdin, "--reviewed", PINNED, "--login", "a")

    def test_a_page_that_is_not_a_list_of_reviews_is_refused(self):
        self.assertRefused('{"message": "Bad credentials"}', "--reviewed", PINNED, "--login", "a")

    def test_the_reviewed_commit_must_be_a_full_sha(self):
        self.assertRefused("[]", "--reviewed", PINNED[:7], "--login", "a")

    def test_the_login_must_not_be_empty(self):
        self.assertRefused("[]", "--reviewed", PINNED, "--login", "")


class IgnoresOtherReviews(unittest.TestCase):
    def test_an_attestation_of_another_commit_does_not_count(self):
        self.assertFalse(find([review(11, body=attestation(reviewed=OTHER[:7]))])["found"])

    def test_an_attestation_with_the_reviewed_commit_unknown_does_not_count(self):
        body = attestation().replace(f"Reviewed `{PINNED[:7]}`", "Reviewed commit unknown")
        self.assertFalse(find([review(11, body=body)])["found"])

    def test_another_accounts_attestation_of_the_same_commit_is_not_its_own(self):
        self.assertFalse(find([review(11, login="a-person")])["found"])

    def test_a_review_from_a_deleted_account_is_skipped(self):
        ghost = review(11)
        ghost["user"] = None
        self.assertFalse(find([ghost])["found"])

    def test_an_attestation_whose_skills_do_not_name_review_pr_is_not_its_own(self):
        self.assertFalse(find([review(11, body=attestation(skills="`golang-review`"))])["found"])

    def test_a_skill_whose_name_only_contains_review_pr_is_not_review_pr(self):
        for skills in ("`review-pr-lite`", "`pre-review-pr`", "`company-skills:review-prx`"):
            with self.subTest(skills=skills):
                self.assertFalse(find([review(11, body=attestation(skills=skills))])["found"])

    def test_a_review_pr_from_another_plugin_is_not_review_pr(self):
        for skills in ("`pr-review-toolkit:review-pr`", "pr-review-toolkit:review-pr", "`golang-review`, `other:review-pr`",
                       "`my-company-skills:review-pr`", "`other:company-skills:review-pr`"):
            with self.subTest(skills=skills):
                self.assertFalse(find([review(11, body=attestation(skills=skills))])["found"])

    def test_a_body_that_is_not_an_attestation_is_not_its_own(self):
        body = attestation().replace("## Review attestation\n\n", "Quoting an old review:\n\n")
        self.assertFalse(find([review(11, body=body)])["found"])

    def test_a_reviewed_sha_shorter_than_seven_characters_names_no_commit(self):
        self.assertFalse(find([review(11, body=attestation(reviewed=PINNED[:4]))])["found"])

    def test_a_pending_review_is_not_posted_so_it_does_not_count(self):
        self.assertFalse(find([review(11, state="PENDING")])["found"])


if __name__ == "__main__":
    unittest.main()
