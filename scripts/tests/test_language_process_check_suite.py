"""Tests that the language skills process skill drafts the check suite and follows ADR 0017 on review tools.

The process skill lives in .claude/skills/ and is not published, so the validator does not read it. These tests pin
the decisions of ticket #128: design drafts the check suite and the execution surface, the review-tools gotcha says
what ADR 0017 says, and the ticket breakdown matches CONTRIBUTING.md's Language skills section. The process skill's
links and anchors are checked by the link and anchor check (ADR 0012).
"""

from pathlib import Path
import re
import unittest


REPO = Path(__file__).resolve().parents[2]
# Found by prefix, so the tests outlive a rename of the process skill.
_SKILL_DIRS = sorted((REPO / ".claude/skills").glob("building-language-*"))
assert len(_SKILL_DIRS) == 1, f"expected one building-language-* skill, found {_SKILL_DIRS}"
SKILL_DIR = _SKILL_DIRS[0]
SKILL = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
GOTCHAS = (SKILL_DIR / "references/gotchas.md").read_text(encoding="utf-8")
TICKETS = (SKILL_DIR / "references/tickets.md").read_text(encoding="utf-8")


# ADR 0017: a review runs none of the change's code and quotes CI's results for its tests and build.
RUNS_NONE = "never runs the change's tests, never builds it, and never runs its package scripts"
# Wordings of the old rule, where a review waited for the user or asked them. ADR 0013 rules out each one.
WAITING_PHRASES = ("until the user says yes", "when the user says yes", "the user opts in", "ask the user", "asks the user")


def gotcha(title):
    """Return the bullet in gotchas.md whose bold title is this, up to the next bullet or heading."""
    marker = f"- **{title}**"
    if marker not in GOTCHAS:
        raise AssertionError(f"gotchas.md has no item {title!r}")
    return GOTCHAS.split(marker, 1)[1].split("\n- ", 1)[0].split("\n#", 1)[0]


class ReviewToolsGotchaTest(unittest.TestCase):
    def test_the_no_installs_gotcha_is_gone(self):
        self.assertNotIn("No installs during a review", GOTCHAS)

    def test_the_gotcha_states_adr_0017(self):
        text = gotcha("Reviews fetch only the suite's tools.")
        for phrase in (
            "docs/adr/0017-ci-is-the-record-and-reviews-run-none-of-the-changes-code.md",
            "`.<lang>-review-tools/`",
            "at the versions the practices skill pins",
            "never a version from the change",
            "install scripts turned off",
            "never installs the change's dependencies",
            "is not run, and the review quotes CI's result for it",
            "runs no code from the repository",
            "execution surface",
            "does not run the tool it would reach, and records why",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)


class RunsNoneOfTheChangesCodeTest(unittest.TestCase):
    # ADR 0017: a review never runs the change's tests or builds it, and there is no yes to look for. ADR 0013: it never
    # waits for the user. A new <lang>-review is built from these passages.
    def test_no_passage_waits_for_the_user(self):
        for name, text in (("SKILL.md", SKILL), ("gotchas.md", GOTCHAS), ("tickets.md", TICKETS)):
            for phrase in WAITING_PHRASES:
                with self.subTest(file=name, phrase=phrase):
                    self.assertNotIn(phrase, re.sub(r"\s+", " ", text))

    def test_the_untrusted_change_gotcha_runs_none_of_the_changes_code(self):
        text = gotcha("The change is untrusted.")
        self.assertIn("the review runs none of the change's code: no tests, no build, and no package scripts", text)
        self.assertIn("It quotes CI's results for them instead", text)

    def test_the_gotchas_no_longer_carve_out_golang_review(self):
        text = gotcha("Reviews fetch only the suite's tools.")
        self.assertNotIn("#192", text)
        self.assertNotIn("Do not copy that wait", text)

    def test_design_and_ticket_three_state_adr_0017(self):
        for name, text in (("SKILL.md", SKILL), ("ticket 3", proves(3))):
            with self.subTest(source=name):
                flat = re.sub(r"\s+", " ", text)
                self.assertIn("ADR 0017", flat)
                # The grill's quoted "yes" is an answer to a question, not a review's yes.
                self.assertNotRegex(flat, r'(?<!")\byes\b')
        self.assertIn(RUNS_NONE, re.sub(r"\s+", " ", SKILL))
        self.assertIn("It never runs the change's tests, never builds it, and never runs its package scripts", proves(3))
        self.assertIn("gives CI's result for the tests and the build, or says CI has none", proves(3))


class TrustedCommitTest(unittest.TestCase):
    # PR 266 review: a stacked pull request's base is untrusted, so tool configuration and flags come from the trusted
    # commit, as golang-review's checks.md says.
    def test_the_review_gotchas_read_tools_at_the_trusted_commit(self):
        for title in ("The change is untrusted.", "Reviews fetch only the suite's tools."):
            text = re.sub(r"\s+", " ", gotcha(title))
            with self.subTest(gotcha=title):
                self.assertIn("the trusted commit (the base unless the pull request is stacked)", text)
                for phrase in ("the base's config", "read at the base", "from the base commit"):
                    self.assertNotIn(phrase, text)


class TicketThreeLinksTest(unittest.TestCase):
    def test_ticket_three_links_adr_0017_and_golang_reviews_checks(self):
        text = proves(3)
        self.assertIn("[ADR 0017](../../../../docs/adr/0017-ci-is-the-record-and-reviews-run-none-of-the-changes-code.md)", text)
        self.assertIn("(../../../../plugins/company-skills/skills/golang-review/references/checks.md)", text)
        self.assertNotIn("safe-checks", TICKETS)


def proves(number):
    """Return ticket number's entry under "What each ticket proves" in tickets.md."""
    section = TICKETS.split("## What each ticket proves", 1)[1].split("\n## ", 1)[0]
    items = re.split(r"\n(?=\d+\. \*\*)", section)
    for item in items:
        if item.lstrip().startswith(f"{number}. **"):
            return item
    raise AssertionError(f"tickets.md proves nothing for ticket {number}")


class TicketOneTest(unittest.TestCase):
    def test_the_script_test_runs_no_checks(self):
        self.assertNotIn("runs the language's checks", TICKETS)
        text = proves(1)
        self.assertIn("runs none of the suite's checks", text)
        self.assertIn("matches every quoted block to its source", text)

    def test_ticket_one_builds_the_check_suite(self):
        text = proves(1)
        for phrase in ("`references/checks.md`", "CI job", "over the examples", "drift test"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    def test_the_drift_test_uses_the_shared_parser(self):
        # ADR 0001: every language's drift test reads the pinned-versions table with one shared parser.
        text = proves(1)
        self.assertIn("shared parser", text)
        self.assertIn("does not write a parser of its own", text)


class ReviewTicketsTest(unittest.TestCase):
    def test_ticket_three_quotes_ci_and_fetches_pinned_tools(self):
        text = proves(3)
        for phrase in ("quotes CI", "fetches", "pinned", "`.<lang>-review-tools/`", "execution surface"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    def test_ticket_four_adds_the_repository_standards_step(self):
        text = proves(4)
        for phrase in (
            "Repository standards",
            "missing check is a line in the report",
            "weakened check is a `major` finding",
            "missing untrusted-input test is a `minor` finding",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)


def design_step(title):
    """Return the numbered step under "## Design" in SKILL.md whose bold title starts with title."""
    section = SKILL.split("\n## Design\n", 1)[1].split("\n## ", 1)[0]
    for item in re.split(r"\n(?=\d+\. \*\*)", section):
        if re.match(rf"\s*\d+\. \*\*{re.escape(title)}", item):
            return item
    raise AssertionError(f"SKILL.md has no design step {title!r}")


class ChecklistStepTest(unittest.TestCase):
    def setUp(self):
        self.step = design_step("Write the checklist")

    def test_it_drafts_the_check_suite(self):
        for phrase in (
            "check suite",
            "pinned version",
            "floats",
            "untrusted input",
            "fuzz target or a property test",
            "why neither fits",
            "#87",
            "The spec records",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.step)

    def test_it_lists_the_execution_surface(self):
        for phrase in ("execution surface", "GLOSSARY.md#language-skills", "files and flags", "ticket 3"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.step)

    def test_it_allows_review_areas_beyond_go(self):
        for phrase in ("beyond Go's ten", "CONTRIBUTING.md", "the spec records why"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.step)

    def test_its_done_condition_covers_the_suite_and_surface(self):
        done = self.step.split("Done when", 1)[1]
        self.assertIn("check suite", done)
        self.assertIn("execution surface", done)

    def test_its_done_condition_covers_fixed_fuzz_inputs(self):
        done = self.step.split("Done when", 1)[1]
        self.assertIn("how pull request CI keeps its inputs fixed", done)

    def test_its_done_condition_says_why_neither_fits(self):
        done = self.step.split("Done when", 1)[1]
        self.assertNotIn("why none fits", done)
        self.assertIn("why neither fits", done)

    def test_it_names_the_ci_toolchain_under_both_options(self):
        # Under option two the suite draft is skipped, but ticket 3 still installs the CI toolchain,
        # so the toolchain sentence must sit outside the suite draft and in the done condition.
        draft = self.step.split("The draft names:", 1)[1].split("\n\n", 1)[0]
        self.assertNotIn("toolchain", draft)
        outside = self.step.replace(draft, "")
        self.assertIn("toolchain CI must install", outside)
        self.assertIn("either option", outside)
        done = self.step.split("Done when", 1)[1]
        self.assertIn("CI toolchain", done)

    def test_it_skips_the_suite_draft_under_option_two(self):
        self.assertIn("option two", self.step)
        self.assertIn("skips the check suite draft", self.step)


def option_two():
    """Return the paragraph in tickets.md that says what changes when the grill, design step 4, picks option two."""
    for paragraph in TICKETS.split("\n\n"):
        if paragraph.startswith("When the grill, design step 4, decided"):
            return paragraph
    raise AssertionError("tickets.md has no paragraph for the grill's option two")


class OptionTwoTest(unittest.TestCase):
    """With tickets 1 and 2 dropped, no ticket builds the suite, so the paragraph must say what happens to it."""

    def test_it_says_the_pair_has_no_check_suite(self):
        # #153: CONTRIBUTING.md exempts no language any more, so the shared-text ticket must state the exemption.
        text = option_two()
        self.assertNotIn("Rust exemption", text)
        for phrase in (
            "no check suite",
            "the shared-text ticket's CONTRIBUTING.md change",
            "must exempt the language from them",
            "name the convention skills its review skill reads",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    def test_it_changes_tickets_three_and_four(self):
        text = option_two()
        for phrase in ("Ticket 3 fetches no tools", "limit", "Ticket 4 has no Repository standards step"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)


if __name__ == "__main__":
    unittest.main()
