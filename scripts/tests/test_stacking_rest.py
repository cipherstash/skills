"""Tests that stacking-pull-requests can build a stack over GitHub's REST API (ticket #250).

Where `gh stack` cannot run, such as a cloud session that refuses GraphQL, the skill must still build a real
GitHub stack, not only set each pull request's base. These tests read the skill's text, as
test_stacking_never_waits.py does.
"""

from pathlib import Path
import re
import unittest

from test_contributing_links import section


REPO = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO / "plugins/company-skills/skills/stacking-pull-requests"


def flat(text):
    """Join a Markdown text's lines, so a phrase that wraps still matches."""
    return re.sub(r"\s+", " ", text)


def read(path):
    return path.read_text(encoding="utf-8")


def rest():
    return flat(read(SKILL_DIR / "references/rest.md"))


def skill():
    return flat(read(SKILL_DIR / "SKILL.md"))


def description():
    return re.search(r"^description: (.*)$", read(SKILL_DIR / "SKILL.md"), re.M).group(1)


class RestCallsTest(unittest.TestCase):
    def test_skill_links_the_rest_reference(self):
        self.assertIn("](references/rest.md", skill())

    def test_creates_a_stack_bottom_first(self):
        text = rest()
        self.assertIn("gh api --method POST repos/{owner}/{repo}/stacks", text)
        self.assertIn("from the bottom of the stack to the top", text)

    def test_adds_to_the_top_of_a_stack(self):
        self.assertIn("gh api --method POST repos/{owner}/{repo}/stacks/<stack number>/add", rest())

    def test_unstacks(self):
        self.assertIn("gh api --method POST repos/{owner}/{repo}/stacks/<stack number>/unstack", rest())

    def test_reads_a_stack_back(self):
        text = rest()
        self.assertIn("gh api repos/{owner}/{repo}/stacks/<stack number>", text)
        self.assertIn("gh api repos/{owner}/{repo}/pulls/<number> --jq .stack", text)


class BasesTest(unittest.TestCase):
    def test_each_base_must_match_the_head_below_before_stacking(self):
        self.assertIn("Each pull request's base must be the head branch of the pull request below it", rest())

    def test_github_refuses_a_base_change_in_a_stack(self):
        text = rest()
        self.assertIn("GitHub refuses to change the base of a pull request that is in a stack", text)
        self.assertIn("set every base before you create the stack", text)

    def test_bases_are_set_before_the_create_call(self):
        text = rest()
        self.assertLess(text.index("gh api --method PATCH repos/{owner}/{repo}/pulls/<number> -f base="),
                        text.index("gh api --method POST repos/{owner}/{repo}/stacks "))


class ChoosingTest(unittest.TestCase):
    def test_submit_and_merge_need_graphql(self):
        self.assertIn("`gh stack submit` and `gh stack merge` need GitHub's GraphQL API", skill())

    def test_chooses_gh_stack_only_where_it_runs(self):
        text = skill()
        self.assertIn("Use `gh stack` where it is installed, or installs, and GraphQL works", text)
        self.assertIn("Otherwise use GitHub's REST API", text)

    def test_checks_graphql_before_installing(self):
        text = flat(section(read(SKILL_DIR / "SKILL.md"), "1. Check the tools"))
        self.assertLess(text.index("gh api graphql"), text.index("gh extension install github/gh-stack"))


class NoChainTest(unittest.TestCase):
    def test_no_boundary_excludes_implement_tickets(self):
        self.assertNotIn("implement-tickets", description())
        self.assertNotIn("implement-tickets", flat(section(read(SKILL_DIR / "SKILL.md"), "Boundaries")))

    def test_the_skill_never_says_chain(self):
        for path in SKILL_DIR.rglob("*.md"):
            with self.subTest(path=path.name):
                self.assertNotRegex(read(path), r"(?i)\bchains?\b")

    def test_uses_the_glossary_terms(self):
        text = skill()
        for term in ("feature branch", "feature PR", "trunk"):
            with self.subTest(term=term):
                self.assertIn(term, text)


def rest_section(heading):
    return flat(section(read(SKILL_DIR / "references/rest.md"), heading))


def skill_section(heading):
    return flat(section(read(SKILL_DIR / "SKILL.md"), heading))


class ReviewFindingsTest(unittest.TestCase):
    """Regression tests for the review findings on pull request #256."""

    def test_every_stack_is_read_before_any_base_changes(self):
        # A pull request already in a stack stops the run before any change, so every pull request's stack is read
        # in an item of its own, before the item that changes bases and merges branches.
        text = rest_section("Create a stack")
        read_all = text.index("Before you change anything, read every pull request's base, head, and stack")
        self.assertLess(read_all, text.index("If `stack` is not `null`"))
        self.assertLess(text.index("If `stack` is not `null`"),
                        text.index("gh api --method PATCH repos/{owner}/{repo}/pulls/<number> -f base="))
        self.assertLess(text.index("Stop before any change"), text.index("Line up the bases"))

    def test_existing_pull_requests_skip_branch_and_pull_request_creation(self):
        self.assertIn("When the pull requests already exist, skip items 1 and 2", rest_section("Create a stack"))

    def test_the_signing_check_runs_on_the_rest_path(self):
        text = skill_section("1. Check the tools")
        self.assertNotIn("Skip items 2 and 3", text)
        self.assertIn("Skip item 2", text)
        self.assertIn("stop before any `git merge`", text)

    def test_unstack_handles_409_and_422(self):
        text = rest_section("Unstack")
        self.assertIn("GitHub answers 409", text)
        self.assertIn("On 422 or any other refusal, stop and report GitHub's message", text)

    def test_the_spec_stack_is_not_tied_to_this_repository(self):
        text = skill_section("What a stack is")
        self.assertNotIn("into `main`", text)
        self.assertNotIn("repository's glossary", text)
        self.assertIn("into the default branch", text)


class BehaviorCasesTest(unittest.TestCase):
    def setUp(self):
        self.cases = flat(read(SKILL_DIR / "tests/prompts.md"))

    def test_a_cloud_thread_stacks_over_rest(self):
        self.assertIn("A cloud thread, where `gh api graphql` is refused", self.cases)

    def test_bases_that_do_not_line_up(self):
        self.assertIn("whose bases do not line up", self.cases)


if __name__ == "__main__":
    unittest.main()
