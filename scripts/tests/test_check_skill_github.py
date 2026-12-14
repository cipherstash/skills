"""The published-skill GitHub rule, including both review-thread exceptions."""

import io
import runpy
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "check_skill_github.py"
checker = runpy.run_path(str(SCRIPT))
violations = checker["violations"]
main = checker["main"]


class CheckSkillGitHubTest(unittest.TestCase):
    def test_validation_workflow_runs_the_check(self):
        workflow = SCRIPT.parents[1] / ".github/workflows/validate.yml"
        self.assertIn("run: python3 scripts/check_skill_github.py", workflow.read_text())

    def test_a_tracked_reference_in_an_arbitrary_skill_fails_ci(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            reference = root / "plugins/company-skills/skills/arbitrary/references/guide.md"
            reference.parent.mkdir(parents=True)
            reference.write_text("Use REST.\nRun `gh pr view 42`.\n")
            subprocess.run(["git", "init", "--quiet", directory], check=True)
            subprocess.run(["git", "add", str(reference)], cwd=root, check=True)
            output = io.StringIO()
            with patch.dict(main.__globals__, {"ROOT": root}), redirect_stdout(output):
                self.assertEqual(main(), 1)
            self.assertIn("arbitrary/references/guide.md:2:", output.getvalue())
            reference.unlink()
            with patch.dict(main.__globals__, {"ROOT": root}):
                self.assertEqual(main(), 0)

    def test_banned_forms_in_a_new_skill(self):
        for source in (
            "gh pr view 42",
            'gh "pr" view 42',
            "gh issue list",
            "gh repo view",
            "gh search issues",
            "gh stack submit",
            '["gh", "pr", "view", "42"]',
            "mcp__github__pull_request_read",
            "mcp__codex_apps__github_fetch_issue",
            "issue_write",
            "github/gh-stack",
            "gh api graphql -f query=example",
            "gh api --hostname github.com -X POST /graphql",
            '["gh", "api", "--hostname", "github.com", "graphql"]',
            "client.graphql(query)",
            'gh("api", "graphql", "--hostname", host)',
            "curl https://api.github.com/graphql",
            "git push --force-with-lease origin topic",
            "git push --force-with-lease=refs/heads/topic origin topic",
        ):
            with self.subTest(source=source):
                self.assertTrue(list(violations(Path("new-skill/SKILL.md"), source)))

    def test_thread_calls_are_allowed_only_in_the_shared_thread_scripts(self):
        source = 'gh("api", "graphql", "--hostname", host)'
        for file in ("_github.py", "resolve_threads.py"):
            with self.subTest(file=file):
                self.assertFalse(list(violations(Path("using-github/scripts") / file, source)))
                self.assertTrue(list(violations(Path("some-skill/scripts") / file, source)))
        self.assertTrue(list(violations(Path("using-github/scripts/read.py"), source)))
        self.assertTrue(list(violations(Path("using-github/scripts/_github.py"), "gh pr view 42")))

    def test_shared_thread_fixtures_can_match_mock_arguments(self):
        source = 'if args[:2] == ["api", "graphql"]:'
        for file in ("test_read_feedback.py", "test_read_lists.py", "test_resolve_threads.py"):
            with self.subTest(file=file):
                path = Path("using-github/tests") / file
                self.assertFalse(list(violations(path, source)))
                self.assertTrue(list(violations(path, "gh api graphql")))
                self.assertTrue(list(violations(Path("new-skill/tests") / file, source)))

    def test_rest_calls_prose_and_explicit_leases_are_allowed(self):
        for source in (
            "gh api repos/owner/name/pulls/42",
            "The shared thread reader handles a GraphQL refusal.",
            "git push --force-with-lease=refs/heads/topic:<commit> origin topic",
            "git push --force-with-lease=refs/heads/topic: origin topic",
            "git push --force-with-lease=refs/heads/<next branch>:<its recorded commit>",
            'f"--force-with-lease={ref}:{oid}"',
        ):
            with self.subTest(source=source):
                self.assertFalse(list(violations(Path("new-skill/SKILL.md"), source)))
