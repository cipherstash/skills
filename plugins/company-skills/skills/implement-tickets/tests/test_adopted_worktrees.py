"""Exercise adoption and published-head recovery in a real linked checkout."""

import json
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "adopted_worktrees.py"


class AdoptionTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.main = root / "main"
        self.main.mkdir()
        self.path = root / "ticket worktree"
        self.env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                        GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.com",
                        GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.com")
        self.git(self.main, "init", "-q", "-b", "main")
        self.git(self.main, "commit", "-q", "--allow-empty", "-m", "base")
        self.base = self.git(self.main, "rev-parse", "HEAD")
        self.git(self.main, "worktree", "add", "-qb", "ticket", str(self.path))
        self.git(self.main, "commit", "-q", "--allow-empty", "-m", "published")
        self.new = self.git(self.main, "rev-parse", "HEAD")
        self.row = dict(ticket=8, path=str(self.path), branch="ticket", expected=self.base, published=self.new)
        self.file = root / "progress.json"

    def git(self, path, *args):
        return subprocess.check_output(["git", "-C", path, *args], env=self.env, text=True).strip()

    def call(self, command, *rows):
        self.file.write_text(json.dumps(dict(plan=dict(defaultBranch="main"), feature=None, layout=dict(line=[8, 9]), adoptedWorktrees=rows)))
        return subprocess.run([sys.executable, SCRIPT, command, self.file], env=self.env, cwd=self.main,
                              capture_output=True, text=True)

    def test_restore_does_not_overwrite_dirty_worktrees_or_other_commits(self):
        (self.path / "mine").write_text("keep")
        for mode in ("check", "restore"):
            result = self.call(mode, self.row)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("mine", result.stderr)
        self.assertEqual(self.git(self.path, "rev-parse", "HEAD"), self.base)
        (self.path / "mine").unlink()
        self.git(self.path, "commit", "-q", "--allow-empty", "-m", "mine")
        tip = self.git(self.path, "rev-parse", "HEAD")
        self.assertNotEqual(self.call("restore", self.row).returncode, 0)
        self.assertEqual(self.git(self.path, "rev-parse", "HEAD"), tip)

    def test_preflight_rejects_the_main_checkout_wrong_base_wrong_repo_and_repeated_assignment(self):
        elsewhere = self.main.parent / "other"
        self.git(self.main, "init", "-q", str(elsewhere))
        for extra in ({"path": str(self.main)}, {"expected": self.new}, {"path": str(elsewhere)}, {"ticket": 9}):
            with self.subTest(extra=extra):
                result = self.call("restore" if "ticket" in extra else "check", self.row, {**self.row, **extra})
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(extra.get("path", str(self.path)), result.stderr)
                self.assertEqual(self.git(self.path, "rev-parse", "HEAD"), self.base)

    def test_restore_is_repeatable_after_publication_and_partial_restore(self):
        self.assertEqual(self.call("check", self.row).returncode, 0)
        self.git(self.path, "switch", "-q", "--detach", self.new)
        for _ in range(2):
            result = self.call("restore", self.row)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(self.git(self.path, "symbolic-ref", "--short", "HEAD"), "ticket")
            self.assertEqual(self.git(self.path, "rev-parse", "HEAD"), self.new)

    def test_restore_updates_an_attached_ticket_branch(self):
        result = self.call("restore", self.row)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.git(self.path, "rev-parse", "ticket"), self.new)
        self.assertEqual(self.git(self.path, "symbolic-ref", "HEAD"), "refs/heads/ticket")
