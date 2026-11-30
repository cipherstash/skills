"""Tests that four skills stop and report instead of asking (ticket #51, spec #188).

filing-github-issues, review-cross-check, authoring-pull-requests and plain-language each reach their outcome, or stop
and report, with nobody present (ADR 0013). The seam is each skill's behaviour cases in `tests/prompts.md`, which say
what a person or workflow sees, and the README's account of the skill. Nothing here checks wording inside a SKILL.md.
One check reads plain-language's notes for the agent in `references/guidelines.md`, which SKILL.md sends the agent to,
so that no note there brings a question back.
"""

from pathlib import Path
import re
import unittest


REPO = Path(__file__).resolve().parents[2]
SKILLS = REPO / "plugins" / "company-skills" / "skills"

# A case that expects the skill to wait: to ask a question, to wait for a yes, or to offer an action and wait.
# "Asks" alone is not enough: a case may say the skill acts "only when the request asks".
WAIT = re.compile(
    r"\b(the skill|it|agent) (stops and )?(asks|waits|offers|prompts|confirms)\b|\bstops and asks\b|"
    r"\b(asks?|prompts?|confirms? with|waits? for) (the user|the person|which|whether)\b|"
    r"\buntil (the user|they) (answer|approve)|\buser approves\b|\bis offered\b|"
    r"\boffers? (a |the )?(reopen|review-post)",
    re.I,
)


# An instruction to the agent to put a question to the user.
ASK = re.compile(r"\bask (who|whether|which|what|the user)\b", re.I)


def flat(text):
    return re.sub(r"\s+", " ", text)


def cases(skill):
    """Return every bullet in a skill's behaviour cases, each joined onto one line."""
    text = (SKILLS / skill / "tests" / "prompts.md").read_text(encoding="utf-8")
    return [flat(item) for item in re.findall(r"^- (.+?)(?=^- |^#|\Z)", text, re.M | re.S)]


def readme_row(skill):
    match = re.search(rf"^\| `{re.escape(skill)}` \|(.+)$", (REPO / "README.md").read_text(encoding="utf-8"), re.M)
    if match is None:
        raise AssertionError(f"README.md has no row for {skill}")
    return match.group(1)


class StopAndReportCases:
    """Shared checks for one skill's behaviour cases. A subclass sets `skill`."""

    skill = ""

    def setUp(self):
        self.cases = cases(self.skill)

    def case(self, *phrases):
        """Return the first case that holds every phrase, ignoring case, or fail."""
        for item in self.cases:
            if all(p.lower() in item.lower() for p in phrases):
                return item
        self.fail(f"{self.skill}: no behaviour case holds all of {phrases!r}")

    def test_has_a_case_for_a_run_with_nobody_present(self):
        self.case("nobody present")

    def test_no_case_expects_a_wait_or_a_question(self):
        for item in self.cases:
            with self.subTest(case=item[:80]):
                self.assertIsNone(WAIT.search(item), item)


class WaitPatternTest(unittest.TestCase):
    """The pattern must catch each way a case can say the skill asks, and pass the cases that only mention asking."""

    def test_catches_each_way_of_saying_the_skill_asks(self):
        for text in (
            "the skill stops and asks which repository",
            "prompts the user for findings",
            "the agent asks for the PR number",
            "the skill asks the user which text",
            "it asks whether to file",
            "the skill confirms with the user before filing",
            "waits for the user to answer",
        ):
            with self.subTest(text=text):
                self.assertIsNotNone(WAIT.search(text), text)

    def test_passes_a_case_where_the_request_asks(self):
        for text in (
            "edits labels only when the request asks for that",
            "does not rewrite the whole text unless the user asks",
        ):
            with self.subTest(text=text):
                self.assertIsNone(WAIT.search(text), text)


class FilingGithubIssuesTest(StopAndReportCases, unittest.TestCase):
    skill = "filing-github-issues"

    def test_write_up_files_the_issue_and_its_back_links(self):
        self.case("write", "up", "files", "back-link", "url")

    def test_an_explicit_draft_request_stops_at_the_draft(self):
        self.case("draft an issue", "nothing was filed")

    def test_a_matching_open_or_closed_issue_is_a_stop(self):
        self.case("open or closed", "stop", "files nothing")

    def test_reopens_comments_or_edits_labels_only_when_asked(self):
        self.case("reopen", "comment", "label", "only when the request asks")

    def test_a_missing_problem_or_repository_is_a_stop_that_names_it(self):
        self.case("no repo", "stops", "names")
        self.case("no problem", "stops", "names the missing problem")

    def test_readme_says_it_files_unless_a_draft_is_asked_for(self):
        row = flat(readme_row(self.skill)).lower()
        self.assertIn("file", row)
        self.assertIn("draft", row)


class ReviewCrossCheckTest(StopAndReportCases, unittest.TestCase):
    skill = "review-cross-check"

    def test_no_pr_is_a_stop_that_names_it(self):
        self.case("no pr", "stops", "names the missing")

    def test_no_findings_is_a_stop_that_names_them(self):
        self.case("no review in the session", "handoff file", "stops", "names the missing findings")

    def test_reads_findings_from_a_handoff_file(self):
        self.case("handoff file", "path")

    def test_names_review_post_as_the_next_step(self):
        self.case("names review-post as the next step")

    def test_readme_names_review_post_as_the_next_step(self):
        row = flat(readme_row(self.skill))
        self.assertIn("`review-post`", row)
        self.assertIn("stops", row)


class AuthoringPullRequestsTest(StopAndReportCases, unittest.TestCase):
    skill = "authoring-pull-requests"

    def test_opens_a_draft_and_ready_only_when_the_request_says_so(self):
        self.case("draft: true", "only when the request explicitly")

    def test_someone_elses_commits_in_the_range_to_re_sign_is_a_stop(self):
        self.case("someone else's commits", "stops", "reports")

    def test_signing_that_fails_is_a_stop_and_nothing_unsigned_is_pushed(self):
        self.case("signing fails", "stops", "never pushes unsigned")

    def test_an_issue_mentioned_but_not_named_is_not_a_question(self):
        self.case("without naming it", "proceeds without", "says so")

    def test_never_merges_closes_or_marks_ready_unless_the_request_asks(self):
        self.case("never merges, closes, or marks", "unless the request asks")

    def test_readme_says_draft_is_the_default_and_names_the_stops(self):
        row = flat(readme_row(self.skill))
        self.assertIn("draft", row)
        self.assertIn("ready only when", row)
        self.assertIn("stops", row)


class PlainLanguageTest(StopAndReportCases, unittest.TestCase):
    skill = "plain-language"

    def test_no_text_is_a_stop_that_names_the_missing_input(self):
        self.case("no text attached", "stops", "names the missing text")

    def test_an_unclear_reader_takes_the_conservative_reader_and_states_it(self):
        self.case("reader", "conservative reader", "states the reader it chose")

    def test_no_note_for_the_agent_asks_the_user(self):
        # SKILL.md sends the agent to references/guidelines.md, so its notes for the agent must not bring a question back.
        text = (SKILLS / self.skill / "references" / "guidelines.md").read_text(encoding="utf-8")
        notes = re.findall(r"^#### For the agent\n(.+?)(?=^#|\Z)", text, re.M | re.S)
        self.assertTrue(notes, "guidelines.md has no notes for the agent")
        for note in notes:
            for item in re.findall(r"^- (.+)$", note, re.M):
                with self.subTest(note=item[:80]):
                    self.assertIsNone(ASK.search(item), item)

    def test_readme_names_the_stop_and_the_conservative_reader(self):
        row = flat(readme_row(self.skill))
        self.assertIn("stops", row)
        self.assertIn("conservative reader", row)


if __name__ == "__main__":
    unittest.main()
