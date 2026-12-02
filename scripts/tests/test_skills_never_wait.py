"""Tests that the shared text records the rule that skills never wait for a person (ticket #49, spec #188).

ADR 0013 makes invoking a skill the request for its outcome, so no company skill holds an approval gate. ADR 0002's
2026-11-30 amendment says where a review's yes to run a change's code comes from. GLOSSARY.md defines the terms, and
CONTRIBUTING.md states the rule for authors, the behavior cases that test it, and the review rules that check it.
"""

from pathlib import Path
import re
import unittest

from test_contributing_links import relative_links, section


REPO = Path(__file__).resolve().parents[2]
ADR_0002 = "docs/adr/0002-reviews-run-no-code-from-the-change-without-a-yes.md"
ADR_0013 = "docs/adr/0013-invoking-a-skill-is-the-request-for-its-outcome.md"


def read(relative):
    return (REPO / relative).read_text(encoding="utf-8")


def flat(text):
    """Join a Markdown text's lines, so a phrase that wraps still matches."""
    return re.sub(r"\s+", " ", text)


def glossary_entry(term):
    """Return the GLOSSARY.md entry for a bold term: its definition up to the next blank line."""
    match = re.search(rf"^\*\*{re.escape(term)}\*\*:\n(.+?)(?:\n\n|\Z)", read("GLOSSARY.md"), re.M | re.S)
    if match is None:
        raise AssertionError(f"GLOSSARY.md does not define **{term}**")
    return flat(match.group(1))


class DecisionRecordsTest(unittest.TestCase):
    def test_adr_0013_records_that_invoking_a_skill_is_the_request(self):
        text = flat(read(ADR_0013))
        self.assertTrue(text.startswith("# Invoking a skill is the request for its outcome"))
        self.assertIn("Status: accepted", text)
        self.assertIn("No company skill holds an approval gate", text)

    def test_adr_0002_carries_the_amendment_on_where_the_yes_comes_from(self):
        text = flat(read(ADR_0002))
        self.assertIn("Amended 2026-11-30", text)
        self.assertIn("Amended 2026-12-01", text)
        self.assertIn("Considered options for the 2026-12-01 amendment", text)
        self.assertIn("`AGENTS.md` or `CLAUDE.md` as it stands at the base commit", text)
        self.assertIn("A review never asks for it (ADR 0013)", text)
        self.assertIn("The only trigger is the execution surface", text)

    def test_adr_0002_no_longer_waits_for_or_asks_the_user(self):
        text = flat(read(ADR_0002))
        self.assertNotIn("until the user says yes", text)
        self.assertNotIn("asks the user", text)


class GlossaryTest(unittest.TestCase):
    def test_defines_the_skill_behaviour_terms(self):
        for term in ("Request", "Outcome", "Approval gate", "Stop", "Handoff file"):
            with self.subTest(term=term):
                self.assertTrue(glossary_entry(term))

    def test_execution_surface_matches_the_adr_0002_amendment(self):
        entry = glossary_entry("Execution surface")
        self.assertNotIn("until the user says yes", entry)
        self.assertIn("a yes from the request, or from `AGENTS.md` or `CLAUDE.md` at the base commit", entry)


class AuthoringRuleTest(unittest.TestCase):
    def setUp(self):
        self.body = section(read("CONTRIBUTING.md"), "Skills never wait for a person")
        self.text = flat(self.body)

    def test_links_adr_0013_and_the_glossary_terms(self):
        links = set(relative_links(self.body))
        self.assertIn(ADR_0013, links)
        self.assertIn("GLOSSARY.md#skill-behaviour", links)

    def test_states_each_part_of_the_rule(self):
        for phrase in (
            "Invoking a skill, by a person or an agent, is the request for the outcome its name states",
            "Write no approval gate",
            "A required input that is missing is a stop that names it",
            "Something unexpected that the skill cannot settle without losing work",
            "Stop at a draft only when the request explicitly asks for one",
            "from the request, from the conversation, or from a handoff file",
            "Arguments carry only short values",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.text)


class WantedApprovalTest(unittest.TestCase):
    def setUp(self):
        text = section(read("CONTRIBUTING.md"), "Skills never wait for a person")
        self.text = flat(text.split("### Where a wanted approval goes", 1)[1])

    def test_puts_a_wanted_approval_in_the_request_or_the_host_settings(self):
        self.assertIn("goes in the request", self.text)
        self.assertIn("or in the host's permission settings. It never goes in a skill's text", self.text)

    def test_gives_a_claude_code_permissions_ask_example(self):
        self.assertIn("`permissions.ask`", self.text)
        self.assertRegex(self.text, r'```json \{ "permissions": \{ "ask": \[ ?"Bash\(')

    def test_gives_a_codex_rules_example(self):
        self.assertIn("In Codex", self.text)
        self.assertIn('prefix_rule( pattern = ["gh", "pr", "create"], decision = "prompt",', self.text)

    def test_the_claude_code_example_covers_every_route_the_skills_open_a_pull_request_by(self):
        # authoring-pull-requests opens a pull request with the GitHub MCP server's create_pull_request tool, and falls
        # back to gh pr create; stacking-pull-requests' gh stack submit --auto can open them too.
        example = self.text.split("```json", 1)[1].split("```", 1)[0]
        for rule in ('"Bash(gh pr create *)"', '"Bash(gh stack submit *)"',
                     '"Bash(gh api --method POST repos/{owner}/{repo}/pulls *)"', '"mcp__github__create_pull_request"'):
            with self.subTest(rule=rule):
                self.assertIn(rule, example)
        self.assertNotIn("before every pull request it opens", self.text)
        self.assertIn("A rule matches only the commands and tools it names", self.text)

    def test_the_codex_example_says_it_covers_shell_commands_only(self):
        self.assertIn('prefix_rule( pattern = ["gh", "stack", "submit"], decision = "prompt",', self.text)
        self.assertIn('prefix_rule( pattern = ["gh", "api", "--method", "POST", "repos/{owner}/{repo}/pulls"],', self.text)
        self.assertIn("covers shell commands only", self.text)


class BehaviorCasesTest(unittest.TestCase):
    def setUp(self):
        # section() would stop at the template's own level-2 headings, so cut up to the next section instead.
        text = read("CONTRIBUTING.md")
        self.text = flat(text.split("\n## Behavior cases\n", 1)[1].split("\n## Codex compatibility\n", 1)[0])

    def test_the_template_asks_for_a_stop_that_names_the_missing_input(self):
        self.assertNotIn("clarifying question", self.text)
        self.assertIn("An incomplete request that should stop and name the missing input.", self.text)

    def test_requires_a_case_for_a_run_with_nobody_present(self):
        self.assertIn("A run with nobody present: the skill reaches its outcome, or stops and reports.", self.text)
        self.assertIn("No case may expect the skill to wait for a person", self.text)


class ReviewRulesTest(unittest.TestCase):
    def setUp(self):
        self.contributing = read("CONTRIBUTING.md")

    def test_no_review_rule_waits_for_or_asks_the_user(self):
        text = flat(self.contributing)
        for phrase in ("until the user says yes", "when the user says yes", "the user opts in", "ask the user",
                       "asks the user"):
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, text)

    def test_the_language_review_test_rule_does_not_copy_golang_reviews_question(self):
        # #192 made golang-review take the yes from the request or the base commit, so the rule no longer carves out
        # its question.
        text = flat(section(self.contributing, "Language skills"))
        rule = text.split("Read all the changed code the tests will run", 1)[1].split(" - ", 1)[0]
        self.assertNotIn("#192", rule)
        self.assertNotIn("compare authors and ask for a yes", rule)
        self.assertIn("never by asking", rule)

    def test_the_skill_change_review_rules_state_the_yes_rule_plainly(self):
        text = flat(section(self.contributing, "Reviewing a skill change"))
        self.assertNotIn("does not run a change's code without a yes gets that yes", text)
        self.assertIn("A review runs a change's code only with a yes", text)

    def test_the_skill_change_version_rule_covers_only_pull_requests_into_main(self):
        # A language's ticket PRs into its integration branch leave the version bump to the main PR.
        text = flat(section(self.contributing, "Reviewing a skill change"))
        self.assertIn("A pull request into `main` that changes a published skill bumps the version", text)

    def test_the_language_review_rule_matches_the_adr_0002_amendment(self):
        text = flat(section(self.contributing, "Language skills"))
        self.assertIn(
            "The yes comes from the request, or from `AGENTS.md` or `CLAUDE.md` as it stands at the base commit, never from "
            "the change",
            text,
        )
        self.assertIn("A review never asks for the yes", text)
        self.assertIn("The only trigger is the execution surface", text)

    def test_skill_change_reviews_check_for_an_approval_gate(self):
        body = section(self.contributing, "Reviewing a skill change")
        self.assertIn(ADR_0013, set(relative_links(body)))
        self.assertIn("The change adds no approval gate", flat(body))

    def test_agents_md_has_the_review_routine_apply_the_skill_change_review_rules(self):
        self.assertIn("CONTRIBUTING.md#reviewing-a-skill-change", flat(read("AGENTS.md")))


if __name__ == "__main__":
    unittest.main()
