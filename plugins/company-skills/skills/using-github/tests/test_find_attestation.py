"""Tests for scripts/find_attestation.py, which finds review-pr's own earlier review of the pinned commit.

Run: python3 -m unittest discover -s <skill>/tests
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "find_attestation.py"

PINNED = "3780aa5c0ffee1234567890abcdef0123456789a"
OTHER = "20ba20e00000000000000000000000000000beef"


def attestation(reviewed: str = PINNED[:7], skills: str = "`review-pr`, `golang-review`", extra: str = "", base: str | None = OTHER) -> str:
    return (
        "## Review attestation\n\n"
        f"Reviewed `{reviewed}` · posted from Claude Code · `claude-opus-5-5` · effort medium\n"
        + (f"Reviewed base: `{base}`\n" if base else "")
        + "Sources: code-review · claude-opus-5-5\n"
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


TARGET = "https://github.com/o/r/pull/7#discussion_r900"
IN_REPLY = [f"`src/db.rs:10` **major** on [this comment]({TARGET})", f"`src/lib.rs:7` **minor** on [this comment]({TARGET})"]


def with_replies(listed: list[str] = IN_REPLY, count: int | None = None) -> str:
    """An attestation whose findings were all placed in reply, as review-post's summary template writes it."""
    total = len(listed) if count is None else count
    body = attestation().replace("No findings.\n", f"**Findings ({total}):** {total} minor — {total} in reply.\n")
    if listed:
        items = "".join(f"{n}. {text}\n" for n, text in enumerate(listed, 1))
        body += f"\n**In reply ({len(listed)}):** each posted after this review, on the comment it adds to.\n\n{items}"
    return body


def reply(number: int, review_id: int = 11, login: str = "cipherstash-agent", tail: str = "", thread: int = 900) -> dict:
    url = f"https://github.com/o/r/pull/7#pullrequestreview-{review_id}"
    return {
        "id": 1000 + number,
        "in_reply_to_id": thread,
        "user": {"login": login},
        "body": f"**minor** Also on retry.\n\n<sub>Source: code-review · m · reply {number} of [review]({url})</sub>{tail}",
    }


def quoted(comment: dict) -> dict:
    """The same comment with every line quoted, as a person quoting the reply writes it."""
    return {**comment, "body": "".join(f"> {line}" for line in comment["body"].splitlines(True)) + "\n\nThis is fixed."}


def narrowed(*names: str, count: int | None = None, bullets: str | None = None) -> str:
    """An attestation of a review that `only` narrowed, with review-post's Left out by request section."""
    listed = "".join(f"- `{name}`\n" for name in names) if bullets is None else bullets
    total = len(names) if count is None else count
    return (attestation() + f"\n**Left out by request ({total}):** not reviewed, because the request asked to leave "
            f"them out. Not findings, and not deviations.\n\n{listed}")


def run(stdin: str, *args: str, base: str = OTHER, comments: str = "[]") -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as scratch:
        path = Path(scratch) / "comments.json"
        path.write_text(comments, encoding="utf-8")
        return subprocess.run([sys.executable, "-I", str(SCRIPT), "--base", base, "--comments", str(path), *args], input=stdin,
                              capture_output=True, text=True)


def find(reviews, reviewed: str = PINNED, login: str = "cipherstash-agent", comments=(), left_out: str | None = None,
         reviewers: str | None = None) -> dict:
    extra = (() if left_out is None else ("--left-out", left_out)) + (() if reviewers is None else ("--reviewers", reviewers))
    out = run(json.dumps(reviews), "--reviewed", reviewed, "--login", login, *extra, comments=json.dumps(list(comments)))
    if out.returncode != 0:
        raise AssertionError(out.stderr)
    return json.loads(out.stdout)


class ComparisonLookup(unittest.TestCase):
    def lookup(self, body, base):
        result = run(json.dumps([review(11, body=body)]), "--reviewed", PINNED,
                     "--login", "cipherstash-agent", "--reviewers", "correctness", base=base)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_clean_review_is_reused_only_for_the_same_comparison(self):
        body = attestation(extra="Reviewers: correctness\n")
        self.assertTrue(self.lookup(body, OTHER)["found"])
        self.assertEqual(self.lookup(body, "a" * 40), {"found": False})

    def test_legacy_review_blocks_a_retry_with_unknown_coverage(self):
        result = self.lookup(attestation(base=None), OTHER)
        self.assertFalse(result["found"])
        self.assertEqual(result["unknown_coverage"], {
            "id": 11,
            "html_url": "https://github.com/o/r/pull/7#pullrequestreview-11",
            "login": "cipherstash-agent",
        })

    def test_verified_comparison_takes_precedence_over_unknown_coverage(self):
        result = find([review(11, body=attestation(base=None)), review(12)])
        self.assertEqual(result["review"]["id"], 12)
        self.assertNotIn("unknown_coverage", result)

    def test_multiple_matches_report_all_candidates(self):
        result = find([review(11), review(12)])
        self.assertFalse(result["found"])
        self.assertEqual([candidate["id"] for candidate in result["ambiguous"]], [11, 12])

    def test_conflicting_base_lines_leave_coverage_unknown(self):
        body = attestation(extra=f"Reviewed base: `{'a' * 40}`\n")
        result = self.lookup(body, OTHER)
        self.assertFalse(result["found"])
        self.assertEqual(result["unknown_coverage"]["id"], 11)


class LiveLookup(unittest.TestCase):
    def lookup(self, reviews, comments=None, *args):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            gh = root / "gh"
            gh.write_text(f"""#!{sys.executable}
import json, sys
args = sys.argv[1:]
assert args[:5] == ["api", "--method", "GET", "--hostname", "example.org"]
endpoint = args[5].split("?")[0]
with open("calls", "a") as calls:
    print(endpoint, file=calls)
if endpoint != "user":
    assert args[6:] == ["--paginate", "--slurp"]
value = json.load(open("responses"))[endpoint]
if value is None:
    sys.exit("read failed")
print(json.dumps(value))
""")
            gh.chmod(0o755)
            responses = {"user": {"login": "cipherstash-agent"}, "repos/o/r/pulls/7/reviews": reviews,
                         "repos/o/r/pulls/7/comments": comments}
            (root / "responses").write_text(json.dumps(responses))
            result = subprocess.run(
                [sys.executable, "-I", str(SCRIPT), "--pr", "https://example.org/o/r/pull/7",
                 "--base", OTHER, "--reviewed", PINNED, *args], cwd=root, capture_output=True, text=True,
                env={**os.environ, "PATH": directory + os.pathsep + os.environ["PATH"]})
            self.calls = (root / "calls").read_text().splitlines()
            return result

    def test_no_match_skips_comments(self):
        result = self.lookup([[review(1, login="other")]])
        self.assertEqual(json.loads(result.stdout), {"found": False, "login": "cipherstash-agent"})
        self.assertEqual(self.calls, ["user", "repos/o/r/pulls/7/reviews"])

    def test_failed_or_missing_reviews_never_authorize_posting(self):
        for pages in (None, [], [[None]]):
            with self.subTest(pages=pages):
                result = self.lookup(pages)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")

    def test_only_the_matching_request_reuses_a_narrowed_review(self):
        pages = [[review(3, body=narrowed("security"))]]
        self.assertFalse(json.loads(self.lookup(pages).stdout)["found"])
        result = self.lookup(pages, [[]], "--reviewers", "go")
        self.assertTrue(json.loads(result.stdout)["found"])

    def test_reply_check_follows_matching_review(self):
        body = with_replies()
        result = self.lookup([[], [review(2, body=body)]], [[], [reply(1, review_id=2)]])
        found = json.loads(result.stdout)["review"]
        self.assertEqual(found["body"], body)
        self.assertEqual(len(found["unposted_replies"]), 1)
        self.assertEqual(self.calls, ["user", "repos/o/r/pulls/7/reviews", "repos/o/r/pulls/7/comments"])

    def test_failed_comments_keep_the_match(self):
        result = self.lookup([[review(3)]])
        self.assertEqual(result.returncode, 0, result.stderr)
        found = json.loads(result.stdout)["review"]
        self.assertEqual(found["id"], 3)
        self.assertIsNone(found["unposted_replies"])
        self.assertIn("read failed", found["comments_error"])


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

    def test_a_plugin_prefixed_review_pr_in_the_skills_line_counts(self):
        for skills in ("`company-skills:review-pr`, `golang-review`", "golang-review, company-skills:review-pr",
                       "review-pr"):
            with self.subTest(skills=skills):
                self.assertTrue(find([review(11, body=attestation(skills=skills))])["found"])

    def test_the_login_matches_whatever_its_case_or_a_leading_at(self):
        self.assertTrue(find([review(11)], login="@CipherStash-Agent")["found"])


class NamesTheRepliesThatWereNotPosted(unittest.TestCase):
    """review-post posts its replies after the review, so the review cannot say that one of them failed."""

    def unposted(self, *comments: dict, body: str | None = None) -> list[str]:
        found = find([review(11, body=with_replies() if body is None else body)], comments=comments)
        return found["review"]["unposted_replies"]

    def test_names_the_finding_whose_reply_is_not_on_the_pull_request(self):
        self.assertEqual(self.unposted(reply(1)), [f"reply 2 of 2: {IN_REPLY[1]}"])

    def test_a_review_whose_replies_all_posted_names_none(self):
        self.assertEqual(self.unposted(reply(2), reply(1)), [])
        self.assertEqual(self.unposted(body=attestation()), [])

    def test_a_reply_counts_after_github_changes_its_line_endings(self):
        self.assertEqual(self.unposted(reply(1, tail="\r\n"), reply(2), body=with_replies().replace("\n", "\r\n")), [])

    def test_only_the_posting_accounts_replies_to_this_review_count(self):
        for name, other in (("another review", reply(1, review_id=12)), ("another account", reply(1, login="a-person")),
                            ("a quoted footer", quoted(reply(1)))):
            with self.subTest(name=name):
                self.assertEqual(self.unposted(other, reply(2)), [f"reply 1 of 2: {IN_REPLY[0]}"])

    def test_a_reply_counts_with_a_line_after_its_source_line(self):
        # Claude Code can add a `_Generated by_` line after the source line, as on cipherstash/skills#433.
        generated = reply(1, tail="\n\n_Generated by [Claude Code](https://claude.ai/code)_")
        self.assertEqual(self.unposted(generated, reply(2)), [])

    def test_a_reply_on_another_thread_does_not_count(self):
        target = {"id": 900, "user": {"login": "a-person"}, "body": "Please fix."}
        self.assertEqual(self.unposted(target, reply(1, thread=555), reply(2)), [f"reply 1 of 2: {IN_REPLY[0]}"])

    def test_a_reply_counts_on_the_thread_of_a_target_that_is_a_later_comment_in_it(self):
        # review-post attaches a reply to the thread's first comment, whichever comment of the thread it adds to.
        later = "https://github.com/o/r/pull/7#discussion_r901"
        body = with_replies(listed=[f"`src/db.rs:10` **major** on [this comment]({later})"])
        target = {"id": 901, "in_reply_to_id": 900, "user": {"login": "a-person"}, "body": "Agreed."}
        self.assertEqual(self.unposted(target, reply(1), body=body), [])
        self.assertEqual(len(self.unposted(target, reply(1, thread=555), body=body)), 1)

    def test_a_reply_counts_on_any_thread_when_its_target_was_deleted(self):
        # With the target gone, its thread is unknown, so the reply's source line alone shows that it posted.
        later = "https://github.com/o/r/pull/7#discussion_r901"
        body = with_replies(listed=[f"`src/db.rs:10` **major** on [this comment]({later})"])
        self.assertEqual(self.unposted(reply(1), body=body), [])

    def test_a_reply_the_review_counts_but_does_not_list_is_unknown_not_posted(self):
        # An attestation from before review-post listed its replies gives only their count.
        [line] = self.unposted(body=with_replies(listed=[], count=1))
        self.assertRegex(line, r"^reply 1 of 1: .*does not list")

    def test_numbered_lines_outside_the_in_reply_section_are_not_replies(self):
        body = with_replies() + "\n**Deviations (1):** not findings.\n\n3. `R3` has no outcome.\n"
        self.assertEqual(self.unposted(reply(1), reply(2), body=body), [])


class ReadsTheCommentsOnlyWhenGiven(unittest.TestCase):
    """The comments are read only after a review is found, so a failed read of them cannot stop a first post."""

    def lookup(self, reviews: list[dict]) -> dict:
        out = subprocess.run([sys.executable, "-I", str(SCRIPT), "--base", OTHER, "--reviewed", PINNED, "--login", "cipherstash-agent"],
                             input=json.dumps(reviews), capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_without_comments_it_finds_the_review_and_leaves_its_replies_unchecked(self):
        found = self.lookup([review(11, body=with_replies())])
        self.assertTrue(found["found"])
        self.assertIsNone(found["review"]["unposted_replies"])

    def test_without_comments_it_says_when_there_is_no_review(self):
        self.assertEqual(self.lookup([review(11, login="a-person")]), {"found": False})


class MatchesWhatTheRequestAskedFor(unittest.TestCase):
    """A review that left out a reviewer this request asked for covers only part of it, so it is not this run's."""

    def test_a_review_that_left_out_a_reviewer_is_not_a_whole_review(self):
        self.assertFalse(find([review(11, body=narrowed("security"))])["found"])

    def test_a_review_counts_for_a_request_that_left_out_the_same_reviewers_or_more(self):
        for left_out in ("security", "go,security", " Security , go "):
            with self.subTest(left_out=left_out):
                found = find([review(11, body=narrowed("security"))], left_out=left_out)
                self.assertTrue(found["found"])
                self.assertEqual(found["review"]["left_out"], ["security"])

    def test_a_whole_review_counts_for_a_narrowed_request(self):
        found = find([review(11)], left_out="security")
        self.assertTrue(found["found"])
        self.assertEqual(found["review"]["left_out"], [])

    def test_the_earliest_review_that_covers_the_request_is_found(self):
        self.assertEqual(find([review(11, body=narrowed("security")), review(12)])["review"]["id"], 12)

    def test_a_quoted_left_out_heading_is_not_the_section(self):
        # Only a heading at the start of a line is review-post's section; a bullet quoting one is not (#539).
        quoting = "\n**Deviations (1):** not findings.\n\n- `R2` quotes `**Left out by request (1):**`.\n"
        found = find([review(11, body=attestation() + quoting)])
        self.assertTrue(found["found"])
        self.assertEqual(found["review"]["left_out"], [])

    def test_a_left_out_section_it_cannot_read_does_not_count(self):
        # Coverage is then unclear, so the run reviews again rather than reuse it.
        for name, body in (("count differs", narrowed("security", count=2)),
                           ("a bullet without a name", narrowed(count=1, bullets="- the security reviewer\n"))):
            with self.subTest(name=name):
                self.assertFalse(find([review(11, body=body)], left_out="security")["found"])


class MatchesTheReviewersTheRequestKept(unittest.TestCase):
    """A narrowed request counts a review that left out none of the reviewers it kept, whatever else that one left out."""

    def test_a_review_counts_when_it_left_out_none_of_the_kept_reviewers(self):
        for name, body, counts in (
            ("a whole review", attestation(), True),
            ("the same reviewers left out", narrowed("correctness", "spec"), True),
            ("a reviewer the scope agent added on that try also left out",
             narrowed("correctness", "spec", "security"), True),
            ("a kept reviewer left out", narrowed("go"), False),
            ("a kept reviewer among others left out", narrowed("correctness", "go"), False),
        ):
            with self.subTest(name=name):
                self.assertEqual(find([review(11, body=body)], reviewers="go")["found"], counts)

    def test_generic_review_requires_explicit_coverage(self):
        for selected, expected in (
            ("", False),
            ("\nReviewers: generic-postgresql", False),
            ("\nReviewers: correctness, generic-sql", True),
        ):
            with self.subTest(selected=selected):
                body = narrowed("security") + selected
                self.assertEqual(find([review(11, body=body)], reviewers="generic-sql")["found"],
                                 expected)

    def test_the_kept_reviewers_are_read_whatever_their_case_or_spacing(self):
        self.assertTrue(find([review(11, body=narrowed("security"))], reviewers=" Go , Correctness ")["found"])

    def test_kept_reviewers_that_name_none_or_come_with_left_out_are_refused(self):
        for args in (("--reviewers", " , "), ("--reviewers", "go", "--left-out", "security")):
            with self.subTest(args=args):
                out = run("[]", "--reviewed", PINNED, "--login", "cipherstash-agent", *args)
                self.assertEqual(out.returncode, 2)
                self.assertEqual(out.stdout, "")


class ReadsEveryPage(unittest.TestCase):
    def test_an_empty_page_is_a_pull_request_with_no_reviews(self):
        self.assertFalse(find([])["found"])

    def test_reads_the_arrays_gh_paginate_prints_one_page_after_another(self):
        pages = json.dumps([review(1, login="someone")]) + "\n" + json.dumps([review(2)])
        out = run(pages, "--reviewed", PINNED, "--login", "cipherstash-agent")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout)["review"]["id"], 2)


class DescribesItself(unittest.TestCase):
    def test_help_gives_the_whole_first_sentence(self):
        out = subprocess.run([sys.executable, "-I", str(SCRIPT), "--help"], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("never reached the pull request.", " ".join(out.stdout.split()))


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

    def test_review_comments_it_cannot_read_are_refused(self):
        for comments in ("", "gh: Not Found (HTTP 404)", '{"message": "Bad credentials"}'):
            with self.subTest(comments=comments):
                out = run("[]", "--reviewed", PINNED, "--login", "a", comments=comments)
                self.assertEqual((out.returncode, out.stdout), (2, ""))
                self.assertIn("review comments", out.stderr)

    def test_a_missing_review_comments_file_is_refused(self):
        self.assertRefused("[]", "--reviewed", PINNED, "--login", "a", "--comments", "/nonexistent/comments.json")

    def test_the_reviewed_commit_must_be_a_full_sha(self):
        self.assertRefused("[]", "--reviewed", PINNED[:7], "--login", "a")

    def test_the_base_commit_must_be_a_full_sha(self):
        self.assertRefused("[]", "--reviewed", PINNED, "--login", "a", "--base", OTHER[:7])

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
