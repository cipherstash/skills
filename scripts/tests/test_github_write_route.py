"""Tests for the GitHub route that the skills writing to GitHub share.

The shared rule picks the GitHub MCP tools or the `gh` CLI, and stops when neither can be used. Work that only needs
Git, such as pushing commits to an open pull request's branch, must not stop for want of a GitHub API route. The CLI
fallback must work where `gh` refuses GraphQL, which its `pr`, `issue`, `label` and `search` commands use.
"""

from pathlib import Path
import re
import unittest


REPO = Path(__file__).resolve().parents[2]
INCLUDE = REPO / "templates" / "includes" / "github-write-route.md"
SKILLS = REPO / "plugins" / "company-skills" / "skills"

PULLS = r"repos/[^/\s]+/[^/\s]+/pulls"
ISSUES = r"repos/[^/\s]+/[^/\s]+/issues"
LABELS = r"repos/[^/\s]+/[^/\s]+/labels"
NUMBER = r"/[^/\s\"'?]+"
END = r"(?![/\w])"

# skill: {operation: (HTTP method, endpoint)}
REST_FALLBACKS = {
    "authoring-pull-requests": {
        "find the branch's open pull request": ("GET", PULLS + END),
        "open a pull request": ("POST", PULLS + END),
        "edit a pull request": ("PATCH", PULLS + NUMBER + END),
        "comment on a pull request": ("POST", ISSUES + NUMBER + "/comments" + END),
    },
    "filing-github-issues": {
        "search issues": ("GET", r"search/issues" + END),
        "read an issue": ("GET", ISSUES + NUMBER + END),
        "read labels": ("GET", LABELS),
        "file an issue": ("POST", ISSUES + END),
        "comment on an issue": ("POST", ISSUES + NUMBER + "/comments" + END),
    },
}


def read(path):
    return path.read_text(encoding="utf-8")


def api_calls(text):
    """Return each `gh api` call in the text as (HTTP method, command)."""
    calls = []
    for command in re.findall(r"gh api [^`\n]+", text):
        method = re.search(r"(?:--method|-X)[ =]?([A-Z]+)", command)
        calls.append((method.group(1) if method else "GET", command))
    return calls


class NoRouteStopTest(unittest.TestCase):
    def test_a_missing_route_stops_only_a_step_that_needs_github(self):
        guides = [INCLUDE, *(SKILLS / name / "SKILL.md" for name in (*REST_FALLBACKS, "vanta-remediate"))]
        for guide in guides:
            with self.subTest(guide=str(guide.relative_to(REPO))):
                stops = re.findall(r"[^.\n]*\bneither route is available[^.\n]*", read(guide))
                self.assertEqual(len(stops), 1)
                self.assertRegex(stops[0], r"\bstep needs (?:the )?GitHub\b")


class CliFallbackTest(unittest.TestCase):
    def test_every_operation_has_a_rest_command(self):
        for skill, operations in REST_FALLBACKS.items():
            calls = api_calls(read(SKILLS / skill / "SKILL.md"))
            for operation, (method, endpoint) in operations.items():
                with self.subTest(skill=skill, operation=operation):
                    self.assertTrue(
                        any(used == method and re.search(endpoint, command) for used, command in calls),
                        f"no `gh api` {method} command to {operation}",
                    )

    def test_a_graphql_command_is_never_the_only_fallback(self):
        for skill in REST_FALLBACKS:
            with self.subTest(skill=skill):
                text = read(SKILLS / skill / "SKILL.md")
                graphql = re.findall(r"`gh (?:pr|issue|label|search) [^`]+`", text)
                if graphql:
                    self.assertTrue("refuses GraphQL" in text, f"{graphql} need GraphQL")


if __name__ == "__main__":
    unittest.main()
