"""Tests that four skills stop and report instead of asking (ticket #51, spec #188).

filing-github-issues, review-cross-check, authoring-pull-requests and plain-language each reach their outcome, or stop
and report, with nobody present (ADR 0013). The seam is each skill's behaviour cases in `tests/prompts.md`, which say
what a person or workflow sees, and the README's account of the skill. Nothing here checks wording inside a SKILL.md.
One check reads plain-language's notes for the agent in `references/guidelines.md`, which SKILL.md sends the agent to,
so that no note there brings a question back. The rule that no case expects a wait, and that each skill has a run with
nobody present, is also checked over every skill, apart from those #188 has not reached yet.
"""

from pathlib import Path
import re
import unittest

from test_skills_never_wait import flat


REPO = Path(__file__).resolve().parents[2]
SKILLS = REPO / "plugins" / "company-skills" / "skills"

# A case that expects the skill to wait: to ask a question, to wait for a yes, or to offer an action and wait.
# The verb is matched on its own, so "— asks for the PR number" and "offers to run review-post" are caught.
WAIT = re.compile(
    r"\b(?:asks|asking|prompts|offers|is offered|are offered|confirms with)\b"
    r"|\bwait(?:s|ing)?(?: for (?:a |an |the |their |the user's )?"
    r"(?:yes|answer|approval|reply|user|person|go-ahead|choice|confirmation)\b|\s*(?:[.;]|$))"
    r"|\buntil (?:the user|they) (?:answer|approve)|\buser approves\b",
    re.I,
)
# A verb whose subject is the request or a person, not the skill: "only when the request asks", "unless the user asks".
NOT_THE_SKILL = re.compile(r"\b(?:request|user|person|task|error|prompt|you|caller|they|team)\s+(?:\w+\s+){0,2}$", re.I)
# A verb negated earlier in its clause: "never waits for an answer", "without asking".
NEGATED = re.compile(r"\b(?:never|not|no longer|without|instead of|rather than|nor)\b[^.;:—]*$", re.I)
# A verb with nothing asked: "It asks nothing.", "It asks no question."
NOTHING_ASKED = re.compile(r"\s+(?:nothing|no question)\b", re.I)

# Skills that #188 has not reached yet. Their cases may still expect a wait, or lack a run with nobody present.
# Remove a skill from this list when its ticket lands; never add one.
NOT_YET_REACHED = frozenset(
    {
        "aws-service-architecture",
        "golang-practices",
        "rust-sdk-dx",
        "rust-security",
        "rust-testing",
    }
)


def expects_a_wait(text):
    """Return the words in a behaviour case that expect the skill to wait, or None."""
    for match in WAIT.finditer(text):
        before = text[: match.start()]
        if NEGATED.search(before) or NOT_THE_SKILL.search(before) or NOTHING_ASKED.match(text, match.end()):
            continue
        return match.group(0)
    return None


# An instruction to the agent to put a question to the user.
ASK = re.compile(r"\bask (who|whether|which|what|the user)\b", re.I)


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
                self.assertIsNone(expects_a_wait(item), item)


class EverySkillTest(unittest.TestCase):
    """CONTRIBUTING.md's rule on behaviour cases holds for every skill, apart from those #188 has not reached."""

    def skills(self):
        return sorted(path.parent.parent.name for path in SKILLS.glob("*/tests/prompts.md"))

    def test_the_skills_not_yet_reached_exist(self):
        self.assertLessEqual(NOT_YET_REACHED, set(self.skills()))

    def test_every_skill_has_a_case_for_a_run_with_nobody_present(self):
        for skill in self.skills():
            if skill in NOT_YET_REACHED:
                continue
            with self.subTest(skill=skill):
                self.assertTrue(any("nobody present" in item.lower() for item in cases(skill)), skill)

    def test_no_skill_has_a_case_that_expects_a_wait(self):
        for skill in self.skills():
            if skill in NOT_YET_REACHED:
                continue
            for item in cases(skill):
                with self.subTest(skill=skill, case=item[:80]):
                    self.assertIsNone(expects_a_wait(item), item)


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
            "— asks for the PR number",
            "offers to run review-post",
            "waits for an answer",
            "the skill checks out the branch, after asking",
            "committing waits for the user's go-ahead",
        ):
            with self.subTest(text=text):
                self.assertIsNotNone(expects_a_wait(text), text)

    def test_passes_a_case_where_the_request_asks(self):
        for text in (
            "edits labels only when the request asks for that",
            "does not rewrite the whole text unless the user asks",
            "only a request that explicitly asks for a summary-only attestation",
            "It asks nothing.",
            "It asks no question.",
            "It never waits for an answer.",
            "derives the run name, without asking",
            "Asked to post, the skill posts",
        ):
            with self.subTest(text=text):
                self.assertIsNone(expects_a_wait(text), text)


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

    def test_a_named_repository_is_where_the_issue_is_filed(self):
        self.case("names a repository", "files the issue there", "plausible")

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

    def test_a_handoff_file_that_cannot_be_read_is_a_stop_that_names_it(self):
        self.case("handoff file", "cannot be read", "stops", "names the file", "never treats it as no findings")

    def test_outside_a_git_repository_fetches_the_head_into_a_scratch_repository(self):
        self.case("outside a git repository", "scratch repository", "says so")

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

    def test_nothing_to_commit_or_push_is_a_stop(self):
        self.case("open a pr for this", "clean tree", "stops", "pushes nothing")

    def test_an_unsigned_commit_is_re_signed_with_the_signing_flag(self):
        self.case("unsigned commit", "git rebase --force-rebase --gpg-sign origin/<base>")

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

    def test_adds_no_ai_note_unless_the_request_or_repository_asks(self):
        # An unattended run must not add text nobody asked for to a document it publishes (PR 239 review).
        text = flat((SKILLS / self.skill / "references" / "guidelines.md").read_text(encoding="utf-8"))
        self.assertNotIn("say that AI helped write it, and tell the user", text)
        self.assertRegex(text, r"(?i)AI helped write it only when the request or the repository")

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
