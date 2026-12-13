"""Tests for the GitHub route that authoring-pull-requests and filing-github-issues share (ADR 0026, issue #422).

`gh` is the only route, and every GitHub step is a `gh api` REST command. A missing `gh`, an access refusal and a denied
action are separate stops. Work that only needs Git, such as pushing commits to an open pull request's branch, must not
stop for want of `gh`.
"""

from pathlib import Path
import re
import unittest


REPO = Path(__file__).resolve().parents[2]
INCLUDE = REPO / "templates" / "includes" / "github-write-route.md"
SKILLS = REPO / "plugins" / "company-skills" / "skills"

REPOSITORY = r"repos/[^/\s]+/[^/\s]+"
PULLS = REPOSITORY + r"/pulls"
ISSUES = REPOSITORY + r"/issues"
LABELS = REPOSITORY + r"/labels"
PART = r"/[^/\s\"'?]+"
END = r"(?![/\w])"

# skill: {operation: (HTTP method, endpoint)}
REST_COMMANDS = {
    "authoring-pull-requests": {
        "find the branch's open pull request": ("GET", PULLS + END),
        "open a pull request": ("POST", PULLS + END),
        "edit a pull request": ("PATCH", PULLS + PART + END),
        "close a pull request": ("PATCH", PULLS + PART + END + r".*state=closed"),
        "comment on a pull request": ("POST", ISSUES + PART + "/comments" + END),
        "read a pull request's comments": ("GET", ISSUES + PART + "/comments" + END),
    },
    "filing-github-issues": {
        "search issues": ("GET", r"search/issues" + END),
        "read an issue": ("GET", ISSUES + PART + END),
        "read an issue's comments": ("GET", ISSUES + PART + "/comments" + END),
        "read why an issue closed": ("GET", ISSUES + PART + "/timeline" + END),
        "read the newest issues": ("GET", ISSUES + END + r".*sort=created"),
        "read the labels": ("GET", LABELS + END),
        "confirm one label": ("GET", LABELS + PART + END),
        "file an issue": ("POST", ISSUES + END),
        "comment on an issue": ("POST", ISSUES + PART + "/comments" + END),
        "reopen an issue": ("PATCH", ISSUES + PART + END + r".*state=open"),
        "add a label to an issue": ("POST", ISSUES + PART + "/labels" + END),
        "remove a label from an issue": ("DELETE", ISSUES + PART + "/labels" + PART),
        "check a repository's visibility": ("GET", REPOSITORY + END + r".*\.private"),
    },
}

# What the skills called on the GitHub MCP server before #422.
MCP_NAMES = (
    r"\bMCP\b|mcp__|\b(?:search_issues|issue_read|issue_write|get_label|add_issue_comment|list_pull_requests|"
    r"create_pull_request|update_pull_request|pull_request_read|pullNumber)\b"
)


def read(path):
    return path.read_text(encoding="utf-8")


def flat(text):
    return " ".join(text.split())


def api_calls(text):
    """Return each `gh api` call in the text as (HTTP method, command)."""
    calls = []
    for command in re.findall(r"gh api [^`\n]+", text):
        method = re.search(r"(?:--method|-X)[ =]?([A-Z]+)", command)
        calls.append((method.group(1) if method else "GET", command))
    return calls


def guides():
    return [INCLUDE, *(SKILLS / name / "SKILL.md" for name in REST_COMMANDS)]


class OneRouteTest(unittest.TestCase):
    def test_no_file_names_the_mcp_server_or_its_tools(self):
        for name in REST_COMMANDS:
            for path in (INCLUDE, REPO / "templates/skills" / name / "SKILL.md", *sorted((SKILLS / name).rglob("*.md"))):
                with self.subTest(path=str(path.relative_to(REPO))):
                    self.assertEqual(re.findall(MCP_NAMES, read(path)), [])

    def test_every_gh_command_is_a_rest_call(self):
        for path in guides():
            with self.subTest(path=str(path.relative_to(REPO))):
                text = read(path)
                # `gh auth status` is named only as the check that the skill never runs.
                used = set(re.findall(r"\bgh ([a-z]+)\b(?! command line tool)", text)) - {"api"}
                self.assertLessEqual(used, {"auth"})
                self.assertNotRegex(text, r"gh api graphql")

    def test_every_operation_has_a_rest_command(self):
        for skill, operations in REST_COMMANDS.items():
            calls = api_calls(read(SKILLS / skill / "SKILL.md"))
            for operation, (method, endpoint) in operations.items():
                with self.subTest(skill=skill, operation=operation):
                    self.assertTrue(
                        any(used == method and re.search(endpoint, command) for used, command in calls),
                        f"no `gh api` {method} command to {operation}",
                    )

    def test_the_command_that_opens_a_pull_request_sets_its_repository_itself(self):
        # An export does not last from one tool call to the next, so the same command has to set GH_REPO. The placeholders
        # stay as written, because CONTRIBUTING.md's permission rules match on them.
        text = read(SKILLS / "authoring-pull-requests" / "SKILL.md")
        self.assertIn("export GH_REPO=<owner>/<repo> && gh api --method POST repos/{owner}/{repo}/pulls ", text)


class StopsTest(unittest.TestCase):
    def assert_each_guide_says(self, pattern):
        for path in guides():
            with self.subTest(path=str(path.relative_to(REPO))):
                self.assertRegex(flat(read(path)), pattern)

    def test_a_missing_gh_is_a_stop_that_names_it(self):
        self.assert_each_guide_says(r"\*\*`gh` is missing\.\*\* Stop[^*]*name `gh`")

    def test_an_access_refusal_is_a_stop_that_changes_no_route_account_or_token(self):
        self.assert_each_guide_says(r"\*\*Access refusal\.\*\*[^*]*[Ss]top[^*]*GitHub's error[^*]*route, account, or token")

    def test_a_denied_action_is_a_stop_that_is_never_worked_around(self):
        self.assert_each_guide_says(r"\*\*Denied action\.\*\*[^*]*[Ss]top[^*]*never reach the same result another way")

    def test_a_read_is_retried_once_and_a_write_is_checked_first(self):
        self.assert_each_guide_says(r"\*\*Temporary failure\.\*\*[^*]*[Rr]etry a read once")
        self.assert_each_guide_says(r"Never repeat a write before you check whether the first one landed")

    def test_no_login_check_runs_first(self):
        self.assert_each_guide_says(r"Run no `gh auth status` check first")

    def test_only_a_step_that_calls_github_stops(self):
        self.assert_each_guide_says(r"make no more GitHub calls.*stop only a step that calls GitHub")


class BehaviorCasesTest(unittest.TestCase):
    def test_each_skill_has_a_case_for_each_stop(self):
        for skill in REST_COMMANDS:
            text = read(SKILLS / skill / "tests" / "prompts.md")
            for stop in ("`gh` is missing", "access refusal", "denied action"):
                with self.subTest(skill=skill, stop=stop):
                    self.assertRegex(text, rf"(?im)^- .*{re.escape(stop)}.*\bstops\b")


class RequirementsTest(unittest.TestCase):
    def test_the_readme_says_both_skills_need_gh_alone(self):
        lines = [line for line in read(REPO / "README.md").splitlines()
                 if line.startswith("`authoring-pull-requests` and `filing-github-issues` require ")]
        self.assertEqual(len(lines), 1)
        self.assertIn("`gh` authenticated for the target repository", lines[0])
        self.assertIn("do not use the GitHub MCP server", lines[0])


if __name__ == "__main__":
    unittest.main()
