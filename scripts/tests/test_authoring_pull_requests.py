"""Tests for authoring-pull-requests' path that adds commits to another run's pull request (ticket #385, spec #383).

The fix loop's integration step commits a round's fixes from a worktree detached at the audited head and pushes them
to the pull request's existing branch with authoring-pull-requests. That path never rewrites the branch: it adds new
signed commits only, and reports the commit the branch actually holds, or the local branch that keeps what it could
not push.
"""

from pathlib import Path
import re
import unittest


REPO = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO / "plugins" / "company-skills" / "skills" / "authoring-pull-requests"


def flat(text):
    return re.sub(r"\s+", " ", text)


class StandaloneChecksTest(unittest.TestCase):
    def test_reports_ci_for_the_commit_pushed_after_opening_the_pr(self):
        text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        open_or_update = text.split("## 4. Publish or update")[1].split("## Adding commits")[0]
        self.assertIn("commits/<sha>/check-runs", open_or_update)
        self.assertIn("commits/<sha>/statuses", open_or_update)
        self.assertIn("pushed commit", open_or_update)
        self.assertIn("pending", open_or_update)


class AddingToAnExistingBranchTest(unittest.TestCase):
    def setUp(self):
        text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        start = text.index("## Adding commits to an existing pull request")
        self.section = flat(text[start:text.index("\n## ", start + 1)])

    def test_pushes_the_detached_commit_to_the_existing_branch(self):
        self.assertIn("git push <remote> HEAD:refs/heads/<branch>", self.section)
        self.assertIn("detached", self.section)

    def test_never_rewrites_the_branch(self):
        self.assertIn("Never force-push, rebase or re-sign", self.section)
        for rewrite in ("--force-with-lease", "git rebase", "--force-rebase"):
            with self.subTest(rewrite=rewrite):
                self.assertNotIn(rewrite, self.section)

    def test_runs_local_tests_for_changed_code(self):
        self.assertIn("local tests for the changed code", self.section)

    def test_reports_the_pushed_commit_or_the_kept_work(self):
        self.assertIn("git ls-remote", self.section)
        self.assertIn("git branch <recovery branch> HEAD", self.section)

    def test_the_force_push_rules_elsewhere_exclude_this_path(self):
        text = flat((SKILL_DIR / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("except on the path in [Adding commits to an existing pull request]", text)

    def test_behaviour_cases_cover_the_path(self):
        cases = flat((SKILL_DIR / "tests" / "prompts.md").read_text(encoding="utf-8"))
        self.assertIn("HEAD:refs/heads/", cases)


if __name__ == "__main__":
    unittest.main()
