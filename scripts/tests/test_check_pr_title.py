"""Tests for scripts/check_pr_title.py, the pull request title check (ADR 0022).

release-please builds the version and the changelog from the squash-merge commits, whose titles are the pull request
titles. Each test runs the command as CI does, with the title in the TITLE environment variable, and asserts its exit
status and what it prints.
"""

import os
from pathlib import Path
import subprocess
import sys
import unittest


REPO = Path(__file__).resolve().parents[2]
COMMAND = REPO / "scripts/check_pr_title.py"


def check(title):
    env = {key: value for key, value in os.environ.items() if key != "TITLE"}
    if title is not None:
        env["TITLE"] = title
    return subprocess.run([sys.executable, str(COMMAND)], env=env, capture_output=True, text=True)


class PullRequestTitleTests(unittest.TestCase):
    def assertAccepts(self, title):
        result = check(title)
        self.assertEqual(result.returncode, 0, msg=f"{title!r}: {result.stdout}{result.stderr}")

    def assertRejects(self, title):
        result = check(title)
        self.assertEqual(result.returncode, 1, msg=f"{title!r}: {result.stdout}{result.stderr}")
        self.assertIn("Conventional Commits", result.stdout)
        return result

    def test_rejects_a_title_with_no_type(self):
        result = self.assertRejects("Release the TypeScript skills (0.24.0)")
        self.assertIn("Release the TypeScript skills (0.24.0)", result.stdout)

    def test_accepts_a_breaking_change_with_a_scope(self):
        self.assertAccepts("feat(implement-tickets)!: drop the bump")

    def test_accepts_each_allowed_type_with_and_without_a_scope_and_a_bang(self):
        for kind in ("feat", "fix", "docs", "chore", "refactor", "test", "ci", "build", "perf", "revert"):
            for title in (f"{kind}: do a thing", f"{kind}(scope): do a thing", f"{kind}!: do a thing"):
                with self.subTest(title=title):
                    self.assertAccepts(title)

    def test_accepts_release_pleases_own_title(self):
        self.assertAccepts("chore(main): release 0.32.0")

    def test_rejects_a_type_that_is_not_allowed(self):
        for title in ("feature: add a skill", "style: format", "wip: half done", "Feat: add a skill"):
            with self.subTest(title=title):
                self.assertRejects(title)

    def test_rejects_a_malformed_header(self):
        for title in (
            "feat:no space",
            "feat: ",
            "feat:",
            "feat (scope): space before the scope",
            "feat(): empty scope",
            "feat(scope: unclosed",
            "feat!(scope): bang before the scope",
            " feat: leading space",
            "feat: two\nlines",
        ):
            with self.subTest(title=title):
                self.assertRejects(title)

    def test_rejects_githubs_default_revert_title(self):
        self.assertRejects('Revert "feat: add a skill"')

    def test_stops_when_no_title_is_given(self):
        result = check(None)
        self.assertEqual(result.returncode, 2, msg=result.stdout + result.stderr)
        self.assertIn("TITLE", result.stderr)


if __name__ == "__main__":
    unittest.main()
