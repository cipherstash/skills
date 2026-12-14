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


def command_spans(text):
    """Return each code span that runs `gh api` with arguments, whole, with anything that comes before `gh`."""
    return [span for span in re.findall(r"`([^`\n]+)`", text) if re.search(r"\bgh api [^\s]", span)]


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

    def test_nothing_names_graphql(self):
        # Claude Code routines refuse it, and the skills must work there.
        for name in REST_COMMANDS:
            for path in (INCLUDE, REPO / "templates/skills" / name / "SKILL.md", *sorted((SKILLS / name).rglob("*.md"))):
                with self.subTest(path=str(path.relative_to(REPO))):
                    self.assertNotRegex(read(path), r"(?i)graphql|markPullRequestReady")

    def test_a_request_to_mark_a_draft_ready_is_reported_and_left_to_a_person(self):
        text = flat(read(SKILLS / "authoring-pull-requests" / "SKILL.md"))
        self.assertRegex(text, r"cannot mark an open draft ready\..*still a draft.*a person marks it ready on the pull request page")

    def test_every_operation_has_a_rest_command(self):
        for skill, operations in REST_COMMANDS.items():
            calls = api_calls(read(SKILLS / skill / "SKILL.md"))
            for operation, (method, endpoint) in operations.items():
                with self.subTest(skill=skill, operation=operation):
                    self.assertTrue(
                        any(used == method and re.search(endpoint, command) for used, command in calls),
                        f"no `gh api` {method} command to {operation}",
                    )

    def test_every_command_is_one_plain_command(self):
        # Codex matches a rule only against a script made of plain words. A heredoc, a redirection or an assignment turns
        # the whole script into one `bash -lc` call, which no rule that starts with `gh` matches.
        for path in guides():
            text = read(path)
            for span in command_spans(text):
                with self.subTest(path=str(path.relative_to(REPO)), span=span):
                    self.assertTrue(span.startswith("gh api "), "something comes before `gh`")
                    self.assertNotRegex(span, r"&&|\|\||;|<<|\$\(|=@-")
            with self.subTest(path=str(path.relative_to(REPO))):
                self.assertNotIn("<<", text)
                self.assertRegex(flat(text), r"each write as one plain command")

    def test_a_body_comes_from_a_file_in_the_skills_own_run_directory(self):
        for skill in REST_COMMANDS:
            text = read(SKILLS / skill / "SKILL.md")
            with self.subTest(skill=skill):
                bodies = re.findall(r"-F body=([^`\n]+)`", text)
                self.assertTrue(bodies)
                self.assertEqual(set(bodies), {"@<run directory>/body.md"})
                self.assertIn(f"`.scratch/{skill}/`", text)
                self.assertRegex(flat(text), r"`\*` in (?:its|the run directory's) `\.gitignore`.*`mktemp -d`.*[Rr]emove")

    def test_the_run_directory_is_removed_on_a_stop_too(self):
        # "A stop takes no further action" would otherwise leave the directory behind, hidden by its `.gitignore`.
        for skill in REST_COMMANDS:
            sentences = re.split(r"(?<=\.)\s+", flat(read(SKILLS / skill / "SKILL.md")))
            removals = [sentence for sentence in sentences if re.search(r"(?i)\bremov\w+ (?:the|its) (?:run )?directory\b", sentence)]
            with self.subTest(skill=skill):
                self.assertTrue(
                    any(re.search(r"(?i)\bstop(?:s|ped)?\b", sentence) for sentence in removals),
                    f"no sentence says that a stop removes the run directory: {removals}",
                )

    def test_a_title_comes_from_a_file(self):
        # A quoted title breaks on an apostrophe.
        for skill, count in (("authoring-pull-requests", 2), ("filing-github-issues", 1)):
            text = read(SKILLS / skill / "SKILL.md")
            with self.subTest(skill=skill):
                self.assertEqual(text.count("-F title=@<run directory>/title.txt"), count)
                self.assertNotIn("title=<title>", text)

    def test_a_pull_request_opens_on_the_repository_at_origin(self):
        # `gh` fills in `{owner}` and `{repo}` from an `upstream` remote ahead of `origin`.
        text = read(SKILLS / "authoring-pull-requests" / "SKILL.md")
        self.assertRegex(text, r"\*\*The target repository\*\*: the one `origin` points at, unless the request names another")
        self.assertNotIn("repos/{owner}/{repo}", text)
        self.assertIn("head=<fork owner>:<branch>", text)

    def test_a_stacked_run_keeps_the_stacking_setup(self):
        text = read(SKILLS / "authoring-pull-requests" / "SKILL.md")
        self.assertIn("follow stacking-pull-requests' own GitHub setup wherever it differs from this section", text)


class StopsTest(unittest.TestCase):
    def assert_each_guide_says(self, pattern):
        for path in guides():
            with self.subTest(path=str(path.relative_to(REPO))):
                self.assertRegex(flat(read(path)), pattern)

    def test_a_missing_gh_is_a_stop_that_names_it(self):
        self.assert_each_guide_says(r"\*\*`gh` is missing\.\*\* Stop[^*]*name `gh`")

    def test_an_access_refusal_is_a_stop_that_changes_no_route_account_or_token(self):
        self.assert_each_guide_says(r"\*\*Access refusal\.\*\*[^*]*[Ss]top[^*]*GitHub's error[^*]*route, account, or token")

    def test_only_a_404_for_the_target_repository_is_an_access_refusal(self):
        self.assert_each_guide_says(r"a 404 for the target repository itself")
        for path in guides():
            with self.subTest(path=str(path.relative_to(REPO))):
                self.assertNotIn("a 404 for a repository you know exists", read(path))

    def test_the_ordinary_404s_say_what_they_mean(self):
        text = flat(read(SKILLS / "filing-github-issues" / "SKILL.md"))
        self.assertRegex(text, r"Confirm one label: [^*]*?A 404 means that the label does not exist")
        self.assertRegex(text, r"--jq \.private`\)\. A 404 means that you cannot check")

    def test_a_search_that_cannot_see_the_repository_is_an_access_refusal(self):
        text = flat(read(SKILLS / "filing-github-issues" / "SKILL.md"))
        self.assertRegex(text, r"- Search: [^*]*?422[^*]*?`cannot be searched`[^*]*?access refusal")

    def test_a_denied_action_is_a_stop_that_is_never_worked_around(self):
        self.assert_each_guide_says(r"\*\*Denied action\.\*\*[^*]*[Ss]top[^*]*never reach the same result another way")

    def test_a_read_is_retried_once_and_a_write_is_checked_first(self):
        self.assert_each_guide_says(r"\*\*Temporary failure\.\*\*[^*]*[Rr]etry a read once")
        self.assert_each_guide_says(r"Never repeat a write before you check whether the first one landed")

    def test_the_check_for_a_filed_issue_finds_it_among_newer_items(self):
        # The issues endpoint lists pull requests too, so a batch of either can push a new issue off a short page.
        text = read(SKILLS / "filing-github-issues" / "SKILL.md")
        reads = [command for method, command in api_calls(text)
                 if method == "GET" and re.search(ISSUES + END + r".*sort=created", command)]
        self.assertEqual(len(reads), 1)
        with self.subTest("the read takes a full page"):
            self.assertRegex(reads[0], r"[?&]per_page=100\b")
        with self.subTest("the check matches the title"):
            self.assertRegex(flat(text), r"To check whether a write landed[^.]*newest issues[^.]*\btitle\b")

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


    def test_filing_has_a_case_for_each_answer_that_looks_like_something_else(self):
        text = read(SKILLS / "filing-github-issues" / "tests" / "prompts.md")
        self.assertRegex(text, r"(?im)^- .*\b404\b.*label.*goes on")
        self.assertRegex(text, r"(?im)^- .*\b404\b.*visibility.*leaves the name out")
        self.assertRegex(text, r"(?im)^- .*\b422\b.*cannot be searched.*access refusal.*stops")

    def test_authoring_has_a_case_for_each_repository_a_clone_can_name(self):
        text = read(SKILLS / "authoring-pull-requests" / "tests" / "prompts.md")
        self.assertRegex(text, r"(?m)^- .*`upstream`.*`origin` points at")
        self.assertRegex(text, r"(?m)^- .*fork.*`head=<fork owner>:<branch>`")


class RequirementsTest(unittest.TestCase):
    def test_the_readme_says_both_skills_need_gh_alone(self):
        lines = [line for line in read(REPO / "README.md").splitlines()
                 if line.startswith("`authoring-pull-requests` and `filing-github-issues` require ")]
        self.assertEqual(len(lines), 1)
        self.assertIn("`gh` authenticated for the target repository", lines[0])
        self.assertIn("do not use the GitHub MCP server", lines[0])
        self.assertNotIn("GraphQL", lines[0])
        self.assertRegex(lines[0], r"cannot mark an open draft ready.*still a draft")


if __name__ == "__main__":
    unittest.main()
