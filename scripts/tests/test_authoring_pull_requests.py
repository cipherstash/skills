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

    def test_uses_ci_with_a_local_fallback(self):
        self.assertIn("leave full checks to CI on the pushed commit", self.section)
        self.assertIn("exact combined tree or run missing checks locally", self.section)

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
